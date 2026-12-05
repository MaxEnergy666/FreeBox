"""Prepare the pinned Inno Setup compiler in the workspace."""

import os
import subprocess

from prepare_libreoffice import WORK, verified_download

COMPILER = WORK / "innosetup" / "ISCC.exe"
VERSION = "7.1.1"
DOWNLOAD = "https://github.com/jrsoftware/issrc/releases/download/is-7_1_1/innosetup-7.1.1-x64.exe"
SHA256 = "8a5a6711c3766a6e5fb74f280ba0e3551e719ce94538d901fdbd1f8f9920b3f0"


def main() -> None:
    if os.name != "nt":
        raise SystemExit("Prepare the compiler on Windows x64.")
    if not COMPILER.is_file():
        installer = verified_download(DOWNLOAD, SHA256)
        subprocess.run(
            [
                str(installer),
                "/PORTABLE=1",
                "/CURRENTUSER",
                "/VERYSILENT",
                "/SUPPRESSMSGBOXES",
                "/NORESTART",
                f"/DIR={COMPILER.parent}",
            ],
            check=True,
            timeout=120,
        )
    if not COMPILER.is_file():
        raise SystemExit("Inno Setup did not create its compiler.")
    print(f"Inno Setup {VERSION}: {COMPILER}")


if __name__ == "__main__":
    main()
