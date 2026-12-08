import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from threading import Event
from time import monotonic

from freebox.core.errors import TaskCancelled, TaskError
from freebox.core.output import write_output
from freebox.core.tool_registry import ToolInfo
from freebox.tools.image.processing import IMAGE_SUFFIXES, ImageFormat, _output_image, _read_image

OCR_TOOL = ToolInfo(
    id="image-ocr",
    title="图片转文字",
    category="图片处理",
    description="离线识别图片中的简体中文和英文印刷文字。",
    formats=(*IMAGE_SUFFIXES, "OCR"),
    icon="image",
    aliases=("识字", "提取文字", "文字识别"),
)
TIME_LIMIT_SECONDS = 120


def find_ocr_engine() -> Path | None:
    if getattr(sys, "frozen", False):
        directory = Path(sys.executable).parent / "Tesseract"
    else:
        directory = Path(__file__).resolve().parents[4] / ".work" / "TesseractBest"
    engine = directory / "tesseract.exe"
    models = directory / "tessdata"
    if engine.is_file() and all(
        (models / name).is_file() for name in ("chi_sim.traineddata", "eng.traineddata")
    ):
        return engine
    return None


def recognize_text(source: Path, cancellation: Event, *, engine: Path | None = None) -> str:
    if cancellation.is_set():
        raise TaskCancelled
    engine = engine or find_ocr_engine()
    if engine is None:
        raise TaskError("缺少文字识别组件。请使用完整的 FreeBox 安装版或便携版。")

    image, _, _ = _read_image(source, cancellation)
    with image, BytesIO() as stream:
        gray = _output_image(image, ImageFormat.JPEG, (255, 255, 255)).convert("L")
        with gray:
            gray.thumbnail((7500, 7500))
            # Leptonica decodes BMP in memory, including on Windows with a Unicode temp path.
            gray.save(stream, format="BMP")
        raster = stream.getvalue()

    if cancellation.is_set():
        raise TaskCancelled
    try:
        with (
            subprocess.Popen(
                [
                    str(engine),
                    "stdin",
                    "stdout",
                    "--tessdata-dir",
                    "tessdata",
                    "-l",
                    "chi_sim+eng",
                    "--oem",
                    "1",
                    "--psm",
                    "3",
                    "--dpi",
                    "300",
                ],
                cwd=engine.parent,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            ) as process,
            ThreadPoolExecutor(max_workers=1) as pipe,
        ):
            deadline = monotonic() + TIME_LIMIT_SECONDS
            # Some Windows versions cannot use an inherited temporary file as stdin.
            received = pipe.submit(process.communicate, input=raster)
            try:
                while not received.done():
                    if cancellation.wait(0.1):
                        raise TaskCancelled
                    if monotonic() >= deadline:
                        raise TaskError("识别超时。可以裁出文字区域再试。")
                output, _ = received.result()
            finally:
                if process.poll() is None:
                    process.kill()
            if cancellation.is_set():
                raise TaskCancelled
            if process.returncode:
                raise TaskError("未能识别这张图片。请重试或重新解压完整的 FreeBox。")
    except OSError as error:
        raise TaskError("无法运行文字识别组件。请重新解压完整的 FreeBox。") from error

    try:
        text = output.decode("utf-8").strip()
    except UnicodeDecodeError as error:
        raise TaskError("未能读取识别结果，请重试。") from error
    # Remove the word separators emitted between adjacent Chinese characters.
    return re.sub(r"(?<=[\u3400-\u9fff]) (?=[\u3400-\u9fff])", "", text)


def save_text(target: Path, text: str) -> Path:
    if not text:
        raise TaskError("没有可保存的文字。")
    try:
        return write_output(
            target.parent, target.name, Event(), lambda stream: stream.write(text.encode("utf-8"))
        )
    except OSError as error:
        raise TaskError("无法保存文字。请选择可写入的文件夹并重试。") from error
