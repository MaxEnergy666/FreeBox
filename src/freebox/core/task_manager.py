import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from threading import Event

from PySide6.QtCore import QThread, Signal

from freebox.core.errors import TaskCancelled, TaskError

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class FileResult:
    output: Path | None = None
    error: str | None = None
    cancelled: bool = False


class BatchTask(QThread):
    file_started = Signal(object)
    file_finished = Signal(object, object)

    def __init__(
        self, files: tuple[Path, ...], process_file: Callable[[Path, Event], Path], parent=None
    ) -> None:
        super().__init__(parent)
        self.files = files
        self.process_file = process_file
        self.cancellation = Event()

    def cancel(self) -> None:
        self.cancellation.set()

    def run(self) -> None:
        for path in self.files:
            if self.cancellation.is_set():
                self.file_finished.emit(path, FileResult(cancelled=True))
                continue
            self.file_started.emit(path)
            try:
                result = FileResult(output=self.process_file(path, self.cancellation))
            except TaskCancelled:
                result = FileResult(cancelled=True)
            except TaskError as error:
                result = FileResult(error=str(error))
            except Exception as error:
                LOGGER.error("Unexpected task error: %s", type(error).__name__)
                result = FileResult(error="处理文件时遇到意外问题，请重新选择文件后重试。")
            self.file_finished.emit(path, result)
