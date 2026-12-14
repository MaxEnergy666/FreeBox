"""Build a Windows x64 portable ZIP and optionally a per-user installer."""

import argparse
import os
import platform
import shutil
import subprocess
import sys
import time
from importlib.metadata import distribution, version
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from prepare_background_model import RUNTIME as BACKGROUND_MODEL
from prepare_background_model import verify_background_model
from prepare_inno_setup import COMPILER
from prepare_libreoffice import ROOT, RUNTIME, sha256, verify_runtime
from prepare_tesseract import RUNTIME as OCR_RUNTIME
from prepare_tesseract import verify_ocr_runtime
from windows_runtime import prepare_windows_runtime


def copy_package_notices(package: str, folder: Path) -> None:
    info = distribution(package)
    declared = set(info.metadata.get_all("License-File") or ())
    copied = set()
    for entry in info.files or ():
        if len(entry.parts) < 2 or not entry.parts[0].endswith(".dist-info"):
            continue
        if ".." in entry.parts:
            raise ValueError(f"Invalid metadata path for {package}: {entry}")
        # Older wheels put LICENCE.rst and authors directly under dist-info.
        relative = Path(*entry.parts[1:])
        if relative.parts[0] == "licenses":
            relative = relative.relative_to("licenses")
        elif relative.as_posix() not in declared and not entry.name.lower().startswith(
            ("license", "licence")
        ):
            continue
        target = folder / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(info.locate_file(entry), target)
        copied.add(relative.as_posix())
    if not copied or declared - copied:
        raise RuntimeError(f"Incomplete license files for {package}: {sorted(declared - copied)}")


def copy_notices(bundle: Path) -> None:
    for name in ("LICENSE", "THIRD_PARTY_NOTICES.md", "MICROSOFT-RUNTIME.txt"):
        shutil.copy2(ROOT / name, bundle / name)
    license_sources = ROOT / "packaging" / "licenses"
    notices = bundle / "licenses"
    shutil.copytree(license_sources, notices / "Qt", ignore=shutil.ignore_patterns("Python"))
    shutil.copytree(license_sources / "Python", notices / "Python")
    shutil.copy2(Path(sys.base_prefix) / "LICENSE.txt", notices / "Python-LICENSE.txt")
    for package in (
        "PySide6-Essentials",
        "shiboken6",
        "pypdf",
        "olefile",
        "Pillow",
        "qrcode",
        "colorama",
        "openpyxl",
        "et-xmlfile",
        "numpy",
    ):
        copy_package_notices(package, notices / package)
    runtime = distribution("onnxruntime")
    (notices / "onnxruntime").mkdir()
    for name in ("LICENSE", "ThirdPartyNotices.txt", "Privacy.md"):
        shutil.copy2(runtime.locate_file(f"onnxruntime/{name}"), notices / "onnxruntime" / name)


def move_artifact(source: Path, target: Path) -> None:
    # A scanner can still have the completed file open after the compiler exits.
    deadline = time.monotonic() + 15
    while True:
        try:
            source.replace(target)
            return
        except PermissionError as exc:
            if getattr(exc, "winerror", None) != 32 or time.monotonic() >= deadline:
                raise
            time.sleep(0.5)


def prepare_bundle_files(bundle: Path) -> None:
    # PyInstaller copies editable install origins, including local directory names.
    for origin in (bundle / "_internal").glob("*.dist-info/direct_url.json"):
        origin.unlink()
    # LibreOffice may have cached modules during an earlier conversion on this PC.
    shutil.copytree(RUNTIME, bundle / "LibreOffice", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(OCR_RUNTIME, bundle / "Tesseract")
    shutil.copytree(BACKGROUND_MODEL, bundle / "BackgroundModel")
    copy_notices(bundle)


def build_installer(dist: Path, build: Path) -> Path:
    staging = build / "setup"
    staging.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            str(COMPILER),
            "/Q",
            f"/O{staging}",
            f"/DFreeBoxVersion={version('freebox')}",
            str(ROOT / "packaging" / "freebox.iss"),
        ],
        cwd=ROOT,
        check=True,
    )
    target = dist / "FreeBox-Setup-x64.exe"
    move_artifact(staging / target.name, target)
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--installer", action="store_true", help="also build a per-user installer")
    options = parser.parse_args()
    if os.name != "nt" or platform.machine().lower() not in ("amd64", "x86_64"):
        raise SystemExit("Build FreeBox on Windows x64 with 64-bit Python.")
    if options.installer and not COMPILER.is_file():
        raise SystemExit("Run scripts/prepare_inno_setup.py to prepare the installer compiler.")
    verify_runtime(RUNTIME)
    verify_ocr_runtime(OCR_RUNTIME)
    verify_background_model(BACKGROUND_MODEL)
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
            "--exclude-module=cryptography",
            "--exclude-module=cv2",
            "src/freebox/__main__.py",
        ],
        cwd=ROOT,
        env={**os.environ, "PYINSTALLER_CONFIG_DIR": str(ROOT / ".work" / "pyinstaller")},
        check=True,
    )
    prepare_bundle_files(bundle)
    prepare_windows_runtime(bundle)
    portable = dist / "FreeBox-Portable-x64.zip"
    staging = portable.with_suffix(".partial")
    print(f"Creating {portable.name}", flush=True)
    try:
        with ZipFile(staging, "w", compression=ZIP_DEFLATED, compresslevel=3) as archive:
            for path in sorted(bundle.rglob("*")):
                if path.is_file():
                    archive.write(path, path.relative_to(dist))
        move_artifact(staging, portable)
    finally:
        staging.unlink(missing_ok=True)
    artifacts = [portable]
    if options.installer:
        print("Building the FreeBox installer", flush=True)
        artifacts.append(build_installer(dist, build))
    (dist / "SHA256SUMS.txt").write_text(
        "".join(f"{sha256(path)}  {path.name}\n" for path in artifacts), encoding="ascii"
    )
    for path in artifacts:
        print(f"Ready {path} ({path.stat().st_size / 2**20:.1f} MiB)")


if __name__ == "__main__":
    main()
