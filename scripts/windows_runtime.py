"""Use only the desktop x64 CRT from the VS 2022 redistributable list."""

import re
from pathlib import Path
from zipfile import ZipFile

from prepare_libreoffice import verified_download

SHA256 = "4aaf54db0bfc9435f7c3660e1a00237a4b556042bfeea64bde44c2e0194e6ee5"
URL = (
    "https://download.visualstudio.microsoft.com/download/pr/45d3b8dd-bced-4b37-9974-142f748d710c/"
    f"{SHA256}/Microsoft.VC.14.44.17.14.CRT.Redist.X64.base.vsix"
)
DIRECTORY = "Contents/VC/Redist/MSVC/14.44.35112/x64/Microsoft.VC143.CRT/"
FILES = (
    "concrt140.dll",
    "msvcp140.dll",
    "msvcp140_1.dll",
    "msvcp140_2.dll",
    "msvcp140_atomic_wait.dll",
    "msvcp140_codecvt_ids.dll",
    "vccorlib140.dll",
    "vcruntime140.dll",
    "vcruntime140_1.dll",
    "vcruntime140_threads.dll",
)


def prepare_windows_runtime(bundle: Path) -> None:
    with ZipFile(verified_download(URL, SHA256)) as archive:
        binaries = {name: archive.read(DIRECTORY + name) for name in FILES}

    internal = bundle / "_internal"
    # Windows 10 and 11 supply the UCRT and API sets. Never ship host system copies.
    for path in (internal / "ucrtbase.dll", *internal.glob("api-ms-win-*.dll")):
        path.unlink(missing_ok=True)

    for folder in (
        internal,
        internal / "PySide6",
        internal / "shiboken6",
        internal / "numpy.libs",
        bundle / "LibreOffice" / "program",
    ):
        for path in folder.glob("*.dll"):
            name = path.name.lower()
            if not name.startswith(("msvcp", "vcruntime", "vccorlib", "concrt")):
                continue
            # NumPy's wheel imports this exact module name. Preserve the import.
            if folder.name == "numpy.libs" and re.fullmatch(r"msvcp140-[a-f0-9]{32}\.dll", name):
                name = "msvcp140.dll"
            if name not in binaries:
                raise RuntimeError(f"Unexpected Microsoft runtime: {path.name}")
            path.write_bytes(binaries[name])
            print(f"VS 2022 desktop CRT: {path.relative_to(bundle)}", flush=True)
