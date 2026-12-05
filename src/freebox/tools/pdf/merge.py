import errno
import os
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from threading import Event

from pypdf import PdfReader, PdfWriter
from pypdf.errors import PdfReadError

from freebox.core.errors import TaskCancelled, TaskError
from freebox.core.output import write_output
from freebox.core.tool_registry import ToolInfo

MERGE_TOOL = ToolInfo(
    id="pdf-merge",
    title="PDF 合并",
    category="PDF 与文档",
    description="将多个 PDF 按列表顺序合成一个文件。",
    formats=(".pdf",),
    icon="merge",
)


@dataclass(frozen=True)
class PdfInfo:
    size: int
    pages: int


@dataclass(frozen=True)
class MergeResult:
    path: Path
    pages: int


@contextmanager
def _read_pdf(path: Path) -> Iterator[tuple[PdfReader, PdfInfo]]:
    if path.suffix.lower() not in MERGE_TOOL.formats:
        raise TaskError("请选择 PDF 文件。")
    try:
        with path.open("rb") as stream:
            if b"%PDF-" not in stream.read(1024):
                raise PdfReadError("Missing PDF header")
            stream.seek(0)
            reader = PdfReader(stream)
            if reader.is_encrypted:
                raise TaskError(f"「{path.name}」有密码保护。请先另存为无密码的 PDF。")
            pages = len(reader.pages)
            if pages == 0:
                raise TaskError(f"「{path.name}」没有可合并的页面。")
            yield reader, PdfInfo(size=os.fstat(stream.fileno()).st_size, pages=pages)
    except FileNotFoundError as error:
        raise TaskError(f"找不到「{path.name}」，请重新选择。") from error
    except (PdfReadError, ValueError, RecursionError, KeyError) as error:
        raise TaskError(f"「{path.name}」无法读取，文件可能已损坏。") from error
    except OSError as error:
        raise TaskError(
            f"无法读取「{path.name}」。请检查文件权限，或关闭正在使用它的程序。"
        ) from error


def inspect_pdf(path: Path, cancellation: Event) -> PdfInfo:
    if cancellation.is_set():
        raise TaskCancelled
    with _read_pdf(path) as (_, info):
        return info


def merge_pdfs(
    sources: tuple[Path, ...],
    destination: Path,
    filename: str,
    cancellation: Event,
    report_progress: Callable[[Path, int, int], None] | None = None,
) -> MergeResult:
    if len(sources) < 2:
        raise TaskError("请至少添加两个 PDF 文件。")
    if Path(filename).name != filename or Path(filename).suffix.lower() != ".pdf":
        raise TaskError("请填写有效的 PDF 文件名。")
    if not destination.is_dir():
        raise TaskError("找不到保存文件夹，请重新选择。")

    writer = PdfWriter()
    expected_pages = 0
    for completed, path in enumerate(sources):
        if cancellation.is_set():
            raise TaskCancelled
        if report_progress is not None:
            report_progress(path, completed, len(sources))
        with _read_pdf(path) as (reader, info):
            writer.append(reader)
            expected_pages += info.pages
    if len(writer.pages) != expected_pages:
        raise TaskError("合并后的页数有误，请检查所选文件后重试。")

    try:
        output = write_output(destination, filename, cancellation, writer.write)
    except OSError as error:
        if error.errno == errno.ENOSPC:
            raise TaskError("磁盘空间不足，请释放空间后重试。") from error
        raise TaskError("无法保存 PDF。请检查文件名，或换一个保存文件夹。") from error
    return MergeResult(path=output, pages=expected_pages)
