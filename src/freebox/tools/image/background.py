import sys
from dataclasses import dataclass
from pathlib import Path
from threading import Event

from PIL import Image, ImageChops, ImageOps

from freebox.core.errors import TaskCancelled, TaskError
from freebox.core.output import write_output
from freebox.core.tool_registry import ToolInfo
from freebox.tools.image.processing import (
    IMAGE_SUFFIXES,
    ImageFormat,
    _grayscale_for_encoding,
    _output_image,
    _read_image,
)

BACKGROUND_TOOL = ToolInfo(
    id="image-background",
    title="图片去背景",
    category="图片处理",
    description="在本机抠出人物或物品，预览并保存透明 PNG。",
    formats=IMAGE_SUFFIXES,
    icon="image",
    aliases=("抠图", "去背", "去底"),
)
NO_SUBJECT = "没有找到清楚的主体。请选择主体明显、与背景容易区分的图片。"
MODEL_SIZE = (512, 512)


@dataclass(frozen=True)
class Cutout:
    source: Path
    original_preview: Image.Image
    image: Image.Image
    preview: Image.Image


def find_model() -> Path:
    if getattr(sys, "frozen", False):
        directory = Path(sys.executable).parent / "BackgroundModel"
    else:
        directory = Path(__file__).resolve().parents[4] / ".work" / "BiRefNet"
    return directory / "birefnet-lite-512.onnx"


def _check_cancelled(cancellation: Event) -> None:
    if cancellation.is_set():
        raise TaskCancelled


def _subject_mask(image: Image.Image, model: Path, cancellation: Event) -> Image.Image:
    try:
        import numpy as np
        import onnxruntime as ort
    except (ImportError, OSError) as error:
        raise TaskError("缺少去背景组件。请使用完整的 FreeBox 安装版或便携版。") from error

    channels = np.asarray(image, dtype=np.float32)
    if np.ptp(channels, axis=(0, 1)).max() <= 2:
        raise TaskError(NO_SUBJECT)

    # Match the normalization declared by the BiRefNet Lite export.
    channels /= 255.0
    channels -= np.asarray((0.485, 0.456, 0.406), dtype=np.float32)
    channels /= np.asarray((0.229, 0.224, 0.225), dtype=np.float32)
    tensor = np.ascontiguousarray(channels.transpose(2, 0, 1)[None])
    _check_cancelled(cancellation)

    finished = Event()
    prediction = None

    def receive(outputs, _data, error):
        nonlocal prediction
        if not error and outputs:
            prediction = outputs[0][0, 0]
        finished.set()

    try:
        ort.disable_telemetry_events()
        session_options = ort.SessionOptions()
        session_options.intra_op_num_threads = 2
        session_options.log_severity_level = 4
        session = ort.InferenceSession(
            str(model), sess_options=session_options, providers=["CPUExecutionProvider"]
        )
        _check_cancelled(cancellation)
        run_options = ort.RunOptions()
        session.run_async(
            [session.get_outputs()[0].name],
            {session.get_inputs()[0].name: tensor},
            receive,
            None,
            run_options,
        )
        while not finished.wait(0.05):
            if cancellation.is_set():
                run_options.terminate = True
                finished.wait()
                break
    except TaskCancelled:
        raise
    except Exception as error:
        raise TaskError("无法运行去背景组件。请检查安装包是否完整，然后重试。") from error

    _check_cancelled(cancellation)
    if prediction is None or not np.isfinite(prediction).all():
        raise TaskError("无法生成去背景结果。请重新选择图片后重试。")
    prediction = 1.0 / (1.0 + np.exp(-np.clip(prediction.astype(np.float32), -80.0, 80.0)))
    foreground = np.mean(prediction >= 0.6)
    background = np.mean(prediction <= 0.4)
    if foreground < 0.005 or background < 0.005:
        raise TaskError(NO_SUBJECT)

    # Make confident background fully transparent while keeping gradual edges.
    alpha = np.clip((prediction - 0.02) / 0.96, 0, 1)
    return Image.fromarray((alpha * 255).round().astype(np.uint8))


def _preview(image: Image.Image) -> Image.Image:
    if max(image.size) <= 1000:
        return image.copy()
    return ImageOps.contain(image, (1000, 1000), Image.Resampling.LANCZOS)


def remove_background(source: Path, cancellation: Event, *, model: Path | None = None) -> Cutout:
    _check_cancelled(cancellation)
    model = model or find_model()
    if not model.is_file():
        raise TaskError("缺少去背景模型。请使用完整的 FreeBox 安装版或便携版。")
    image, _, _ = _read_image(source, cancellation)
    with image:
        original = _grayscale_for_encoding(image).convert("RGBA")
        had_transparency = image.has_transparency_data
    with original.resize(MODEL_SIZE, Image.Resampling.BILINEAR) as sample:
        with _output_image(sample, ImageFormat.JPEG, (255, 255, 255)) as flattened:
            alpha = _subject_mask(flattened, model, cancellation)

    _check_cancelled(cancellation)
    alpha = alpha.resize(original.size, Image.Resampling.LANCZOS)
    original_preview = _preview(original)
    if had_transparency:
        alpha = ImageChops.multiply(alpha, original.getchannel("A"))
    original.putalpha(alpha)
    preview = _preview(original)
    _check_cancelled(cancellation)
    return Cutout(source, original_preview, original, preview)


def save_cutout(cutout: Cutout, target: Path, cancellation: Event) -> Path:
    try:
        return write_output(
            target.parent,
            target.name,
            cancellation,
            lambda stream: cutout.image.save(stream, "PNG"),
        )
    except OSError as error:
        raise TaskError("无法保存图片。请选择可写入的文件夹后重试。") from error
