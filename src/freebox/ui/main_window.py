from functools import partial

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from freebox import __version__
from freebox.core.tool_registry import ToolInfo
from freebox.tools.document.word_to_pdf import WORD_TOOL, find_engine
from freebox.tools.file.excel_to_csv import EXCEL_TO_CSV_TOOL
from freebox.tools.file.rename import RENAME_TOOL
from freebox.tools.image.background import BACKGROUND_TOOL
from freebox.tools.image.compression import COMPRESS_IMAGE_TOOL
from freebox.tools.image.id_photo import ID_PHOTO_TOOL
from freebox.tools.image.ocr import OCR_TOOL
from freebox.tools.image.processing import CONVERT_IMAGE_TOOL, RESIZE_IMAGE_TOOL
from freebox.tools.pdf.compression import PDF_COMPRESS_TOOL
from freebox.tools.pdf.merge import MERGE_TOOL
from freebox.tools.pdf.pages import PAGES_TOOL
from freebox.tools.text.qrcode import QRCODE_TOOL
from freebox.ui.pages.background import BackgroundPage
from freebox.ui.pages.compression import CompressionSettings
from freebox.ui.pages.excel_to_csv import ExcelToCsvPage
from freebox.ui.pages.id_photo import IdPhotoPage
from freebox.ui.pages.image import ConvertSettings, ImagePage, ResizeSettings
from freebox.ui.pages.merge import MergePage
from freebox.ui.pages.ocr import OcrPage
from freebox.ui.pages.pdf_compression import PdfCompressionPage
from freebox.ui.pages.pdf_pages import PdfPagesPage
from freebox.ui.pages.qrcode import QrcodePage
from freebox.ui.pages.rename import RenamePage
from freebox.ui.pages.settings import SettingsPage
from freebox.ui.pages.word import WordPage
from freebox.ui.preferences import Preferences
from freebox.ui.widgets import button, label, picture


