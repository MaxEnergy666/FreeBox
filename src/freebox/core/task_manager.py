import logging
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from threading import Event

from PySide6.QtCore import QThread, Signal

from freebox.core.errors import TaskCancelled, TaskError

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class TaskResult[T]:
    output: T | None = None
    error: str | None = None
    cancelled: bool = False


def _result_of[T](operation: Callable[[], T]) -> TaskResult[T]:
    try:
        return TaskResult(output=operation())
    except TaskCancelled:
        return TaskResult(cancelled=True)
    except TaskError as error:
        return TaskResult(error=str(error))
    except Exception as error:
        LOGGER.error("Unexpected task error: %s", type(error).__name__)
        return TaskResult(error="处理文件时遇到意外问题，请重新选择文件后重试。")


class CancellableTask(QThread):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.cancellation = Event()

    def cancel(self) -> None:
        self.cancellation.set()


class BatchTask[T](CancellableTask):
    file_started = Signal(object)
    file_finished = Signal(object, object)

    def __init__(
        self, files: tuple[Path, ...], process_file: Callable[[Path, Event], T], parent=None
    ) -> None:
        super().__init__(parent)
        self.files = files
        self.process_file = process_file

    def run(self) -> None:
        for path in self.files:
            if self.cancellation.is_set():
                self.file_finished.emit(path, TaskResult(cancelled=True))
                continue
            self.file_started.emit(path)
            self.file_finished.emit(
                path, _result_of(partial(self.process_file, path, self.cancellation))
            )


type ProgressCallback = Callable[[Path, int, int], None]


class OperationTask[T](CancellableTask):
    progress = Signal(object, int, int)
    result_ready = Signal(object)

    def __init__(self, operation: Callable[[Event, ProgressCallback], T], parent=None) -> None:
        super().__init__(parent)
        self.operation = operation

    def run(self) -> None:
        self.result_ready.emit(
            _result_of(partial(self.operation, self.cancellation, self.progress.emit))
        )
