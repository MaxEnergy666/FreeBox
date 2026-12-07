from io import BytesIO
from random import Random
from threading import Event

import pytest
from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.generic import (
    ArrayObject,
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
    NullObject,
    NumberObject,
    StreamObject,
    TextStringObject,
)

from freebox.core.errors import TaskCancelled, TaskError
from freebox.tools.pdf.compression import PdfCompressionLevel, compress_pdf


def write_text_pdf(path, image=None) -> None:
    writer = PdfWriter()
    writer.add_metadata({"/Title": "FreeBox compression test"})
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    for number, title in enumerate(("FIRST PAGE", "SECOND PAGE")):
        page = writer.add_blank_page(300 + number, 420)
        resources = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
        )
        if image is not None:
            resources[NameObject("/XObject")] = DictionaryObject(
                {NameObject("/Scan"): writer._add_object(image)}
            )
        page[NameObject("/Resources")] = resources
        text = DecodedStreamObject()
        text.set_data(b"BT /F1 14 Tf 40 380 Td (" + title.encode() + b") Tj ET\n" + b"q Q\n" * 900)
        art = DecodedStreamObject()
        art.set_data(b"q 220 0 0 140 40 200 cm /Scan Do Q\n" if image is not None else b"q Q\n")
        page[NameObject("/Contents")] = ArrayObject(
            [writer._add_object(text), writer._add_object(art)]
        )
    writer.add_outline_item(title="Go to page two", page_number=1)
    writer.add_attachment("keep.txt", b"Keep this attachment")
    writer.write(path)


def jpeg_stream(width, height) -> StreamObject:
    with Image.frombytes("L", (width, height), Random(7).randbytes(width * height)) as image:
        buffer = BytesIO()
        image.save(buffer, "JPEG", quality=98)
    return StreamObject.initialize_from_dictionary(
        {
            NameObject("/Type"): NameObject("/XObject"),
            NameObject("/Subtype"): NameObject("/Image"),
            NameObject("/ColorSpace"): NameObject("/DeviceGray"),
            NameObject("/Filter"): NameObject("/DCTDecode"),
            NameObject("/Width"): NumberObject(width),
            NameObject("/Height"): NumberObject(height),
            NameObject("/BitsPerComponent"): NumberObject(8),
            "__streamdata__": buffer.getvalue(),
        }
    )


@pytest.mark.parametrize(
    ("level", "expected_edge"),
    [
        (PdfCompressionLevel.LOSSLESS, 2700),
        (PdfCompressionLevel.BALANCED, 2400),
        (PdfCompressionLevel.SMALL, 1600),
    ],
)
def test_compression_preserves_pages_text_and_document_data(tmp_path, level, expected_edge):
    source = tmp_path / "文字 与扫描.PDF"
    write_text_pdf(source, jpeg_stream(2700, 1500))
    existing = tmp_path / "文字 与扫描 - 压缩.pdf"
    existing.write_bytes(b"Existing output")
    original = source.read_bytes()
    progress = []

    def capture(path, completed, total):
        assert path == source
        progress.append((completed, total))

    result = compress_pdf(source, tmp_path, level, Event(), capture)

    assert result.path.name == "文字 与扫描 - 压缩 (2).pdf"
    assert 0 < result.compressed_size == result.path.stat().st_size < result.original_size
    assert source.read_bytes() == original
    assert existing.read_bytes() == b"Existing output"
    assert progress == [(1, 2), (2, 2)]
    output = PdfReader(result.path)
    assert [page.mediabox.width for page in output.pages] == [300, 301]
    assert [page.extract_text().strip() for page in output.pages] == ["FIRST PAGE", "SECOND PAGE"]
    assert output.get_destination_page_number(output.outline[0]) == 1
    assert output.attachments["keep.txt"] == [b"Keep this attachment"]
    assert output.metadata.title == "FreeBox compression test"
    images = [page["/Resources"]["/XObject"]["/Scan"] for page in output.pages]
    assert [image["/Width"] for image in images] == [expected_edge] * 2
    assert images[0].indirect_reference == images[1].indirect_reference
    assert images[0].decode_as_image().getbbox()
    if level == PdfCompressionLevel.LOSSLESS:
        original_image = PdfReader(source).pages[0]["/Resources"]["/XObject"]["/Scan"]
        assert images[0].get_data() == original_image.get_data()


