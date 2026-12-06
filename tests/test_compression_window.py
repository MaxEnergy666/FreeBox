from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog

from freebox.main import create_app
from freebox.tools.image.compression import COMPRESS_IMAGE_TOOL, CompressionMode
from freebox.ui.main_window import MainWindow
from tests.test_image_window import wait_for_batch


def test_compression_window_shows_current_options_and_batch_results(tmp_path, monkeypatch):
    app = QApplication.instance() or create_app()
    window = MainWindow()
    page = window.image_compress_page
    settings = page.settings
    original = tmp_path / "横向 样张.bmp"
    broken = tmp_path / "损坏 图片.png"
    destination = tmp_path / "自选 结果"
    destination.mkdir()
    Image.new("RGB", (360, 240), "#28897e").save(original)
    broken.write_bytes(b"synthetic unreadable image")
    mouse = Qt.MouseButton.LeftButton
    monkeypatch.setattr(
        QFileDialog, "getOpenFileNames", lambda *args: ([str(broken), str(original)], "")
    )
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *args: str(destination))

    window.resize(820, 605)
    window.show()
    try:
        app.processEvents()
        window.search.setText("图片 压缩")
        assert window.cards[COMPRESS_IMAGE_TOOL].isVisible()
        QTest.mouseClick(window.tool_links[COMPRESS_IMAGE_TOOL], mouse)
        assert settings.mode.currentData() == CompressionMode.QUALITY
        assert settings.quality.isVisible()
        settings.quality.setValue(42)
        assert "42%" in settings.quality_value.text()

        settings.mode.setCurrentIndex(settings.mode.findData(CompressionMode.TARGET))
        assert not settings.quality.isVisible()
        assert settings.target.isVisible()
        assert not settings.allow_resize.isChecked()
        for limit in (100 * 1024, 200 * 1024, 500 * 1024, 1024**2, 2 * 1024**2):
            assert settings.target.findData(limit) >= 0
        settings.target.setCurrentIndex(settings.target.findData(None))
        assert settings.target_amount.isVisible()
        settings.target_unit.setCurrentIndex(settings.target_unit.findData(1024))
        settings.target_amount.setValue(0.03)
        assert settings.options().target_bytes == 30
        settings.target_amount.setValue(100.5)
        assert settings.options().target_bytes == 102_912

        QTest.mouseClick(page.choose, mouse)
        QTest.mouseClick(page.choose_folder, mouse)
        QTest.mouseClick(page.start, mouse)
        wait_for_batch(app, page)

        assert "成功 1 / 2 · 未压缩 1" in page.summary.text()
        broken_row = page.files.topLevelItem(0)
        page.files.setCurrentItem(broken_row)
        assert broken_row.text(3) == "未压缩"
        assert "无法识别" in page.detail.text()

        page.files.setCurrentItem(page.files.topLevelItem(1))
        assert "体积减少" in page.detail.text()
        assert "360 × 240 → 360 × 240" in page.detail.text()
        output = next(destination.iterdir())
        assert output.stat().st_size <= 102_912
        with Image.open(output) as image:
            assert image.format == "WEBP"
            assert image.size == (360, 240)
        opened = []
        monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(url) or True)
        QTest.mouseClick(page.open_file, mouse)
        QTest.mouseClick(page.open_folder, mouse)
        assert [url.toLocalFile() for url in opened] == [output.as_posix(), destination.as_posix()]
    finally:
        window.close()
        if page.task is not None:
            page.task.wait(15_000)
        app.processEvents()
