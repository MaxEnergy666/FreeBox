import errno
from threading import Event
from time import monotonic, sleep

import pytest
from pypdf import PdfReader, PdfWriter
from PySide6.QtCore import Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog

from freebox.core.errors import TaskCancelled, TaskError
from freebox.main import create_app
from freebox.tools.pdf.pages import PAGES_TOOL, PageMode, PageSelection, process_pdf_pages
from freebox.ui.main_window import MainWindow
from tests.sample_documents import write_pdf


@pytest.fixture
def source(tmp_path):
    path = tmp_path / "分页 样张.PDF"
    write_pdf(path, (401, 402, 403, 404, 405))
    return path


@pytest.mark.parametrize(
    ("selection", "expected"),
    [
        (PageSelection(PageMode.INDIVIDUAL), [[401], [402], [403], [404], [405]]),
        (PageSelection(PageMode.FIXED, group_size=2), [[401, 402], [403, 404], [405]]),
        (PageSelection(PageMode.RANGES, ranges="５， 1–2、5"), [[405], [401, 402], [405]]),
        (PageSelection(PageMode.EXTRACT, ranges="5, 1 - 2, 5"), [[405, 401, 402, 405]]),
    ],
)
def test_pdf_page_modes_preserve_order_and_existing_outputs(source, selection, expected):
    original = source.read_bytes()
    destination = source.parent
    existing_folder = destination / f"{source.stem} - 拆分"
    existing_folder.mkdir()
    existing_output = destination / f"{source.stem} - 提取.pdf"
    existing_output.write_bytes(b"existing")

    result = process_pdf_pages(source, destination, selection, Event())

    assert result.pages == sum(map(len, expected))
    assert [[page.mediabox.width for page in PdfReader(p).pages] for p in result.paths] == expected
    if selection.mode == PageMode.EXTRACT:
        assert result.paths[0].name == f"{existing_output.stem} (2).pdf"
    else:
        assert all(path.parent.name == f"{existing_folder.name} (2)" for path in result.paths)
    assert source.read_bytes() == original
    assert not list(existing_folder.iterdir())
    assert existing_output.read_bytes() == b"existing"
    assert not list(destination.glob(".freebox-*"))


@pytest.mark.parametrize(
    ("ranges", "message"),
    [
        (" ", "请输入"),
        ("1,,3", "格式有误"),
        ("1,2-", "格式有误"),
        ("1,2,", "格式有误"),
        ("1,0", "页码须为 1 至 5"),
        ("1,6", "页码须为 1 至 5"),
        ("4-2", "起始页"),
    ],
)
def test_rejects_bad_ranges_before_creating_output(source, ranges, message):
    with pytest.raises(TaskError, match=message):
        process_pdf_pages(
            source, source.parent, PageSelection(PageMode.RANGES, ranges=ranges), Event()
        )
    assert set(source.parent.iterdir()) == {source}


@pytest.mark.parametrize("stage", ["read", "copy", "write"])
def test_cancel_inside_a_single_extraction(source, monkeypatch, stage):
    from freebox.tools.pdf.source import _PdfStream

    cancelled = Event()
    calls = 0
    target, name = {
        "read": (_PdfStream, "read"),
        "copy": (PdfWriter, "add_page"),
        "write": (_PdfStream, "write"),
    }[stage]
    original = getattr(target, name)

    def interrupt(*args, **kwargs):
        nonlocal calls
        result = original(*args, **kwargs)
        calls += 1
        if calls == 2:
            cancelled.set()
        return result

    monkeypatch.setattr(target, name, interrupt)
    original_bytes = source.read_bytes()
    with pytest.raises(TaskCancelled):
        process_pdf_pages(
            source, source.parent, PageSelection(PageMode.EXTRACT, ranges="1-5"), cancelled
        )
    assert calls == 2
    assert source.read_bytes() == original_bytes
    assert set(source.parent.iterdir()) == {source}


def test_cancel_after_writing_a_split_part(source):
    cancelled = Event()
    reports = []

    def report(path, completed, total):
        reports.append((path, completed, total))
        if completed == 1:
            cancelled.set()

    with pytest.raises(TaskCancelled):
        process_pdf_pages(
            source, source.parent, PageSelection(PageMode.INDIVIDUAL), cancelled, report
        )
    assert reports == [(source, 0, 5), (source, 1, 5)]
    assert set(source.parent.iterdir()) == {source}


def test_save_failure_removes_partial_split(source, monkeypatch):
    original_write = PdfWriter.write
    writes = 0

    def fail_second_write(writer, stream):
        nonlocal writes
        writes += 1
        if writes == 2:
            raise OSError(errno.ENOSPC, "simulated full drive")
        return original_write(writer, stream)

    monkeypatch.setattr(PdfWriter, "write", fail_second_write)
    with pytest.raises(TaskError, match="磁盘空间不足"):
        process_pdf_pages(source, source.parent, PageSelection(PageMode.INDIVIDUAL), Event())
    assert writes == 2
    assert set(source.parent.iterdir()) == {source}


def test_pdf_pages_window_rejects_invalid_range_then_extracts(source, tmp_path, monkeypatch):
    app = QApplication.instance() or create_app()
    window = MainWindow()
    window.show()
    page = window.pdf_pages_page

    def finish_task():
        deadline = monotonic() + 15
        while page.task is not None and monotonic() < deadline:
            app.processEvents()
            sleep(0.02)
        assert page.task is None

    destination = tmp_path / "自选 输出"
    destination.mkdir()
    mouse = Qt.MouseButton.LeftButton
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(source), ""))
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *args: str(destination))
    try:
        app.processEvents()
        window.search.setText("PDF 提取")
        assert window.cards[PAGES_TOOL].isVisible()
        QTest.mouseClick(window.cards[PAGES_TOOL], mouse)
        assert page.isVisible()
        QTest.mouseClick(page.choose, mouse)
        finish_task()
        assert page.source_details.text() == "共 5 页"
        QTest.mouseClick(page.change_output, mouse)
        page.mode.setCurrentIndex(page.mode.findData(PageMode.EXTRACT))
        assert page.ranges.isVisible()
        QTest.keyClicks(page.ranges, "6")
        QTest.mouseClick(page.start, mouse)
        finish_task()
        assert "页码须为 1 至 5" in page.summary.text()
        assert not list(destination.iterdir())
        page.ranges.clear()
        QTest.keyClicks(page.ranges, "3,1")
        QTest.mouseClick(page.start, mouse)
        finish_task()

        assert page.result is not None
        path = page.result.paths[0]
        assert path.parent == destination
        assert [p.mediabox.width for p in PdfReader(path).pages] == [403, 401]
        assert "2 页" in page.summary.text()
        opened = []
        monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(url) or True)
        QTest.mouseClick(page.open_file, mouse)
        QTest.mouseClick(page.open_folder, mouse)
        assert [url.toLocalFile() for url in opened] == [path.as_posix(), destination.as_posix()]
    finally:
        window.close()
        if page.task is not None:
            page.task.wait(15_000)
        app.processEvents()
