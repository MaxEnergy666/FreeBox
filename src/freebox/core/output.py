import os
import shutil
from collections.abc import Callable
from itertools import count
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Event
from typing import BinaryIO

from freebox.core.errors import TaskCancelled


def publish_file(source: Path, destination: Path, name: str, cancellation: Event) -> Path:
    """Copy a generated file into the destination without replacing an existing entry."""
    with source.open("rb") as generated:
        return write_output(
            destination, name, cancellation, lambda stream: shutil.copyfileobj(generated, stream)
        )


def write_output(
    destination: Path, name: str, cancellation: Event, write: Callable[[BinaryIO], object]
) -> Path:
    """Write to a temporary file before publishing under an unused name."""
    if cancellation.is_set():
        raise TaskCancelled
    staged = None
    expected = Path(name)
    try:
        with NamedTemporaryFile(
            dir=destination, prefix=".freebox-", suffix=".tmp", delete=False
        ) as stream:
            staged = Path(stream.name)
            write(stream)

        for number in count(1):
            if cancellation.is_set():
                raise TaskCancelled
            candidate = destination / (
                expected.name if number == 1 else f"{expected.stem} ({number}){expected.suffix}"
            )
            try:
                if os.name == "nt":
                    # Windows rename fails when the destination already exists.
                    staged.rename(candidate)
                else:
                    # A POSIX rename can replace a file. A hard link reserves the name atomically.
                    candidate.hardlink_to(staged)
            except FileExistsError:
                continue
            return candidate
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)
