import errno
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from threading import Event

from freebox.core.errors import TaskCancelled, TaskError
from freebox.core.output import write_output
from freebox.core.tool_registry import ToolInfo
from freebox.tools.pdf.source import PageWriter, read_pdf

MERGE_TOOL = ToolInfo(
    id="pdf-merge",
    title="PDF 合并",
    category="PDF 与文档",
    description="将多个 PDF 按列表顺序合成一个文件。",
    formats=(".pdf",),
    icon="merge",
)


@dataclass(frozen=True)
class MergeResult:
    path: Path
    pages: int


def merge_pdfs(
    sources: tuple[Path, ...],
    destination: Path,
    filename: str,
    cancellation: Event,
    report_progress: Callable[[Path, int, int], None] | None = None,
) -> MergeResult:
    if len(sources) < 2:
        raise TaskError("请至少添加两个 PDF 文件。")
    if Path(filename).name != filename or Path(filename).suffix.lower() != ".pdf":
        raise TaskError("请填写有效的 PDF 文件名。")
    if not destination.is_dir():
        raise TaskError("找不到保存文件夹，请重新选择。")

    writer = PageWriter(cancellation)
    expected_pages = 0
    for completed, path in enumerate(sources):
        if cancellation.is_set():
            raise TaskCancelled
        if report_progress is not None:
            report_progress(path, completed, len(sources))
        with read_pdf(path, cancellation) as (reader, info):
            writer.append(reader)
            expected_pages += info.pages
    if len(writer.pages) != expected_pages:
        raise TaskError("合并后的页数有误，请检查所选文件后重试。")

    try:
        output = write_output(destination, filename, cancellation, writer.write_result)
    except OSError as error:
        if error.errno == errno.ENOSPC:
            raise TaskError("磁盘空间不足，请释放空间后重试。") from error
        raise TaskError("无法保存 PDF。请检查文件名，或换一个保存文件夹。") from error
    return MergeResult(path=output, pages=expected_pages)
