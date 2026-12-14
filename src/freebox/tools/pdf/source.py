import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from threading import Event
from typing import BinaryIO

from pypdf import PdfReader, PdfWriter
from pypdf.errors import PdfReadError

from freebox.core.errors import TaskCancelled, TaskError


@dataclass(frozen=True)
class PdfInfo:
    size: int
    pages: int


class _PdfStream:
    """Interrupt pypdf while it reads the page tree or writes a large result."""

    def __init__(self, stream: BinaryIO, cancellation: Event):
        self.stream = stream
        self.cancellation = cancellation

    def __getattr__(self, name):
        return getattr(self.stream, name)

    def read(self, size=-1):
        if self.cancellation.is_set():
            raise TaskCancelled
        return self.stream.read(size)

    def write(self, data):
        if self.cancellation.is_set():
            raise TaskCancelled
        return self.stream.write(data)


class PageWriter(PdfWriter):
    def __init__(self, cancellation: Event):
        self.cancellation = cancellation
        super().__init__()

    def add_page(self, page, excluded_keys=()):
        # append() also copies cached pages without reading the stream again.
        if self.cancellation.is_set():
            raise TaskCancelled
        return super().add_page(page, excluded_keys)

    def write_result(self, stream: BinaryIO) -> None:
        self.write(_PdfStream(stream, self.cancellation))


@contextmanager
def read_pdf(path: Path, cancellation: Event) -> Iterator[tuple[PdfReader, PdfInfo]]:
    if path.suffix.lower() != ".pdf":
        raise TaskError("请选择 PDF 文件。")
    try:
        with path.open("rb") as stream:
            if b"%PDF-" not in stream.read(1024):
                raise PdfReadError("Missing PDF header")
            stream.seek(0)
            reader = PdfReader(_PdfStream(stream, cancellation))
            if reader.is_encrypted:
                raise TaskError(f"「{path.name}」有密码保护。请先另存为无密码的 PDF。")
            pages = len(reader.pages)
            if pages == 0:
                raise TaskError(f"「{path.name}」没有可处理的页面。")
            yield reader, PdfInfo(size=os.fstat(stream.fileno()).st_size, pages=pages)
    except FileNotFoundError as error:
        raise TaskError(f"找不到「{path.name}」，请重新选择。") from error
    except (PdfReadError, ValueError, RecursionError, KeyError) as error:
        if cancellation.is_set():
            raise TaskCancelled from error
        raise TaskError(f"「{path.name}」无法读取，文件可能已损坏。") from error
    except OSError as error:
        raise TaskError(
            f"无法读取「{path.name}」。请检查文件权限，或关闭正在使用它的程序。"
        ) from error


def inspect_pdf(path: Path, cancellation: Event) -> PdfInfo:
    if cancellation.is_set():
        raise TaskCancelled
    with read_pdf(path, cancellation) as (_, info):
        return info
