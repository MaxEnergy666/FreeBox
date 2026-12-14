import errno
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from io import BytesIO
from pathlib import Path
from threading import Event
from typing import BinaryIO

from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.errors import PdfReadError
from pypdf.filters import decode_stream_data
from pypdf.generic import (
    ArrayObject,
    DecodedStreamObject,
    DictionaryObject,
    IndirectObject,
    NameObject,
    NullObject,
    NumberObject,
    StreamObject,
)

from freebox.core.errors import TaskCancelled, TaskError
from freebox.core.output import write_output
from freebox.core.tool_registry import ToolInfo
from freebox.tools.pdf.source import read_pdf

PDF_COMPRESS_TOOL = ToolInfo(
    "pdf-compress", "PDF 压缩", "PDF 与文档", "缩小 PDF 体积，保留页数和可选中文字。", (".pdf",)
)


class PdfCompressionLevel(StrEnum):
    LOSSLESS = "lossless"
    BALANCED = "balanced"
    SMALL = "small"


# The long edge and JPEG quality apply only to embedded, opaque images.
IMAGE_QUALITY = {PdfCompressionLevel.BALANCED: (2400, 85), PdfCompressionLevel.SMALL: (1600, 65)}
IMAGE_KEYS = {
    "/Type",
    "/Subtype",
    "/Width",
    "/Height",
    "/BitsPerComponent",
    "/ColorSpace",
    "/Filter",
    "/DecodeParms",
    "/Interpolate",
    "/Intent",
    "/Name",
    "/Length",
}
IMAGE_MODES = {"/DeviceGray": "L", "/DeviceRGB": "RGB"}
MAX_IMAGE_PIXELS = 40_000_000


@dataclass(frozen=True)
class PdfCompressionResult:
    path: Path | None
    pages: int
    original_size: int
    compressed_size: int


class _NotSmaller(Exception):
    def __init__(self, size: int) -> None:
        self.size = size


def _check_cancelled(cancellation: Event) -> None:
    if cancellation.is_set():
        raise TaskCancelled


def _lossless_stream(stream: StreamObject) -> StreamObject | None:
    if not isinstance(stream, DecodedStreamObject) or "/Filter" in stream:
        return None
    original_size = len(stream.get_data())
    if original_size < 128:
        return None
    candidate = stream.flate_encode(9)
    # The filter itself consumes space, even when the encoded bytes are smaller.
    return candidate if len(candidate._data) + 32 < original_size else None


def _jpeg_params_are_default(params) -> bool:
    if isinstance(params, ArrayObject):
        return all(isinstance(item.get_object(), NullObject) for item in params)
    return params is None or isinstance(params, NullObject)


def _compress_image(
    stream: StreamObject, level: PdfCompressionLevel, cancellation: Event
) -> StreamObject | None:
    if level == PdfCompressionLevel.LOSSLESS:
        return _lossless_stream(stream)

    # Masks, custom color spaces and nonstandard decode arrays can change the rendering.
    if not IMAGE_KEYS.issuperset(stream) or stream.get("/BitsPerComponent") != 8:
        return None
    color = stream.get("/ColorSpace", NullObject()).get_object()
    if not isinstance(color, NameObject) or color not in IMAGE_MODES:
        return None
    width, height = stream.get("/Width"), stream.get("/Height")
    if not isinstance(width, int) or not isinstance(height, int):
        return None
    if width <= 0 or height <= 0 or width * height > MAX_IMAGE_PIXELS:
        return None

    filters = stream.get("/Filter", NullObject()).get_object()
    if isinstance(filters, ArrayObject):
        filters = tuple(item.get_object() for item in filters)
        if len(filters) != 2 or filters[0] != "/ASCII85Decode":
            return None
        codec = filters[1]
    else:
        codec = filters
    is_jpeg = codec == "/DCTDecode"
    if is_jpeg:
        params = stream.get("/DecodeParms", NullObject()).get_object()
        if not _jpeg_params_are_default(params):
            return None
    elif codec != "/FlateDecode" and not isinstance(codec, NullObject):
        return None

    # Only decode formats for which pypdf returns the original pixels or a standalone JPEG.
    mode = IMAGE_MODES[color]
    size = (width, height)
    data = decode_stream_data(stream) if "/Filter" in stream else stream.get_data()
    _check_cancelled(cancellation)
    if not is_jpeg and len(data) != width * height * len(mode):
        raise TaskError("PDF 内有无法读取的图像，未生成压缩文件。")
    image = (
        Image.open(BytesIO(data), formats=("JPEG",))
        if is_jpeg
        else Image.frombytes(mode, size, data)
    )
    with image, BytesIO() as encoded:
        if image.mode != mode or image.size != size or image.info.get("icc_profile"):
            return None
        limit, quality = IMAGE_QUALITY[level]
        image.thumbnail((limit, limit), Image.Resampling.LANCZOS)
        _check_cancelled(cancellation)
        image.save(encoded, "JPEG", quality=quality, optimize=True, subsampling=0)
        if encoded.tell() + 32 >= len(stream._data):
            return None
        attributes = dict(stream)
        attributes.pop("/DecodeParms", None)
        attributes.update(
            {
                NameObject("/Width"): NumberObject(image.width),
                NameObject("/Height"): NumberObject(image.height),
                NameObject("/Filter"): NameObject("/DCTDecode"),
            }
        )
        attributes["__streamdata__"] = encoded.getvalue()
        return StreamObject.initialize_from_dictionary(attributes)


