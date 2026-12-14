from time import monotonic, sleep

from PIL import Image
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QColorDialog, QFileDialog

from freebox.main import create_app
from freebox.tools.image.compression import COMPRESS_IMAGE_TOOL
from freebox.tools.image.id_photo import ID_PHOTO_TOOL
from freebox.tools.image.processing import CONVERT_IMAGE_TOOL, RESIZE_IMAGE_TOOL, ImageFormat
from freebox.ui.main_window import MainWindow


def wait_for_batch(app, page):
    deadline = monotonic() + 15
    while page.task is not None and monotonic() < deadline:
        app.processEvents()
        sleep(0.02)
    assert page.task is None


def test_image_options_in_narrow_window():
    app = QApplication.instance() or create_app()
    window = MainWindow()
    window.resize(720, 440)
    window.show()
    try:
        assert QTest.qWaitForWindowExposed(window)
        for tool in (CONVERT_IMAGE_TOOL, RESIZE_IMAGE_TOOL, COMPRESS_IMAGE_TOOL, ID_PHOTO_TOOL):
            window.open_tool(tool)
            page = window.tools[tool]
            view = window.page_views[page]
            if tool == CONVERT_IMAGE_TOOL:
                combo = page.settings.format
                view.ensureWidgetVisible(combo)
                edge = QPoint(combo.width() - 10, combo.height() // 2)
                QTest.mouseClick(combo, Qt.MouseButton.LeftButton, pos=edge)
                assert combo.view().isVisible()
                QTest.keyClick(combo.view(), Qt.Key.Key_Down)
                QTest.keyClick(combo.view(), Qt.Key.Key_Return)
                assert combo.currentData() == ImageFormat.JPEG
                assert page.settings.quality.isVisible()
            elif tool == RESIZE_IMAGE_TOOL:
                page.settings.mode.setCurrentIndex(2)
            elif tool == COMPRESS_IMAGE_TOOL:
                page.settings.mode.setCurrentIndex(1)
                page.settings.target.setCurrentIndex(page.settings.target.findData(None))
                assert page.settings.target_unit.isVisible()
            else:
                page.preset.setCurrentIndex(page.preset.findData(None))
                assert page.photo_height.isVisible()
            app.processEvents()
            assert view.horizontalScrollBar().maximum() == 0, tool.id
            window.return_to_catalog()
    finally:
        window.close()


def test_image_tools_process_batch_and_show_real_results(tmp_path, monkeypatch):
    app = QApplication.instance() or create_app()
    window = MainWindow()
    conversion, resize = window.image_convert_page, window.image_resize_page
    sample_dir = tmp_path / "图片 样张"
    sample_dir.mkdir()
    landscape = sample_dir / "横图.png"
    portrait = sample_dir / "竖图.jpeg"
    broken = sample_dir / "损坏.png"
    output_dir = tmp_path / "自选 输出"
    output_dir.mkdir()
    Image.new("RGBA", (80, 40), (200, 80, 20, 0)).save(landscape)
    Image.new("RGB", (40, 80), "red").save(portrait)
    broken.write_bytes(b"malformed")
    mouse = Qt.MouseButton.LeftButton
    monkeypatch.setattr(
        QFileDialog, "getOpenFileNames", lambda *args: ([str(broken), str(landscape)], "")
    )
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *args: str(output_dir))
    monkeypatch.setattr(QColorDialog, "getColor", lambda *args: QColor("#9A6BE9"))

    window.show()
    try:
        app.processEvents()
        window.search.setText("图片 png")
        assert window.cards[CONVERT_IMAGE_TOOL].isVisible()
        assert window.cards[RESIZE_IMAGE_TOOL].isVisible()
        QTest.mouseClick(window.cards[CONVERT_IMAGE_TOOL], mouse)
        assert conversion.isVisible()
        assert not conversion.settings.quality.isVisible()
        QTest.mouseClick(conversion.choose, mouse)
        QTest.mouseClick(conversion.choose_folder, mouse)
        conversion.settings.format.setCurrentIndex(
            conversion.settings.format.findData(ImageFormat.BMP)
        )
        QTest.mouseClick(conversion.settings.background, mouse)
        QTest.mouseClick(conversion.start, mouse)
        wait_for_batch(app, conversion)

        assert "成功 1 / 2 · 失败 1" in conversion.summary.text()
        assert conversion.files.topLevelItem(0).text(3) == "处理失败"
        assert "无法识别" in conversion.files.topLevelItem(0).toolTip(3)
        output = output_dir / "横图.bmp"
        with Image.open(output) as image:
            assert image.size == (80, 40)
            assert image.getpixel((20, 20)) == (154, 107, 233)
        opened = []
        monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(url) or True)
        QTest.mouseClick(conversion.open_file, mouse)
        QTest.mouseClick(conversion.open_folder, mouse)
        assert [url.toLocalFile() for url in opened] == [output.as_posix(), output_dir.as_posix()]

        QTest.mouseClick(window.category_links[RESIZE_IMAGE_TOOL.category], mouse)
        QTest.mouseClick(window.cards[RESIZE_IMAGE_TOOL], mouse)
        assert resize.isVisible()
        resize.add_files([str(landscape), str(portrait)])
        assert resize.settings.lock_ratio.isChecked()
        QTest.mouseClick(resize.start, mouse)
        assert "请输入至少一个" in resize.summary.text()
        resize.settings.width.setValue(30)
        resize.settings.height.setValue(30)
        QTest.mouseClick(resize.start, mouse)
        wait_for_batch(app, resize)

        assert "成功 2 / 2" in resize.summary.text()
        assert resize.files.topLevelItem(0).text(2) == "30 × 15"
        assert resize.files.topLevelItem(1).text(2) == "15 × 30"
        with Image.open(sample_dir / "横图 - 30x15.png") as image:
            assert image.size == (30, 15)
            assert image.getchannel("A").getextrema() == (0, 0)
        with Image.open(sample_dir / "竖图 - 15x30.jpg") as image:
            assert image.size == (15, 30)
    finally:
        window.close()
        for page in (conversion, resize):
            if page.task is not None:
                page.task.wait(15_000)
        app.processEvents()
