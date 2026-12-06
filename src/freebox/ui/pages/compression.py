from decimal import Decimal

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from freebox.tools.image.compression import (
    DEFAULT_COMPRESSION_QUALITY,
    CompressionMode,
    CompressionOptions,
)
from freebox.tools.image.processing import ImageFormat
from freebox.ui.widgets import label

KILOBYTE = 1024
MEGABYTE = KILOBYTE**2


class CompressionSettings(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        mode_row = QHBoxLayout()
        mode_label = label(self.tr("压缩模式"), "SectionTitle")
        self.mode = QComboBox()
        self.mode.setAccessibleName(self.tr("压缩模式"))
        self.mode.setMinimumHeight(34)
        self.mode.addItem(self.tr("质量模式"), CompressionMode.QUALITY)
        self.mode.addItem(self.tr("目标大小"), CompressionMode.TARGET)
        mode_label.setBuddy(self.mode)
        mode_row.addWidget(mode_label)
        mode_row.addWidget(self.mode)
        mode_row.addSpacing(6)

        format_label = label(self.tr("输出格式"), "SectionTitle")
        self.format = QComboBox()
        self.format.setAccessibleName(self.tr("输出格式"))
        self.format.setMinimumHeight(34)
        self.format.addItem("WebP", ImageFormat.WEBP)
        self.format.addItem("JPG / JPEG", ImageFormat.JPEG)
        format_label.setBuddy(self.format)
        mode_row.addWidget(format_label)
        mode_row.addWidget(self.format)
        self.format_hint = label("", "Muted")
        self.format_hint.setWordWrap(True)
        mode_row.addWidget(self.format_hint, 1)
        layout.addLayout(mode_row)

        self.quality_settings = QWidget()
        quality_row = QHBoxLayout(self.quality_settings)
        quality_row.setContentsMargins(0, 0, 0, 0)
        quality_label = label(self.tr("输出质量"), "SectionTitle")
        self.quality = QSlider(Qt.Orientation.Horizontal)
        self.quality.setAccessibleName(self.tr("输出质量"))
        self.quality.setRange(1, 100)
        self.quality.setValue(DEFAULT_COMPRESSION_QUALITY)
        self.quality.setPageStep(10)
        self.quality.setFixedHeight(32)
        quality_label.setBuddy(self.quality)
        self.quality_value = label("", "Muted")
        self.quality_value.setMinimumWidth(42)
        self.quality_value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        quality_row.addWidget(quality_label)
        quality_row.addWidget(self.quality, 1)
        quality_row.addWidget(self.quality_value)
        layout.addWidget(self.quality_settings)
        self.quality.valueChanged.connect(self.show_quality)
        self.show_quality(self.quality.value())

        self.target_settings = QWidget()
        target_row = QHBoxLayout(self.target_settings)
        target_row.setContentsMargins(0, 0, 0, 0)
        target_row.setSpacing(8)
        target_label = label(self.tr("目标大小"), "SectionTitle")
        self.target = QComboBox()
        self.target.setAccessibleName(self.tr("目标大小预设"))
        self.target.setMinimumHeight(32)
        for size in (100, 200, 500):
            self.target.addItem(f"{size} KB", size * KILOBYTE)
        for size in (1, 2):
            self.target.addItem(f"{size} MB", size * MEGABYTE)
        self.target.addItem(self.tr("自定义"))
        target_label.setBuddy(self.target)
        target_row.addWidget(target_label)
        target_row.addWidget(self.target)

        self.target_amount = QDoubleSpinBox()
        self.target_amount.setAccessibleName(self.tr("自定义目标大小"))
        self.target_amount.setDecimals(2)
        self.target_amount.setRange(0.01, 999_999.99)
        self.target_amount.setValue(100)
        self.target_amount.setMinimumHeight(32)
        self.target_amount.setMinimumWidth(96)
        self.target_unit = QComboBox()
        self.target_unit.setAccessibleName(self.tr("目标大小单位"))
        self.target_unit.setMinimumHeight(32)
        self.target_unit.addItem("KB", KILOBYTE)
        self.target_unit.addItem("MB", MEGABYTE)
        target_row.addWidget(self.target_amount)
        target_row.addWidget(self.target_unit)
        self.allow_resize = QCheckBox(self.tr("允许缩小分辨率"))
        self.allow_resize.setToolTip(
            self.tr("优先保留原尺寸。勾选后，可以按比例缩小图片以达到目标大小。")
        )
        target_row.addWidget(self.allow_resize)
        target_row.addStretch(1)
        layout.addWidget(self.target_settings)

        self.mode.currentIndexChanged.connect(self.refresh)
        self.format.currentIndexChanged.connect(self.refresh)
        self.target.currentIndexChanged.connect(self.refresh)
        self.refresh()

    def show_quality(self, quality: int) -> None:
        self.quality_value.setText(f"{quality}%")

    def refresh(self) -> None:
        use_target = self.mode.currentData() == CompressionMode.TARGET
        self.quality_settings.setVisible(not use_target)
        self.target_settings.setVisible(use_target)
        custom = self.target.currentData() is None
        self.target_amount.setVisible(custom)
        self.target_unit.setVisible(custom)
        self.format_hint.setText(
            self.tr("保留透明区域。")
            if self.format.currentData() == ImageFormat.WEBP
            else self.tr("适用于不透明图片。")
        )

    def options(self) -> CompressionOptions:
        target = self.target.currentData()
        if target is None:
            amount = Decimal(str(self.target_amount.value()))
            target = int(amount * self.target_unit.currentData())
        mode = self.mode.currentData()
        return CompressionOptions(
            mode,
            quality=self.quality.value(),
            target_bytes=target,
            allow_resize=mode == CompressionMode.TARGET and self.allow_resize.isChecked(),
            format=self.format.currentData(),
        )