def test_image_with_mask_is_kept_unchanged(tmp_path):
    image = jpeg_stream(120, 80)
    image[NameObject("/Mask")] = ArrayObject([NumberObject(0), NumberObject(0)])
    source = tmp_path / "蒙版.pdf"
    write_text_pdf(source, image)
    result = compress_pdf(source, tmp_path, PdfCompressionLevel.SMALL, Event())
    output_image = PdfReader(result.path).pages[0]["/Resources"]["/XObject"]["/Scan"]
    assert output_image["/Mask"] == [0, 0]
    assert output_image.get_data() == image.get_data()


def test_blank_document_without_savings_does_not_create_an_output(tmp_path):
    source = tmp_path / "已很小.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.write(source)
    result = compress_pdf(source, tmp_path, PdfCompressionLevel.LOSSLESS, Event())
    assert result.path is None
    assert result.compressed_size >= result.original_size
    assert list(tmp_path.iterdir()) == [source]


@pytest.mark.parametrize("encrypted", [True, False])
def test_encrypted_and_damaged_sources_are_rejected(tmp_path, encrypted):
    source = tmp_path / "材料.pdf"
    if encrypted:
        writer = PdfWriter()
        writer.add_blank_page(width=100, height=100)
        writer.encrypt("test-password")
        writer.write(source)
    else:
        source.write_bytes(b"broken")
    with pytest.raises(TaskError, match="有密码保护" if encrypted else "无法读取"):
        compress_pdf(source, tmp_path, PdfCompressionLevel.SMALL, Event())
    assert list(tmp_path.iterdir()) == [source]


def test_cancelling_at_last_page_does_not_publish_a_result(tmp_path):
    source = tmp_path / "文件.pdf"
    write_text_pdf(source)
    cancellation = Event()

    def cancel_on_last_page(path, completed, total):
        if completed == total:
            cancellation.set()

    with pytest.raises(TaskCancelled):
        compress_pdf(
            source, tmp_path, PdfCompressionLevel.LOSSLESS, cancellation, cancel_on_last_page
        )
    assert list(tmp_path.iterdir()) == [source]


@pytest.mark.parametrize("signed", [True, False])
def test_signature_value_is_distinguished_from_an_empty_signature_field(tmp_path, signed):
    source = tmp_path / "签名栏.pdf"
    writer = PdfWriter()
    page = writer.add_blank_page(100, 100)
    stream = DecodedStreamObject()
    stream.set_data(b"q Q\n" * 1000)
    page[NameObject("/Contents")] = writer._add_object(stream)
    value = DictionaryObject({NameObject("/Type"): NameObject("/Sig")}) if signed else NullObject()
    field = DictionaryObject(
        {
            NameObject("/FT"): NameObject("/Sig"),
            NameObject("/T"): TextStringObject("signature-field"),
            NameObject("/V"): value,
        }
    )
    writer.root_object[NameObject("/AcroForm")] = DictionaryObject(
        {NameObject("/Fields"): ArrayObject([writer._add_object(field)])}
    )
    writer.write(source)

    if signed:
        with pytest.raises(TaskError, match="包含数字签名"):
            compress_pdf(source, tmp_path, PdfCompressionLevel.LOSSLESS, Event())
        assert list(tmp_path.iterdir()) == [source]
    else:
        result = compress_pdf(source, tmp_path, PdfCompressionLevel.LOSSLESS, Event())
        assert result.path is not None
        assert "signature-field" in PdfReader(result.path).get_fields()
