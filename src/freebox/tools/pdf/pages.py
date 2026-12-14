import errno
import re
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import Enum, auto
from functools import partial
from itertools import chain
from pathlib import Path
from threading import Event
from typing import BinaryIO

from freebox.core.errors import TaskCancelled, TaskError
from freebox.core.output import write_directory, write_output
from freebox.core.tool_registry import ToolInfo
from freebox.tools.pdf.source import PageWriter, read_pdf

PAGES_TOOL = ToolInfo(
    id="pdf-pages",
    title="PDF 拆分与提取",
    category="PDF 与文档",
    description="将 PDF 拆成多份，或选出指定页面。",
    formats=(".pdf",),
    icon="document",
)

PAGE_RANGE = re.compile(r"([0-9]+)(?:\s*-\s*([0-9]+))?")


class PageMode(Enum):
    INDIVIDUAL = auto()
    FIXED = auto()
    RANGES = auto()
    EXTRACT = auto()


@dataclass(frozen=True)
class PageSelection:
    mode: PageMode
    group_size: int = 1
    ranges: str = ""

    def groups(self, page_count: int) -> tuple[Sequence[int], ...]:
        if self.mode in (PageMode.INDIVIDUAL, PageMode.FIXED):
            size = 1 if self.mode == PageMode.INDIVIDUAL else self.group_size
            if not 1 <= size <= page_count:
                raise TaskError(f"每份页数须为 1 至 {page_count}。")
            return tuple(range(i, min(i + size, page_count)) for i in range(0, page_count, size))

        ranges = _parse_ranges(self.ranges, page_count)
        if self.mode == PageMode.EXTRACT:
            return (tuple(chain.from_iterable(ranges)),)
        return ranges


@dataclass(frozen=True)
class PageResult:
    paths: tuple[Path, ...]
    pages: int


def _parse_ranges(text: str, page_count: int) -> tuple[range, ...]:
    text = (
        unicodedata.normalize("NFKC", text).replace("、", ",").replace("–", "-").replace("—", "-")
    )
    if not text.strip():
        raise TaskError("请输入要处理的页码，例如 1-3,5。")

    ranges = []
    for token in text.split(","):
        match = PAGE_RANGE.fullmatch(token.strip())
        if not match:
            raise TaskError("页码格式有误，请用逗号分隔单页或范围，例如 1-3,5。")
        try:
            first = int(match[1])
            last = int(match[2] or match[1])
        except ValueError as error:
            raise TaskError(f"页码须为 1 至 {page_count}。") from error
        if not 1 <= first <= page_count or not 1 <= last <= page_count:
            raise TaskError(f"页码须为 1 至 {page_count}。")
        if first > last:
            raise TaskError("范围的起始页须小于或等于结束页。")
        ranges.append(range(first - 1, last))
    return tuple(ranges)


def process_pdf_pages(
    source: Path,
    destination: Path,
    selection: PageSelection,
    cancellation: Event,
    report_progress: Callable[[Path, int, int], None] | None = None,
) -> PageResult:
    if cancellation.is_set():
        raise TaskCancelled
    if not destination.is_dir():
        raise TaskError("找不到保存文件夹，请重新选择。")

    with read_pdf(source, cancellation) as (reader, info):
        groups = selection.groups(info.pages)
        total_files = len(groups)
        if report_progress is not None:
            report_progress(source, 0, total_files)

        def write_pages(pages: Sequence[int], stream: BinaryIO) -> None:
            if cancellation.is_set():
                raise TaskCancelled
            writer = PageWriter(cancellation)
            writer.append(reader, pages=list(pages))
            if len(writer.pages) != len(pages):
                raise TaskError("生成的 PDF 页数有误，请检查所选文件后重试。")
            if cancellation.is_set():
                raise TaskCancelled
            writer.write_result(stream)

        names: list[str] = []

        def write_parts(directory: Path) -> None:
            digits = max(2, len(str(total_files)))
            for number, pages in enumerate(groups, 1):
                first, last = pages[0] + 1, pages[-1] + 1
                span = str(first) if first == last else f"{first}-{last}"
                name = f"{number:0{digits}d} 第 {span} 页.pdf"
                with (directory / name).open("wb") as stream:
                    write_pages(pages, stream)
                names.append(name)
                if report_progress is not None:
                    report_progress(source, number, total_files)

        try:
            if selection.mode == PageMode.EXTRACT:
                path = write_output(
                    destination,
                    f"{source.stem} - 提取.pdf",
                    cancellation,
                    partial(write_pages, groups[0]),
                )
                paths = (path,)
                if report_progress is not None:
                    report_progress(source, 1, 1)
            else:
                folder = write_directory(
                    destination, f"{source.stem} - 拆分", cancellation, write_parts
                )
                paths = tuple(folder / name for name in names)
        except OSError as error:
            if error.errno == errno.ENOSPC:
                raise TaskError("磁盘空间不足，请释放空间后重试。") from error
            raise TaskError("无法保存 PDF，请换一个保存文件夹。") from error
        return PageResult(paths=paths, pages=sum(len(group) for group in groups))
