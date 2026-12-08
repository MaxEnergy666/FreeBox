import os
from hashlib import sha256
from pathlib import Path
from threading import Event

import pytest
from PIL import Image, ImageDraw, ImageFont
from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog

from freebox.core.errors import TaskCancelled, TaskError
from freebox.main import create_app
from freebox.tools.image.ocr import OCR_TOOL, find_ocr_engine, recognize_text, save_text
from freebox.ui.main_window import MainWindow

EXPECTED = "项目进展\nFreeBox OCR 2026\n中文识别测试"


def write_printed_sample(path: Path) -> None:
    font = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "msyh.ttc"
    if not font.is_file():
        pytest.skip("Microsoft YaHei is needed to draw the printed Chinese fixture.")
    transparent = path.suffix.lower() in (".png", ".webp")
    mode = "RGBA" if transparent else "RGB"
    background = (255, 255, 255, 0) if transparent else "white"
    with Image.new(mode, (950, 365), background) as image:
        draw = ImageDraw.Draw(image)
        face = ImageFont.truetype(str(font), 60)
        for line, text in enumerate(EXPECTED.splitlines()):
            draw.text((60, 35 + 90 * line), text, font=face, fill="black")
        image.save(path)


@pytest.fixture(scope="module")
def ocr_engine() -> Path:
    engine = find_ocr_engine()
    if engine is None:
        pytest.skip("Prepare the Tesseract runtime to run the integration tests.")
    return engine


@pytest.mark.integration
@pytest.mark.parametrize("suffix", [".png", ".jpg", ".webp", ".bmp"])
def test_recognizes_printed_chinese_english_in_order(tmp_path, ocr_engine, suffix):
    source = tmp_path / f"混合 文档{suffix}"
    write_printed_sample(source)
    before = sha256(source.read_bytes()).digest()

    result = recognize_text(source, Event(), engine=ocr_engine)

    assert "\n".join(line for line in result.splitlines() if line) == EXPECTED
    assert sha256(source.read_bytes()).digest() == before
    assert list(tmp_path.iterdir()) == [source]


@pytest.mark.integration
def test_recognizes_with_unicode_temp_directory(tmp_path, ocr_engine, monkeypatch):
    temporary = tmp_path / "临时 工作 📄"
    temporary.mkdir()
    monkeypatch.setenv("TMP", str(temporary))
    monkeypatch.setenv("TEMP", str(temporary))
    source = tmp_path / "混合 文档.png"
    write_printed_sample(source)

    result = recognize_text(source, Event(), engine=ocr_engine)

    assert "\n".join(line for line in result.splitlines() if line) == EXPECTED
    assert not list(temporary.iterdir())


@pytest.mark.integration
def test_handles_blank_and_damaged_image(tmp_path, ocr_engine):
    blank = tmp_path / "空白 图.jpg"
    broken = tmp_path / "损坏 图.png"
    with Image.new("RGB", (950, 365), "white") as image:
        image.save(blank)
    broken.write_bytes(b"not an image")

    assert recognize_text(blank, Event(), engine=ocr_engine) == ""
    with pytest.raises(TaskError, match="损坏"):
        recognize_text(broken, Event(), engine=ocr_engine)


def test_pre_cancel_does_not_open_image(tmp_path):
    cancellation = Event()
    cancellation.set()
    with pytest.raises(TaskCancelled):
        recognize_text(tmp_path / "missing.png", cancellation)


def test_save_utf8_keeps_existing_file(tmp_path):
    target = tmp_path / "识别 文字.txt"
    target.write_text("already here", encoding="utf-8")
    saved = save_text(target, EXPECTED)

    assert target.read_text(encoding="utf-8") == "already here"
    assert saved.name == "识别 文字 (2).txt"
    assert saved.read_bytes() == EXPECTED.encode("utf-8")
    assert set(tmp_path.iterdir()) == {target, saved}


@pytest.mark.integration
def test_window_recognizes_selects_copies_and_saves(tmp_path, ocr_engine, monkeypatch):
    source = tmp_path / "中英 排版.png"
    write_printed_sample(source)
    target = tmp_path / "导出 文字.txt"
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(source), ""))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args, **kwargs: (str(target), ""))
    app = QApplication.instance() or create_app()
    window = MainWindow()
    window.show()
    page = window.ocr_page
    try:
        window.search.setText("OCR")
        assert window.cards[OCR_TOOL].isVisible()
        QTest.mouseClick(window.tool_links[OCR_TOOL], Qt.MouseButton.LeftButton)
        assert page.isVisible()
        QTest.mouseClick(page.choose_image, Qt.MouseButton.LeftButton)
        QTest.mouseClick(page.start, Qt.MouseButton.LeftButton)
        for _ in range(200):
            if page.task is None:
                break
            QTest.qWait(50)
        assert page.task is None
        text = page.result.toPlainText()
        assert "\n".join(line for line in text.splitlines() if line) == EXPECTED

        page.result.setFocus()
        page.result.moveCursor(QTextCursor.MoveOperation.Start)
        QTest.keyClick(page.result, Qt.Key.Key_End, Qt.KeyboardModifier.ShiftModifier)
        QTest.keyClick(page.result, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
        assert QApplication.clipboard().text() == EXPECTED.splitlines()[0]
        QTest.mouseClick(page.copy_all, Qt.MouseButton.LeftButton)
        assert QApplication.clipboard().text() == text
        QTest.mouseClick(page.save, Qt.MouseButton.LeftButton)
        assert target.read_bytes() == text.encode("utf-8")
    finally:
        window.close()
        if page.task is not None:
            page.task.wait(10_000)
        app.processEvents()
