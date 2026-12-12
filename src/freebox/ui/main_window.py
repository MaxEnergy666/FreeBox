from functools import partial

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QBoxLayout,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QStyledItemDelegate,
    QTreeWidget,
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
from freebox.ui.icons import line_icon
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
from freebox.ui.theme import apply_theme, style_widget, theme_color
from freebox.ui.theme_switch import ThemeSwitch
from freebox.ui.widgets import IconLabel, button, label, refresh_status_colors, tool_badge

PROJECT_URL = "https://github.com/MaxEnergy666/FreeBox"
CATEGORY_ICONS = {
    "PDF 与文档": "document",
    "图片处理": "image",
    "文本工具": "text",
    "文件管理": "folder",
}


def nav_button(title: str, icon: str) -> QPushButton:
    link = button(title, "Nav")
    link.setProperty("navGlyph", icon)
    link.setIconSize(QSize(18, 18))
    link.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    return link


class Catalog(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.columns = QBoxLayout(QBoxLayout.Direction.TopToBottom, self)
        self.columns.setContentsMargins(0, 0, 0, 0)
        self.columns.setSpacing(22)

    def resizeEvent(self, event) -> None:
        direction = (
            QBoxLayout.Direction.LeftToRight
            if event.size().width() >= 680
            else QBoxLayout.Direction.TopToBottom
        )
        if self.columns.direction() != direction:
            self.columns.setDirection(direction)
        super().resizeEvent(event)


class MainWindow(QMainWindow):
    def __init__(self, preferences: Preferences | None = None) -> None:
        super().__init__()
        self.setWindowTitle("FreeBox")
        self.setMinimumSize(720, 440)
        self.resize(1120, 780)

        self.preferences = preferences if preferences is not None else Preferences()
        self.dark_mode = self.preferences.dark_mode()
        apply_theme(self.dark_mode)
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
        self.cards: dict[ToolInfo, QPushButton] = {}
        self.categories = tuple(dict.fromkeys(info.category for info in self.tools))
        self.category: str | None = None
        self.catalog_scroll = 0
        self.catalog_focus: QWidget | None = None

        root = QWidget(objectName="Shell")
        root.setAutoFillBackground(True)
        shell = QHBoxLayout(root)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)
        self.setCentralWidget(root)

        self.rail = rail = QFrame(objectName="Rail")
        rail.setFixedWidth(182)
        sidebar = QVBoxLayout(rail)
        sidebar.setContentsMargins(12, 24, 12, 16)
        sidebar.setSpacing(4)
        logo = QHBoxLayout()
        logo.setContentsMargins(6, 0, 0, 0)
        logo.setSpacing(10)
        logo.addWidget(IconLabel("BrandMark", "cube", 26))
        logo.addWidget(label("FreeBox", "Brand"), 1)
        sidebar.addLayout(logo)
        sidebar.addSpacing(28)

        self.navigation = QScrollArea(objectName="ToolNavigation")
        self.navigation.setFrameShape(QFrame.Shape.NoFrame)
        self.navigation.setWidgetResizable(True)
        self.navigation.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        nav_content = QWidget()
        nav_content.setAutoFillBackground(False)
        nav_links = QVBoxLayout(nav_content)
        nav_links.setContentsMargins(0, 0, 0, 0)
        nav_links.setSpacing(5)
        self.home_link = nav_button(self.tr("全部工具"), "grid")
        self.home_link.setCheckable(True)
        self.home_link.clicked.connect(self.show_home)
        nav_links.addWidget(self.home_link)
        nav_links.addSpacing(12)
        self.category_links = {}
        for category in self.categories:
            link = nav_button(self.tr(category), CATEGORY_ICONS.get(category, "folder"))
            link.setCheckable(True)
            link.clicked.connect(partial(self.show_category, category))
            self.category_links[category] = link
            nav_links.addWidget(link)
        nav_links.addStretch()
        self.navigation.setWidget(nav_content)
        self.navigation.viewport().setAutoFillBackground(False)
        sidebar.addWidget(self.navigation, 1)
        divider = QFrame(objectName="RailDivider")
        divider.setFixedHeight(1)
        sidebar.addWidget(divider)
        sidebar.addSpacing(6)
        self.settings_link = nav_button(self.tr("设置"), "settings")
        self.settings_link.setCheckable(True)
        self.settings_link.clicked.connect(self.show_settings)
        sidebar.addWidget(self.settings_link)
        about = nav_button(self.tr("关于 FreeBox"), "info")
        about.clicked.connect(self.show_about)
        sidebar.addWidget(about)
        shell.addWidget(rail)

        workspace = QWidget()
        workspace_layout = QVBoxLayout(workspace)
        workspace_layout.setContentsMargins(0, 0, 0, 0)
        workspace_layout.setSpacing(0)
        self.back_bar = QWidget()
        back_row = QHBoxLayout(self.back_bar)
        back_row.setContentsMargins(34, 12, 34, 0)
        self.back_button = button(self.tr("返回工具列表"), "BackLink")
        self.back_button.setIconSize(QSize(16, 16))
        self.back_button.setToolTip(self.tr("返回打开工具前的位置（Alt+←）"))
        self.back_button.clicked.connect(self.return_to_catalog)
        back_row.addWidget(self.back_button, alignment=Qt.AlignmentFlag.AlignLeft)
        workspace_layout.addWidget(self.back_bar)
        self.stack = QStackedWidget()
        self.stack.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.home = self.build_home()
        self.page_views = {self.home: self.home}
        self.stack.addWidget(self.home)
        for page in self.tools.values():
            for combo in page.findChildren(QComboBox):
                combo.setItemDelegate(QStyledItemDelegate(combo))
            page.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            layout = page.layout()
            margins = layout.contentsMargins()
            layout.setContentsMargins(margins.left(), 8, margins.right(), margins.bottom())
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
        self.back_shortcut = QShortcut(QKeySequence("Alt+Left"), self, self.return_to_catalog)
        style_widget(self.rail, self.dark_mode)
        self.refresh_theme_controls()
        self.show_home()

    def build_home(self) -> QWidget:
        home = QWidget()
        content = QVBoxLayout(home)
        content.setContentsMargins(30, 30, 30, 26)
        content.setSpacing(24)
        header = QHBoxLayout()
        header.setSpacing(12)
        heading = QVBoxLayout()
        heading.setSpacing(4)
        self.catalog_title = label("", "HomeTitle")
        heading.addWidget(self.catalog_title)
        heading.addWidget(label(self.tr("文件在本机处理，无需上传。"), "Muted"))
        header.addLayout(heading, 1)
        self.search = QLineEdit()
        self.search.setObjectName("ToolSearch")
        self.search.setAccessibleName(self.tr("搜索工具"))
        self.search.setMinimumWidth(144)
        self.search.setMaximumWidth(280)
        self.search.setToolTip(self.tr("Ctrl+F 搜索全部工具"))
        self.search.setClearButtonEnabled(True)
        self.search_icon = self.search.addAction(QIcon(), QLineEdit.ActionPosition.LeadingPosition)
        self.search.textChanged.connect(self.filter_tools)
        self.search.returnPressed.connect(self.open_search_result)
        header.addWidget(self.search, 1)
        self.theme_toggle = ThemeSwitch(self.dark_mode)
        self.theme_toggle.toggled.connect(self.toggle_theme)
        header.addWidget(self.theme_toggle)
        content.addLayout(header)

        self.catalog = Catalog()
        self.groups = {}
        self.group_headers = {}
        self.catalog_columns = []
        for categories in (self.categories[::2], self.categories[1::2]):
            column = QWidget()
            column_layout = QVBoxLayout(column)
            column_layout.setContentsMargins(0, 0, 0, 0)
            column_layout.setSpacing(21)
            for category in categories:
                panel = QFrame(objectName="CatalogPanel")
                entries = QVBoxLayout(panel)
                entries.setContentsMargins(0, 0, 0, 0)
                entries.setSpacing(1)
                group_heading = QWidget()
                heading_row = QHBoxLayout(group_heading)
                heading_row.setContentsMargins(4, 4, 8, 8)
                heading_row.addWidget(label(self.tr(category), "CatalogTitle"), 1)
                count = label("", "GroupCount")
                heading_row.addWidget(count)
                entries.addWidget(group_heading)
                self.group_headers[category] = (group_heading, count)
                for info in self.tools:
                    if info.category == category:
                        card = self.build_tool_entry(info)
                        self.cards[info] = card
                        entries.addWidget(card)
                column_layout.addWidget(panel)
                self.groups[category] = panel
            column_layout.addStretch()
            self.catalog.columns.addWidget(column, 1)
            self.catalog_columns.append((column, categories))
        content.addWidget(self.catalog)

        self.empty = label(
            self.tr("没有找到匹配的工具。可以试试文件格式或其他关键词。"), "EmptySearch"
        )
        self.empty.setWordWrap(True)
        self.empty.hide()
        content.addWidget(self.empty)
        content.addStretch()
        scroll = QScrollArea(objectName="ToolHome")
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(home)
        scroll.viewport().setAutoFillBackground(False)
        home.setAutoFillBackground(False)
        return scroll

    def build_tool_entry(self, info: ToolInfo) -> QPushButton:
        title = self.tr(info.title)
        description = self.tr(info.description)
        use = button("", "ToolEntry")
        use.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        use.setAccessibleName(title)
        use.setAccessibleDescription(description)
        use.clicked.connect(partial(self.open_tool, info))

        row = QHBoxLayout(use)
        row.setContentsMargins(8, 8, 8, 8)
        row.setSpacing(11)
        icon = tool_badge(info, 34)
        details = QWidget()
        text = QVBoxLayout(details)
        text.setContentsMargins(0, 0, 0, 0)
        text.setSpacing(3)
        text.addWidget(label(title, "CardTitle"))
        note = label(description, "CardSummary")
        note.setWordWrap(True)
        text.addWidget(note)
        chevron = IconLabel("ToolChevron", "chevron", 15, "handle_hover")
        for child in (icon, details, chevron):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        row.addWidget(icon)
        row.addWidget(details, 1)
        row.addWidget(chevron)
        return use

    def toggle_theme(self, dark: bool) -> None:
        self.dark_mode = dark
        apply_theme(self.dark_mode)
        style_widget(self.rail, dark)
        style_widget(self.home, dark)
        self.refresh_theme_controls()
        self.preferences.set_dark_mode(self.dark_mode)

    def refresh_theme_controls(self) -> None:
        for link in self.findChildren(QPushButton, "Nav"):
            name = link.property("navGlyph")
            icon = line_icon(name, theme_color("nav_text"), 18)
            if link.isCheckable():
                selected = line_icon(name, theme_color("on_accent"), 18).pixmap(QSize(18, 18), 2.0)
                icon.addPixmap(selected, QIcon.Mode.Normal, QIcon.State.On)
            link.setIcon(icon)
        self.search_icon.setIcon(line_icon("search", theme_color("placeholder"), 18))

    def filter_tools(self, query: str) -> None:
        terms = query.casefold().split()
        found = dict.fromkeys(self.categories, 0)
        for info, card in self.cards.items():
            searchable = " ".join(
                (info.title, info.category, info.description, *info.formats, *info.aliases)
            ).casefold()
            visible = (self.category is None or info.category == self.category) and all(
                term in searchable for term in terms
            )
            card.setVisible(visible)
            if visible:
                found[info.category] += 1
        for category, group in self.groups.items():
            group.setVisible(bool(found[category]))
            heading, count = self.group_headers[category]
            heading.setVisible(self.category is None)
            count.setText(self.tr("%1 项").replace("%1", str(found[category])))
        for column, categories in self.catalog_columns:
            column.setVisible(any(found[category] for category in categories))
        has_results = any(found.values())
        self.catalog.setVisible(has_results)
        self.empty.setVisible(not has_results)

    def select_navigation(self, current: QPushButton) -> None:
        for link in (self.home_link, *self.category_links.values(), self.settings_link):
            link.setChecked(link is current)

    def show_home(self) -> None:
        self.show_category(None)

    def show_category(self, category: str | None) -> None:
        self.category = category
        self.catalog_title.setText(self.tr(category or "全部工具"))
        self.search.setPlaceholderText(
            self.tr("搜索此分类…") if category else self.tr("搜索全部工具…")
        )
        if self.search.text():
            self.search.clear()
        else:
            self.filter_tools("")
        self.show_page(self.home)
        self.select_navigation(self.category_links[category] if category else self.home_link)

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
        show_back = page is not self.home and page is not self.settings_page
        if show_back and style_widget(self.back_bar, self.dark_mode):
            self.back_button.setIcon(line_icon("back", theme_color("secondary"), 16))
        self.back_bar.setVisible(show_back)
        self.back_shortcut.setEnabled(show_back)
        # Hidden tools pick up the current theme on entry, outside the home switch.
        if style_widget(view, self.dark_mode):
            for tree in view.findChildren(QTreeWidget):
                refresh_status_colors(tree)
        self.stack.setCurrentWidget(view)
        view.horizontalScrollBar().setValue(0)
        view.verticalScrollBar().setValue(0)

    def show_settings(self) -> None:
        self.settings_page.refresh_controls()
        self.show_page(self.settings_page)
        self.select_navigation(self.settings_link)
        self.settings_page.choose_folder.setFocus()

    def open_tool(self, info: ToolInfo) -> None:
        if self.stack.currentWidget() is self.home:
            self.catalog_scroll = self.home.verticalScrollBar().value()
            self.catalog_focus = self.search if self.search.hasFocus() else self.cards[info]
        page = self.tools[info]
        if page.task is None:
            if isinstance(page, WordPage):
                page.engine = find_engine()
            page.refresh_controls()
        self.show_page(page)
        page.setFocus()
        self.select_navigation(self.category_links[info.category])

    def return_to_catalog(self) -> None:
        self.show_page(self.home)
        self.select_navigation(self.category_links.get(self.category, self.home_link))
        if self.catalog_focus is not None and self.catalog_focus.isVisible():
            self.catalog_focus.setFocus()
        self.home.verticalScrollBar().setValue(self.catalog_scroll)

    def show_about(self) -> None:
        dialog = QDialog(self)
        dialog.setObjectName("About")
        dialog.setWindowTitle(self.tr("关于 FreeBox"))
        style_widget(dialog, self.dark_mode)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(12)
        layout.addWidget(label("FreeBox", "HomeTitle"))
        layout.addWidget(label(self.tr("开发预览") + f"  {__version__}", "Muted"))
        layout.addWidget(label(self.tr("免费、开源的本地个人效率工具箱。"), "SectionTitle"))
        layout.addWidget(label(self.tr("项目代码采用 MIT 许可证。"), "Muted"))
        project = label("", "ProjectLink")
        project.setTextFormat(Qt.TextFormat.RichText)
        project.setText(f'<a href="{PROJECT_URL}">{PROJECT_URL}</a>')
        project.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        project.setOpenExternalLinks(True)
        project.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        layout.addWidget(project)
        layout.addSpacing(4)
        layout.addWidget(label(self.tr("更多工具（计划）"), "SectionTitle"))
        layout.addWidget(label(self.tr("音频转文字将在首发后安排。"), "Muted"))
        close = button(self.tr("关闭"))
        close.clicked.connect(dialog.accept)
        layout.addWidget(close, alignment=Qt.AlignmentFlag.AlignRight)
        dialog.exec()

    def closeEvent(self, event) -> None:
        running = [page for page in self.tools.values() if page.task is not None]
        if not running:
            super().closeEvent(event)
            return
        for page in running:
            page.closing = True
            page.cancel_conversion()
        event.ignore()
