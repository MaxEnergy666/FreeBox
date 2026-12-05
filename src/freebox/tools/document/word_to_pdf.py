import errno
import logging
import os
import signal
import subprocess
import sys
from pathlib import Path
from struct import unpack_from
from tempfile import TemporaryDirectory, gettempdir
from threading import Event
from time import monotonic
from zipfile import BadZipFile, ZipFile

from olefile import OleFileIO, isOleFile
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from freebox.core.errors import TaskCancelled, TaskError
from freebox.core.output import publish_file
from freebox.core.tool_registry import ToolInfo

LOGGER = logging.getLogger(__name__)
WORD_TOOL = ToolInfo(
    id="word-to-pdf",
    title="Word 转 PDF",
    category="PDF 与文档",
    description="将 DOC、DOCX 文档转换为 PDF。",
    formats=(".doc", ".docx"),
)

UPDATE_JOB = "/org.openoffice.Office.Jobs/Jobs/org.openoffice.Office.Jobs:Job['UpdateCheck']"
PROFILE_SETTINGS = f"""<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry">
  <item oor:path="/org.openoffice.Office.Common/Security/Scripting">
    <prop oor:name="DisableMacrosExecution" oor:op="fuse"><value>true</value></prop>
  </item>
  <item oor:path="/org.openoffice.Office.Writer/Content/Update">
    <prop oor:name="Link" oor:op="fuse"><value>2</value></prop>
  </item>
  <item oor:path="{UPDATE_JOB}/Arguments">
    <prop oor:name="AutoCheckEnabled" oor:op="fuse"><value>false</value></prop>
    <prop oor:name="AutoDownloadEnabled" oor:op="fuse"><value>false</value></prop>
  </item>
</oor:items>
"""

INVALID_DOCUMENT = "文件已损坏，或格式与扩展名不符。请用 Word 或 WPS 打开并另存后重试。"
PASSWORD_PROTECTED = "文件有打开密码。请先另存为无密码的 Word 文档。"


def find_engine() -> Path | None:
    frozen = getattr(sys, "frozen", False)
    program = "soffice.com" if os.name == "nt" else "soffice"
    if frozen:
        bundled = Path(sys.executable).parent / "LibreOffice" / "program" / program
        if bundled.is_file():
            return bundled
    else:
        override = os.getenv("FREEBOX_SOFFICE")
        if override:
            engine = Path(override).expanduser().resolve()
            return engine if engine.is_file() else None
        source_root = Path(__file__).resolve().parents[4]
        prepared = source_root / ".work" / "LibreOffice" / "program" / program
        if prepared.is_file():
            return prepared

    if os.name == "nt":
        for variable in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)"):
            directory = os.getenv(variable)
            if directory:
                installed = Path(directory) / "LibreOffice" / "program" / program
                if installed.is_file():
                    return installed
    return None


def _validate_document(source: Path) -> None:
    suffix = source.suffix.lower()
    if suffix not in WORD_TOOL.formats:
        raise TaskError("请选择 DOC 或 DOCX 格式的 Word 文件。")

    # Documents encrypted with an Office password may use an OLE container even with a .docx suffix.
    with source.open("rb") as stream:
        if isOleFile(stream):
            try:
                stream.seek(0)
                with OleFileIO(stream) as document:
                    if document.exists("EncryptedPackage") and document.exists("EncryptionInfo"):
                        raise TaskError(PASSWORD_PROTECTED)
                    if suffix != ".doc" or not document.exists("WordDocument"):
                        raise TaskError(INVALID_DOCUMENT)
                    with document.openstream("WordDocument") as word_stream:
                        header = word_stream.read(12)
                    if len(header) < 12:
                        raise TaskError(INVALID_DOCUMENT)
                    if unpack_from("<H", header, 10)[0] & 0x0100:
                        raise TaskError(PASSWORD_PROTECTED)
            except (OSError, ValueError) as error:
                raise TaskError(INVALID_DOCUMENT) from error
            return

        if suffix == ".docx":
            try:
                with ZipFile(stream) as document:
                    content_types = document.getinfo("[Content_Types].xml")
                    body = document.getinfo("word/document.xml")
                    if (content_types.flag_bits | body.flag_bits) & 1:
                        raise TaskError(PASSWORD_PROTECTED)
            except (BadZipFile, KeyError) as error:
                raise TaskError(INVALID_DOCUMENT) from error
            return
        raise TaskError(INVALID_DOCUMENT)


