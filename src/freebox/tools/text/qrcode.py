import errno
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from threading import Event

import qrcode
from qrcode.constants import ERROR_CORRECT_M
from qrcode.exceptions import DataOverflowError

from freebox.core.errors import TaskCancelled, TaskError
from freebox.core.output import write_output
from freebox.core.tool_registry import ToolInfo

QRCODE_TOOL = ToolInfo(
    id="qrcode-generate",
    title="二维码生成",
    category="文本工具",
    description="把文字或网址生成本地二维码，保存为 PNG。",
    aliases=("QR Code", "QRCode"),
    formats=(".png",),
    icon="image",
)

MAX_INPUT_BYTES = 2_953


@dataclass(frozen=True)
class QrcodeResult:
    path: Path
    content: str
    modules: int


@dataclass(frozen=True)
class QrcodePreview:
    image: object
    modules: int


def validate_qrcode_content(content: str) -> str:
    text = content.strip()
    if not text:
        raise TaskError("请先输入要生成二维码的文字或网址。")
    if len(text.encode("utf-8")) > MAX_INPUT_BYTES:
        raise TaskError("内容过长，超过二维码容量上限，请缩短后重试。")
    return text


def create_qrcode(content: str, box_size: int = 8) -> QrcodePreview:
    text = validate_qrcode_content(content)
    try:
        qr = qrcode.QRCode(
            version=None,
            error_correction=ERROR_CORRECT_M,
            box_size=box_size,
            border=4,
        )
        qr.add_data(text)
        qr.make(fit=True)
        image = qr.make_image(fill_color="black", back_color="white").convert("RGB")
        return QrcodePreview(image, qr.modules_count)
    except (DataOverflowError, ValueError, TypeError, OverflowError) as error:
        raise TaskError("内容过长或包含无法编码的字符，请缩短后重试。") from error


def generate_qrcode(
    content: str,
    destination: Path,
    cancellation: Event,
    filename: str = "二维码.png",
    box_size: int = 8,
    report_progress: Callable[[int, int], None] | None = None,
) -> QrcodeResult:
    text = validate_qrcode_content(content)
    if not destination.is_dir():
        raise TaskError("找不到保存文件夹，请重新选择。")
    if Path(filename).name != filename or Path(filename).suffix.lower() != ".png":
        raise TaskError("请使用 .png 作为二维码文件名。")
    if cancellation.is_set():
        raise TaskCancelled
    if report_progress is not None:
        report_progress(1, 3)
    preview = create_qrcode(text, box_size)
    if cancellation.is_set():
        raise TaskCancelled
    if report_progress is not None:
        report_progress(2, 3)
    try:
        output = write_output(
            destination,
            filename,
            cancellation,
            lambda stream: preview.image.save(stream, format="PNG"),
        )
    except OSError as error:
        if error.errno == errno.ENOSPC:
            raise TaskError("磁盘空间不足，请释放空间后重试。") from error
        raise TaskError("无法保存二维码。请检查文件夹权限或更换保存位置。") from error
    if report_progress is not None:
        report_progress(3, 3)
    return QrcodeResult(output, text, preview.modules)
