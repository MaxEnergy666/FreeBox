import os
import shutil
from itertools import count
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Event

from freebox.core.errors import TaskCancelled


def publish_file(source: Path, destination: Path, name: str, cancellation: Event) -> Path:
    """Publish a complete file in the destination without replacing an existing entry."""
    staged = None
    expected = Path(name)
    try:
        with NamedTemporaryFile(
            dir=destination, prefix=".freebox-", suffix=".tmp", delete=False
        ) as stream:
            staged = Path(stream.name)
            with source.open("rb") as generated:
                shutil.copyfileobj(generated, stream)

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
