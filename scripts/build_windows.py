"""Build a local Windows x64 preview folder, portable ZIP and checksum."""

import os
import platform
import shutil
import subprocess
import sys
from importlib.metadata import distribution
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from prepare_libreoffice import ROOT, RUNTIME, sha256, verify_runtime


def copy_notices(bundle: Path) -> None:
    for name in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
        shutil.copy2(ROOT / name, bundle / name)
    notices = bundle / "licenses"
    shutil.copytree(ROOT / "packaging" / "licenses", notices / "Qt")
    shutil.copy2(Path(sys.base_prefix) / "LICENSE.txt", notices / "Python-LICENSE.txt")
    for package in ("PySide6-Essentials", "shiboken6", "pypdf", "olefile"):
        info = distribution(package)
        folder = notices / package
        folder.mkdir()
        for entry in info.files or ():
            if ".dist-info" in str(entry) and (
                "licenses" in entry.parts or entry.name.lower().startswith("license")
            ):
                shutil.copy2(info.locate_file(entry), folder / entry.name)


def main() -> None:
    if os.name != "nt" or platform.machine().lower() not in ("amd64", "x86_64"):
        raise SystemExit("Build this preview on Windows x64 with 64-bit Python.")
    verify_runtime(RUNTIME)
    dist = ROOT / "dist"
    bundle = dist / "FreeBox"
    build = ROOT / "build"
    if (dist.resolve(), bundle.resolve(), build.resolve()) != (dist, bundle, build):
        raise SystemExit("Use regular build and dist directories under the project.")
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--onedir",
            "--windowed",
            "--noupx",
            "--name=FreeBox",
            f"--icon={ROOT / 'packaging/freebox.ico'}",
            "--distpath=dist",
            "--workpath=build/pyinstaller",
            "--specpath=build",
            "--copy-metadata=freebox",
            f"--add-data={ROOT / 'src/freebox/ui/assets'}:freebox/ui/assets",
            f"--add-data={ROOT / 'src/freebox/ui/styles'}:freebox/ui/styles",
            "--exclude-module=PIL",
            "--exclude-module=cryptography",
            "src/freebox/__main__.py",
        ],
        cwd=ROOT,
        env={**os.environ, "PYINSTALLER_CONFIG_DIR": str(ROOT / ".work" / "pyinstaller")},
        check=True,
    )
    shutil.copytree(RUNTIME, bundle / "LibreOffice")
    copy_notices(bundle)
    portable = dist / "FreeBox-Portable-x64.zip"
    staging = portable.with_suffix(".partial")
    print(f"Creating {portable.name}", flush=True)
    try:
        with ZipFile(staging, "w", compression=ZIP_DEFLATED, compresslevel=3) as archive:
            for path in sorted(bundle.rglob("*")):
                if path.is_file():
                    archive.write(path, path.relative_to(dist))
        staging.replace(portable)
    finally:
        staging.unlink(missing_ok=True)
    (dist / "SHA256SUMS.txt").write_text(f"{sha256(portable)}  {portable.name}\n", encoding="ascii")
    print(f"Ready {portable} ({portable.stat().st_size / 2**20:.1f} MiB)")


if __name__ == "__main__":
    main()