def _stop_process(process: subprocess.Popen) -> None:
    if process.poll() is not None:
        return
    if os.name == "nt":
        taskkill = Path(os.environ["SystemRoot"]) / "System32" / "taskkill.exe"
        try:
            subprocess.run(
                [str(taskkill), "/PID", str(process.pid), "/T", "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=8,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            LOGGER.warning("Could not stop the converter process tree: %s", type(error).__name__)
        if process.poll() is None:
            process.kill()
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait()


def _start_process(command: list[str], engine: Path) -> subprocess.Popen:
    # A frozen FreeBox and LibreOffice ship different shared libraries.
    set_dll_directory = None
    if os.name == "nt" and getattr(sys, "frozen", False):
        from ctypes import windll

        set_dll_directory = windll.kernel32.SetDllDirectoryW
        set_dll_directory(None)
    try:
        return subprocess.Popen(
            command,
            cwd=engine.parent,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            start_new_session=os.name != "nt",
        )
    finally:
        if set_dll_directory is not None:
            set_dll_directory(sys._MEIPASS)


def _run_conversion(
    source: Path, engine: Path, work: Path, cancellation: Event, timeout: float
) -> Path:
    if cancellation.is_set():
        raise TaskCancelled
    profile = work / "profile"
    user_profile = profile / "user"
    user_profile.mkdir(parents=True)
    (user_profile / "registrymodifications.xcu").write_text(PROFILE_SETTINGS, encoding="utf-8")
    command = [
        str(engine),
        f"-env:UserInstallation={profile.as_uri()}",
        "--headless",
        "--nologo",
        "--nodefault",
        "--norestore",
        "--convert-to",
        "pdf:writer_pdf_Export",
        "--outdir",
        str(work),
        str(source),
    ]
    try:
        process = _start_process(command, engine)
    except OSError as error:
        LOGGER.warning("Converter could not start: errno=%s", error.errno)
        raise TaskError("转换组件无法启动。请重新解压 FreeBox 完整目录后重试。") from error

    deadline = monotonic() + timeout
    try:
        while process.poll() is None:
            if cancellation.wait(0.1):
                raise TaskCancelled
            if monotonic() >= deadline:
                raise TaskError("转换超时。请检查文件能否正常打开，或尝试转换较小的文档。")
    finally:
        _stop_process(process)

    generated = work / f"{source.stem}.pdf"
    if process.returncode != 0 or not generated.is_file():
        LOGGER.info("Converter produced no PDF: exit=%s", process.returncode)
        raise TaskError("无法转换这个 Word 文件。请确认文件能正常打开，再另存一份后重试。")
    try:
        with generated.open("rb") as stream:
            if not PdfReader(stream).pages:
                raise PdfReadError("Generated PDF has no pages")
    except (PdfReadError, OSError) as error:
        raise TaskError("生成的 PDF 无法打开。请尝试将 Word 文件另存后再转换。") from error
    return generated


def convert_word(
    source: Path,
    cancellation: Event,
    *,
    engine: Path,
    output_dir: Path | None = None,
    timeout: float = 120,
) -> Path:
    if cancellation.is_set():
        raise TaskCancelled
    source = source.absolute()
    try:
        _validate_document(source)
    except FileNotFoundError as error:
        raise TaskError("找不到这个文件，请重新选择。") from error
    except OSError as error:
        LOGGER.info("Word file could not be read: errno=%s", error.errno)
        raise TaskError("无法读取这个文件。若文件正在使用，请关闭它后重试。") from error

    if not engine.is_file():
        raise TaskError("找不到转换组件。请重新解压 FreeBox 完整目录后重试。")
    destination = source.parent if output_dir is None else output_dir.absolute()
    if not destination.is_dir():
        raise TaskError("找不到保存文件夹，请重新选择。")

    root = Path(gettempdir()).resolve()
    storage_root = str(root)
    if os.name == "nt":
        # LibreOffice's nested dictionary cache can exceed the Win32 path limit during cleanup.
        storage_root = (
            "\\\\?\\UNC\\" + storage_root[2:]
            if storage_root.startswith("\\\\")
            else "\\\\?\\" + storage_root
        )
    try:
        with TemporaryDirectory(
            dir=storage_root, prefix="freebox-", ignore_cleanup_errors=True
        ) as temporary:
            work = root / Path(temporary).name
            generated = _run_conversion(source, engine, work, cancellation, timeout)
            return publish_file(generated, destination, f"{source.stem}.pdf", cancellation)
    except OSError as error:
        LOGGER.info("PDF could not be saved: errno=%s", error.errno)
        if error.errno == errno.ENOSPC:
            raise TaskError("磁盘空间不足，请释放空间后重试。") from error
        raise TaskError("无法保存 PDF。请检查写入权限，或换一个保存文件夹。") from error
