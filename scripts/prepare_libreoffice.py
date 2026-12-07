"""Prepare the pinned LibreOffice runtime without installing it into Windows."""

import hashlib
import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work"
RUNTIME = WORK / "LibreOffice"
VERSION = "26.8.3.1"
MSI = "LibreOffice_26.8.3_Win_x86-64.msi"
MSI_URL = f"https://download.documentfoundation.org/libreoffice/stable/26.8.3/win/x86_64/{MSI}"
MSI_SHA256 = "0e6918c273eabbdbbd800ee0dacbbf130a14c13c2e4cec861b06dd59e015bf94"
LESSMSI_URL = "https://github.com/activescott/lessmsi/releases/download/v2.12.9/lessmsi-v2.12.9.zip"
LESSMSI_SHA256 = "5b4e187e74b184ad3a63ccf06c3d17dae2b8c4b6c298a996dbd51a9f6db29d21"


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verified_download(url: str, expected: str, *, filename: str | None = None) -> Path:
    cache = WORK / "downloads"
    cache.mkdir(parents=True, exist_ok=True)
    target = cache / (filename or url.rsplit("/", 1)[-1])
    if target.is_file() and sha256(target) == expected:
        return target

    pending = target.with_suffix(".partial")
    try:
        print(f"Downloading {target.name}", flush=True)
        with urlopen(url, timeout=60) as response, pending.open("wb") as stream:
            shutil.copyfileobj(response, stream)
        if sha256(pending) != expected:
            raise SystemExit(f"SHA-256 mismatch for {target.name}.")
        pending.replace(target)
    finally:
        pending.unlink(missing_ok=True)
    return target


def verify_runtime(directory: Path) -> None:
    program = directory / "program" / "soffice.com"
    if not program.is_file() or not (directory / "license.txt").is_file():
        raise SystemExit("LibreOffice runtime is incomplete. Run scripts/prepare_libreoffice.py.")
    version = subprocess.check_output(
        [str(program), "--version"], cwd=program.parent, timeout=30, text=True
    ).strip()
    if not version.startswith(f"LibreOffice {VERSION} "):
        raise SystemExit(f"Expected LibreOffice {VERSION}, but got {version}.")
    print(version, flush=True)


def main() -> None:
    if os.name != "nt":
        raise SystemExit("This script prepares the Windows x64 runtime.")
    if RUNTIME.exists():
        verify_runtime(RUNTIME)
        return

    msi = verified_download(MSI_URL, MSI_SHA256)
    lessmsi = verified_download(LESSMSI_URL, LESSMSI_SHA256)
    with TemporaryDirectory(prefix="lo-extract-", dir=WORK) as temporary:
        staging = Path(temporary).resolve()
        if staging.parent != WORK.resolve() or RUNTIME.resolve().parent != WORK.resolve():
            raise SystemExit("The runtime and staging directory must be inside .work.")
        with ZipFile(lessmsi) as extractor:
            extractor.extractall(staging / "lessmsi")
        program = next((staging / "lessmsi").rglob("lessmsi.exe"))
        extracted = staging / "files"
        extracted.mkdir()
        with (WORK / "libreoffice-extract.log").open("wb") as log:
            subprocess.run(
                [str(program), "x", str(msi), str(extracted) + os.sep],
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
                timeout=300,
            )
        source = extracted / "SourceDir" / "LibreOffice"
        if not source.resolve().is_relative_to(staging):
            raise SystemExit("Unexpected LibreOffice files outside the staging directory.")
        # Preserve the x64 runtime shipped in the same MSI for app-local testing.
        for library in (source.parent / "System64").glob("*.dll"):
            shutil.copy2(library, source / "program" / library.name)
        verify_runtime(source)
        source.rename(RUNTIME)
    print(f"Prepared {RUNTIME}", flush=True)


if __name__ == "__main__":
    main()