def _page_streams(page: DictionaryObject):
    if "/Contents" not in page:
        return
    contents = page["/Contents"]
    if isinstance(contents, ArrayObject):
        for index, reference in enumerate(contents):
            stream = reference.get_object()
            if isinstance(stream, StreamObject):
                yield contents, index, stream
    elif isinstance(contents, StreamObject):
        yield page, NameObject("/Contents"), contents


def _page_images(page: DictionaryObject, visited: set[int], cancellation: Event):
    pending = [page]
    while pending:
        _check_cancelled(cancellation)
        owner = pending.pop()
        resources = owner.get("/Resources", NullObject()).get_object()
        if not isinstance(resources, DictionaryObject):
            continue
        objects = resources.get("/XObject", NullObject()).get_object()
        if not isinstance(objects, DictionaryObject) or id(objects) in visited:
            continue
        visited.add(id(objects))
        for name, reference in objects.items():
            _check_cancelled(cancellation)
            stream = reference.get_object()
            if not isinstance(stream, StreamObject):
                continue
            subtype = stream.get("/Subtype")
            if subtype == "/Form":
                pending.append(stream)
            elif subtype == "/Image":
                yield objects, name, stream


def _replace_stream(
    writer: PdfWriter,
    owner: DictionaryObject | ArrayObject,
    key: NameObject | int,
    stream: StreamObject,
    replacements: dict[int, IndirectObject | None],
    compress: Callable[[StreamObject], StreamObject | None],
) -> None:
    identity = id(stream)
    if identity not in replacements:
        candidate = compress(stream)
        # Streams must be indirect. pypdf does not expose a generic public object adder.
        replacements[identity] = writer._add_object(candidate) if candidate is not None else None
    reference = replacements[identity]
    if reference is not None:
        owner[key] = reference


def _optimize(
    writer: PdfWriter,
    source: Path,
    pages: int,
    level: PdfCompressionLevel,
    cancellation: Event,
    report_progress: Callable[[Path, int, int], None] | None,
) -> None:
    contents: dict[int, IndirectObject | None] = {}
    images: dict[int, IndirectObject | None] = {}
    visited_resources: set[int] = set()

    def optimize_image(stream: StreamObject) -> StreamObject | None:
        try:
            return _compress_image(stream, level, cancellation)
        except (OSError, PdfReadError, ValueError, Image.DecompressionBombError) as error:
            raise TaskError("PDF 内有无法读取的图像，未生成压缩文件。") from error

    for number, page in enumerate(writer.pages, 1):
        _check_cancelled(cancellation)
        for owner, key, stream in _page_streams(page):
            _check_cancelled(cancellation)
            _replace_stream(writer, owner, key, stream, contents, _lossless_stream)
        for owner, key, stream in _page_images(page, visited_resources, cancellation):
            _replace_stream(writer, owner, key, stream, images, optimize_image)
        if report_progress is not None:
            report_progress(source, number, pages)
    _check_cancelled(cancellation)
    # Keep distinct objects (including visually identical pages) distinct.
    writer.compress_identical_objects(remove_duplicates=False, remove_unreferenced=True)


def _has_signature(reader: PdfReader) -> bool:
    permissions = reader.root_object.get("/Perms", NullObject()).get_object()
    if isinstance(permissions, DictionaryObject) and any(
        isinstance(permissions.get(key, NullObject()).get_object(), DictionaryObject)
        for key in ("/DocMDP", "/UR", "/UR3")
    ):
        return True
    return any(
        field.field_type == "/Sig" and isinstance(field.value, DictionaryObject)
        for field in (reader.get_fields() or {}).values()
    )


def compress_pdf(
    source: Path,
    destination: Path,
    level: PdfCompressionLevel,
    cancellation: Event,
    report_progress: Callable[[Path, int, int], None] | None = None,
) -> PdfCompressionResult:
    _check_cancelled(cancellation)
    if not destination.is_dir():
        raise TaskError("找不到保存文件夹，请重新选择。")

    with read_pdf(source, cancellation) as (reader, info):
        if _has_signature(reader):
            raise TaskError("此 PDF 包含数字签名，压缩会影响签名，已保留原文件。")
        _check_cancelled(cancellation)
        writer = PdfWriter(clone_from=reader)
        _optimize(writer, source, info.pages, level, cancellation, report_progress)
        compressed_size = 0

        def write_and_check(stream: BinaryIO) -> None:
            nonlocal compressed_size
            _check_cancelled(cancellation)
            writer.write(stream)
            _check_cancelled(cancellation)
            compressed_size = stream.tell()
            if compressed_size >= info.size:
                raise _NotSmaller(compressed_size)
            stream.seek(0)
            try:
                count = len(PdfReader(stream).pages)
            except (PdfReadError, ValueError, RecursionError, KeyError) as error:
                raise TaskError("无法重新打开压缩结果，未保存文件。") from error
            if count != info.pages:
                raise TaskError("压缩结果页数有误，未保存文件。")

        try:
            path = write_output(
                destination, f"{source.stem} - 压缩.pdf", cancellation, write_and_check
            )
        except _NotSmaller as result:
            return PdfCompressionResult(None, info.pages, info.size, result.size)
        except OSError as error:
            if error.errno == errno.ENOSPC:
                raise TaskError("磁盘空间不足，请释放空间后重试。") from error
            raise TaskError("无法保存压缩结果，请换一个保存文件夹。") from error
        return PdfCompressionResult(path, info.pages, info.size, compressed_size)
