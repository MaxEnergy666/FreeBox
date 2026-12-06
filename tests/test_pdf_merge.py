import errno
import os
import tempfile
from pathlib import Path
from threading import Event
from time import monotonic, sleep

import pytest
from pypdf import PdfReader
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from freebox.core.errors import TaskCancelled, TaskError
from freebox.core.output import write_output
from freebox.main import create_app
from freebox.tools.pdf.merge import MERGE_TOOL, merge_pdfs
from freebox.tools.pdf.source import inspect_pdf
from freebox.ui.main_window import MainWindow
from tests.sample_documents import write_pdf


@pytest.fixture
def samples(tmp_path: Path) -> tuple[Path, Path]:
    directory = tmp_path / "合并 样张"
    directory.mkdir()
    first, second = directory / "正文.PDF", directory / "附件.pdf"
    write_pdf(first, (401, 402))
    write_pdf(second, (501,))
    return first, second


def test_inspect_pdf_reports_input_size_and_pages(samples):
    source, _ = samples
    result = inspect_pdf(source, Event())
    assert result.size == source.stat().st_size
    assert result.pages == 2


def test_pdf_merge_preserves_order_page_count_and_existing_files(samples):
    first, second = samples
    before = {path: path.read_bytes() for path in samples}

    merged = merge_pdfs((second, first), second.parent, second.name, Event())

    assert merged.path.name == "附件 (2).pdf"
    assert merged.pages == 3
    assert [page.mediabox.width for page in PdfReader(merged.path).pages] == [501, 401, 402]
    assert all(path.read_bytes() == contents for path, contents in before.items())
    assert not list(second.parent.glob(".freebox-*"))


@pytest.mark.parametrize(
    ("kind", "message"),
    [
        ("bad", "文件可能已损坏"),
        ("missing", "找不到"),
        ("locked", "有密码保护"),
        ("empty", "没有可处理的页面"),
    ],
)
def test_cannot_merge_unreadable_pdf(samples, tmp_path, kind, message):
    first, _ = samples
    input_path = tmp_path / "问题 样张.pdf"
    if kind == "bad":
        input_path.write_bytes(b"%PDF-1.7\ntruncated")
    elif kind == "locked":
        write_pdf(input_path, (250,), password="sample-passphrase")
    elif kind == "empty":
        write_pdf(input_path, ())

    with pytest.raises(TaskError, match=message):
        merge_pdfs((first, input_path), tmp_path, "合并失败.pdf", Event())
    assert not (tmp_path / "合并失败.pdf").exists()


def test_cancel_after_start_leaves_no_pdf_or_temporary_output(samples, tmp_path):
    cancellation = Event()
    reported = []

    def report(source, completed, total):
        reported.append((source, completed, total))
        if completed:
            cancellation.set()

    with pytest.raises(TaskCancelled):
        merge_pdfs(samples, tmp_path, "已取消.pdf", cancellation, report)
    assert reported == [(samples[0], 0, 2), (samples[1], 1, 2)]
    assert not (tmp_path / "已取消.pdf").exists()
    assert not list(tmp_path.glob(".freebox-*"))


def test_cancel_while_staging_preserves_original_output(tmp_path):
    cancellation = Event()
    original = tmp_path / "已有.pdf"
    original.write_bytes(b"existing")

    def prepare(stream):
        stream.write(b"new")
        cancellation.set()

    with pytest.raises(TaskCancelled):
        write_output(tmp_path, original.name, cancellation, prepare)
    assert set(tmp_path.iterdir()) == {original}
    assert original.read_bytes() == b"existing"


def test_output_creation_reports_permission_denied_without_retry(tmp_path, monkeypatch):
    attempts = []

    def deny_creation(path, *_args, **_kwargs):
        attempts.append(Path(path))
        raise PermissionError(errno.EACCES, "test directory denies file creation", path)

    with monkeypatch.context() as patches:
        patches.setattr(os, "open", deny_creation)
        patches.setattr(tempfile, "TMP_MAX", 2)
        with pytest.raises(PermissionError):
            write_output(tmp_path, "结果.pdf", Event(), lambda stream: stream.write(b"result"))

    assert len(attempts) == 1
    assert not list(tmp_path.iterdir())


def test_pdf_merge_window_reorders_then_writes_expected_pages(samples, tmp_path):
    app = QApplication.instance() or create_app()
    window = MainWindow()
    window.show()
    page = window.merge_page

    def finish_task():
        deadline = monotonic() + 15
        while page.task is not None and monotonic() < deadline:
            app.processEvents()
            sleep(0.02)
        assert page.task is None

    try:
        app.processEvents()
        QTest.mouseClick(window.tool_links[MERGE_TOOL], Qt.MouseButton.LeftButton)
        error_file = tmp_path / "损坏.pdf"
        error_file.write_bytes(b"invalid")
        page.add_files([str(path) for path in (*samples, error_file)])
        finish_task()
        assert page.files.topLevelItem(0).text(2) == "2"
        assert page.files.topLevelItem(2).text(3) == "无法读取"
        assert not page.start.isEnabled()
        page.files.setCurrentItem(page.files.topLevelItem(2))
        QTest.mouseClick(page.remove, Qt.MouseButton.LeftButton)
        page.files.setCurrentItem(page.files.topLevelItem(1))
        QTest.mouseClick(page.up, Qt.MouseButton.LeftButton)
        assert page.ordered_sources() == samples[::-1]
        page.filename.setText("整理后")
        QTest.mouseClick(page.start, Qt.MouseButton.LeftButton)
        finish_task()

        assert page.result is not None
        assert page.result.path.name == "整理后.pdf"
        assert page.result.pages == 3
        assert [p.mediabox.width for p in PdfReader(page.result.path).pages] == [501, 401, 402]
        assert page.open_file.isVisible()
    finally:
        window.close()
        if page.task is not None:
            page.task.wait(15_000)
        app.processEvents()
