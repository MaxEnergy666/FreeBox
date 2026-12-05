import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event

import pytest
from msoffcrypto.format.ooxml import OOXMLFile
from pypdf import PdfReader

from freebox.core.errors import TaskCancelled, TaskError
from freebox.core.output import publish_file
from freebox.tools.document import word_to_pdf
from freebox.tools.document.word_to_pdf import convert_word


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("missing.docx", None, "找不到这个文件"),
        ("damaged.docx", b"truncated", "文件已损坏"),
        ("damaged.doc", b"truncated", "文件已损坏"),
        ("readme.txt", b"plain text", "请选择 DOC 或 DOCX"),
    ],
)
def test_bad_input(tmp_path, name, content, message):
    source = tmp_path / name
    if content is not None:
        source.write_bytes(content)
    with pytest.raises(TaskError, match=message):
        convert_word(source, Event(), engine=Path(sys.executable))
    assert not list(tmp_path.glob("*.pdf"))


def test_reports_real_word_password(tmp_path, word_sample):
    encrypted = tmp_path / "有密码.docx"
    with word_sample.open("rb") as source, encrypted.open("wb") as target:
        OOXMLFile(source).encrypt("sample-passphrase", target)
    with pytest.raises(TaskError, match="文件有打开密码"):
        convert_word(encrypted, Event(), engine=Path(sys.executable))


def test_concurrent_outputs_preserve_existing_file(tmp_path):
    source = tmp_path / "stage"
    source.write_bytes(b"new")
    existing = tmp_path / "报告.pdf"
    existing.write_bytes(b"keep")

    def publish(_):
        return publish_file(source, tmp_path, existing.name, Event())

    with ThreadPoolExecutor(max_workers=4) as pool:
        outputs = list(pool.map(publish, range(4)))
    assert len(set(outputs)) == len(outputs)
    assert all(path.read_bytes() == b"new" for path in outputs)
    assert existing.read_bytes() == b"keep"
    assert not list(tmp_path.glob(".freebox-*"))


@pytest.mark.integration
def test_docx_preserves_content_and_existing_files(word_sample, engine, monkeypatch, tmp_path):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    before = word_sample.read_bytes()
    existing = word_sample.with_suffix(".pdf")
    existing.write_bytes(b"existing")

    output = convert_word(word_sample, Event(), engine=engine)
    assert output.name == "项目 进展 (2).pdf"
    assert output.parent == word_sample.parent
    assert word_sample.read_bytes() == before
    assert existing.read_bytes() == b"existing"
    assert not list(tmp_path.glob("freebox-*"))
    with output.open("rb") as stream:
        pdf = PdfReader(stream)
        assert len(pdf.pages) == 2
        first = pdf.pages[0].extract_text()
        assert all(
            text in first
            for text in (
                "中文内容保留",
                "English text stays readable.",
                "离线转换验证",
                "样本数",
                "Layout reference",
            )
        )
        assert len(pdf.pages[0].images) == 1
        assert "这是一段跨页验证文本" in pdf.pages[1].extract_text()


@pytest.mark.integration
def test_legacy_doc_and_custom_output(tmp_path, word_sample, engine):
    profile = tmp_path / "doc-fixture-profile"
    subprocess.run(
        [
            str(engine),
            f"-env:UserInstallation={profile.as_uri()}",
            "--headless",
            "--convert-to",
            "doc:MS Word 97",
            "--outdir",
            str(tmp_path),
            str(word_sample),
        ],
        capture_output=True,
        check=True,
        timeout=30,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    source = tmp_path / f"{word_sample.stem}.doc"
    with source.open("rb") as stream:
        assert stream.read(8) == bytes.fromhex("d0cf11e0a1b11ae1")
    destination = tmp_path / "导出 文件"
    destination.mkdir()
    output = convert_word(source, Event(), engine=engine, output_dir=destination)
    assert output.parent == destination
    with output.open("rb") as stream:
        pdf = PdfReader(stream)
        assert len(pdf.pages) == 2
        assert "中文内容保留" in pdf.pages[0].extract_text()
        assert "English text stays readable." in pdf.pages[0].extract_text()


@pytest.mark.integration
def test_cancel_stops_started_engine(word_sample, engine, monkeypatch, tmp_path):
    cancellation = Event()
    original_start = word_to_pdf._start_process
    processes = []

    def start_then_cancel(command, program):
        process = original_start(command, program)
        processes.append(process)
        cancellation.set()
        return process

    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(word_to_pdf, "_start_process", start_then_cancel)
    with pytest.raises(TaskCancelled):
        convert_word(word_sample, cancellation, engine=engine)
    assert len(processes) == 1 and processes[0].poll() is not None
    assert not word_sample.with_suffix(".pdf").exists()
    assert not list(tmp_path.glob("freebox-*"))


@pytest.mark.integration
def test_conversion_timeout_creates_no_output(word_sample, engine):
    with pytest.raises(TaskError, match="转换超时"):
        convert_word(word_sample, Event(), engine=engine, timeout=0)
    assert not word_sample.with_suffix(".pdf").exists()
