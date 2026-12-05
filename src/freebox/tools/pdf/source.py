import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from threading import Event

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from freebox.core.errors import TaskCancelled, TaskError


@dataclass(frozen=True)
class PdfInfo:
    size: int
    pages: int


@contextmanager
def read_pdf(path: Path) -> Iterator[tuple[PdfReader, PdfInfo]]:
    if path.suffix.lower() != ".pdf":
        raise TaskError("请选择 PDF 文件。")
    try:
        with path.open("rb") as stream:
            if b"%PDF-" not in stream.read(1024):
                raise PdfReadError("Missing PDF header")
            stream.seek(0)
            reader = PdfReader(stream)
            if reader.is_encrypted:
                raise TaskError(f"「{path.name}」有密码保护。请先另存为无密码的 PDF。")
            pages = len(reader.pages)
            if pages == 0:
                raise TaskError(f"「{path.name}」没有可处理的页面。")
            yield reader, PdfInfo(size=os.fstat(stream.fileno()).st_size, pages=pages)
    except FileNotFoundError as error:
        raise TaskError(f"找不到「{path.name}」，请重新选择。") from error
    except (PdfReadError, ValueError, RecursionError, KeyError) as error:
        raise TaskError(f"「{path.name}」无法读取，文件可能已损坏。") from error
    except OSError as error:
        raise TaskError(
            f"无法读取「{path.name}」。请检查文件权限，或关闭正在使用它的程序。"
        ) from error


def inspect_pdf(path: Path, cancellation: Event) -> PdfInfo:
    if cancellation.is_set():
        raise TaskCancelled
    with read_pdf(path) as (_, info):
        return info