class MainWindow(QMainWindow):
    def __init__(self, preferences: Preferences | None = None) -> None:
        super().__init__()
        self.setWindowTitle("FreeBox")
        self.setMinimumSize(720, 440)
        self.resize(1060, 716)

        self.preferences = preferences if preferences is not None else Preferences()
        self.settings_page = SettingsPage(self.preferences)
        self.word_page = WordPage()
        self.merge_page = MergePage()
        self.pdf_pages_page = PdfPagesPage()
        self.pdf_compress_page = PdfCompressionPage()
        self.image_convert_page = ImagePage(CONVERT_IMAGE_TOOL, ConvertSettings())
        self.image_resize_page = ImagePage(RESIZE_IMAGE_TOOL, ResizeSettings())
        self.image_compress_page = ImagePage(COMPRESS_IMAGE_TOOL, CompressionSettings())
        self.id_photo_page = IdPhotoPage()
        self.ocr_page = OcrPage()
        self.background_page = BackgroundPage()
        self.qrcode_page = QrcodePage()
        self.excel_page = ExcelToCsvPage()
        self.rename_page = RenamePage()
        self.tools = {
            WORD_TOOL: self.word_page,
            MERGE_TOOL: self.merge_page,
            PAGES_TOOL: self.pdf_pages_page,
            PDF_COMPRESS_TOOL: self.pdf_compress_page,
            CONVERT_IMAGE_TOOL: self.image_convert_page,
            RESIZE_IMAGE_TOOL: self.image_resize_page,
            COMPRESS_IMAGE_TOOL: self.image_compress_page,
            ID_PHOTO_TOOL: self.id_photo_page,
            OCR_TOOL: self.ocr_page,
            BACKGROUND_TOOL: self.background_page,
            QRCODE_TOOL: self.qrcode_page,
            EXCEL_TO_CSV_TOOL: self.excel_page,
            RENAME_TOOL: self.rename_page,
        }
        self.cards: dict[ToolInfo, QFrame] = {}

        root = QWidget(objectName="Shell")
        shell = QHBoxLayout(root)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)
        self.setCentralWidget(root)

        rail = QFrame(objectName="Rail")
        rail.setFixedWidth(204)
        sidebar = QVBoxLayout(rail)
        sidebar.setContentsMargins(16, 24, 16, 16)
        sidebar.setSpacing(9)
        logo = QHBoxLayout()
        logo.setContentsMargins(6, 0, 0, 0)
        logo.setSpacing(10)
        logo.addWidget(picture("freebox", 37))
        logo.addWidget(label("FreeBox", "Brand"), 1)
        sidebar.addLayout(logo)
        sidebar.addSpacing(26)

        self.navigation = QScrollArea(objectName="ToolNavigation")
        self.navigation.setFrameShape(QFrame.Shape.NoFrame)
        self.navigation.setWidgetResizable(True)
        self.navigation.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        nav_content = QWidget()
        nav_content.setAutoFillBackground(False)
        nav_links = QVBoxLayout(nav_content)
        nav_links.setContentsMargins(0, 0, 0, 0)
        nav_links.setSpacing(9)
        self.home_link = button(self.tr("首页"), "Nav")
        self.home_link.setCheckable(True)
        self.home_link.clicked.connect(self.show_home)
        nav_links.addWidget(self.home_link)
        self.tool_links = {}
        for info in self.tools:
            link = button(self.tr(info.title), "Nav")
            link.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            link.setCheckable(True)
            link.clicked.connect(partial(self.open_tool, info))
            self.tool_links[info] = link
            nav_links.addWidget(link)
        nav_links.addStretch()
        self.navigation.setWidget(nav_content)
        self.navigation.viewport().setAutoFillBackground(False)
        sidebar.addWidget(self.navigation, 1)
        self.settings_link = button(self.tr("设置"), "Nav")
        self.settings_link.setCheckable(True)
        self.settings_link.clicked.connect(self.show_settings)
        sidebar.addWidget(self.settings_link)
        github = button(self.tr("GitHub 项目"), "Nav")
        github.clicked.connect(self.open_project)
        sidebar.addWidget(github)
        about = button(self.tr("关于 FreeBox"), "Nav")
        about.clicked.connect(self.show_about)
        sidebar.addWidget(about)
        foot = QFrame(objectName="RailFooter")
        foot_layout = QHBoxLayout(foot)
        foot_layout.setContentsMargins(8, 12, 4, 0)
        foot_layout.addWidget(label(self.tr("本地运行"), "Offline"), 1)
        foot_layout.addWidget(label(f"v{__version__}", "Version"))
        sidebar.addWidget(foot)
        shell.addWidget(rail)

        workspace = QWidget()
        workspace_layout = QVBoxLayout(workspace)
        workspace_layout.setContentsMargins(0, 0, 0, 0)
        workspace_layout.setSpacing(0)
        header = QFrame(objectName="TopBar")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(34, 13, 34, 13)
        self.breadcrumb = label("", "Breadcrumb")
        header_layout.addWidget(self.breadcrumb)
        header_layout.addStretch()
        workspace_layout.addWidget(header)

        self.stack = QStackedWidget()
        self.stack.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.home = self.build_home()
        self.page_views = {self.home: self.home}
        self.stack.addWidget(self.home)
        for page in self.tools.values():
            page.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        for page in (*self.tools.values(), self.settings_page):
            view = QScrollArea()
            view.setFrameShape(QFrame.Shape.NoFrame)
            view.setWidgetResizable(True)
            view.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            view.setWidget(page)
            view.viewport().setAutoFillBackground(False)
            page.setAutoFillBackground(False)
            self.page_views[page] = view
            self.stack.addWidget(view)
        workspace_layout.addWidget(self.stack, 1)
        shell.addWidget(workspace, 1)
        QShortcut(QKeySequence.StandardKey.Find, self, self.focus_search)
        self.show_home()

    def build_home(self) -> QWidget:
        home = QWidget()
        content = QVBoxLayout(home)
        content.setContentsMargins(34, 28, 34, 28)
        content.setSpacing(16)

        intro = QFrame(objectName="Intro")
        intro_layout = QVBoxLayout(intro)
        intro_layout.setContentsMargins(24, 21, 24, 24)
        intro_layout.setSpacing(10)
        intro_layout.addWidget(label(self.tr("个人效率工具箱"), "PageTitle"))
        intro_layout.addWidget(label(self.tr("文件在本机处理，无需上传。"), "Muted"))
        self.search = QLineEdit()
        self.search.setObjectName("ToolSearch")
        self.search.setAccessibleName(self.tr("搜索工具"))
        self.search.setPlaceholderText(self.tr("搜索工具，例如 Word 或 PDF"))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter_tools)
        self.search.returnPressed.connect(self.open_search_result)
        intro_layout.addWidget(self.search)
        content.addWidget(intro)

        content.addSpacing(10)
        content.addWidget(label(self.tr("常用工具"), "SectionTitle"))
        for info in self.tools:
            card = QFrame(objectName="Panel")
            row = QHBoxLayout(card)
            row.setContentsMargins(18, 19, 18, 19)
            row.setSpacing(16)
            row.addWidget(picture(info.icon, 56))
            details = QVBoxLayout()
            details.setSpacing(3)
            details.addWidget(label(self.tr(info.title), "CardTitle"))
            description = label(self.tr(info.description), "Muted")
            description.setWordWrap(True)
            details.addWidget(description)
            row.addLayout(details, 1)
            use = button(self.tr("打开工具"), "Primary")
            use.clicked.connect(partial(self.open_tool, info))
            row.addWidget(use)
            self.cards[info] = card
            content.addWidget(card)

        self.empty = label(self.tr("没有找到匹配的工具。"), "Muted")
        self.empty.hide()
        content.addWidget(self.empty)
        self.more = label(self.tr("更多工具（计划） · 音频转文字等功能将在首发后安排。"), "Muted")
        self.more.setWordWrap(True)
        content.addWidget(self.more)
        content.addStretch()
        scroll = QScrollArea(objectName="ToolHome")
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(home)
        scroll.viewport().setAutoFillBackground(False)
        home.setAutoFillBackground(False)
        return scroll

    def filter_tools(self, query: str) -> None:
        terms = query.casefold().split()
        found = False
        for info, card in self.cards.items():
            searchable = " ".join(
                (info.title, info.category, info.description, *info.formats, *info.aliases)
            ).casefold()
            visible = all(term in searchable for term in terms)
            card.setVisible(visible)
            found = found or visible
        self.empty.setVisible(not found)
        self.more.setVisible(not terms)

    def show_home(self) -> None:
        self.show_page(self.home)
        self.breadcrumb.setText(self.tr("首页"))
        self.home_link.setChecked(True)
        self.settings_link.setChecked(False)
        for link in self.tool_links.values():
            link.setChecked(False)
        self.navigation.ensureWidgetVisible(self.home_link, 0, 0)

    def focus_search(self) -> None:
        self.show_home()
        self.home.verticalScrollBar().setValue(0)
        self.search.setFocus()
        self.search.selectAll()

    def open_search_result(self) -> None:
        if self.search.text().strip():
            for info, card in self.cards.items():
                if not card.isHidden():
                    self.open_tool(info)
                    return

    def show_page(self, page: QWidget) -> None:
        view = self.page_views[page]
        self.stack.setCurrentWidget(view)
        view.horizontalScrollBar().setValue(0)
        view.verticalScrollBar().setValue(0)

    def show_settings(self) -> None:
        self.settings_page.refresh_controls()
        self.show_page(self.settings_page)
        self.breadcrumb.setText(self.tr("设置"))
        self.home_link.setChecked(False)
        self.settings_link.setChecked(True)
        for link in self.tool_links.values():
            link.setChecked(False)
        self.settings_page.choose_folder.setFocus()

    def open_tool(self, info: ToolInfo) -> None:
        page = self.tools[info]
        if page.task is None:
            if isinstance(page, WordPage):
                page.engine = find_engine()
            page.refresh_controls()
        self.show_page(page)
        page.setFocus()
        self.breadcrumb.setText(f"{self.tr(info.category)}  /  {self.tr(info.title)}")
        self.home_link.setChecked(False)
        self.settings_link.setChecked(False)
        for tool, link in self.tool_links.items():
            link.setChecked(tool == info)
        self.navigation.ensureWidgetVisible(self.tool_links[info], 0, 0)

    def open_project(self) -> None:
        QDesktopServices.openUrl(QUrl("https://github.com/MaxEnergy666/FreeBox"))

    def show_about(self) -> None:
        QMessageBox.about(
            self,
            self.tr("关于 FreeBox"),
            f"<h3>FreeBox {__version__}</h3>"
            f"<p>{self.tr('免费、开源的本地个人效率工具箱。')}</p>"
            f"<p>{self.tr('项目代码采用 MIT 许可证。')}</p>",
        )

    def closeEvent(self, event) -> None:
        running = [page for page in self.tools.values() if page.task is not None]
        if not running:
            super().closeEvent(event)
            return
        for page in running:
            page.closing = True
            page.cancel_conversion()
        event.ignore()
