"""Build and prepare a small, self-contained Windows x64 text recognition runtime."""

import os
import shutil
import subprocess
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

from prepare_libreoffice import WORK, sha256, verified_download

RUNTIME = WORK / "Tesseract"
TESSERACT = "5.5.5"
LEPTONICA = "1.87.0"
MODELS_URL = "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/87416418657359cb625c412a48b6e1d6d41c29bd"
MODELS = {
    "chi_sim.traineddata": "a5fcb6f0db1e1d6d8522f39db4e848f05984669172e584e8d76b6b3141e1f730",
    "eng.traineddata": "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2",
}
MODEL_LICENSE_SHA256 = "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"


def verify_ocr_runtime(directory: Path) -> None:
    program = directory / "tesseract.exe"
    licenses = (
        "Tesseract-LICENSE.txt",
        "Tesseract-AUTHORS.txt",
        "Leptonica-LICENSE.txt",
        "models-LICENSE.txt",
    )
    if not program.is_file() or any(not (directory / name).is_file() for name in licenses):
        raise SystemExit("Tesseract runtime is incomplete. Run scripts/prepare_tesseract.py.")
    for name, expected in MODELS.items():
        model = directory / "tessdata" / name
        if not model.is_file() or sha256(model) != expected:
            raise SystemExit(f"Tesseract model missing or invalid: {name}")
    version = subprocess.check_output([program, "--version"], cwd=directory, timeout=20, text=True)
    if (
        version.splitlines()[0].strip() != f"tesseract {TESSERACT}"
        or f"leptonica-{LEPTONICA}" not in version
    ):
        raise SystemExit(
            f"Expected Tesseract {TESSERACT} with Leptonica {LEPTONICA}. Got {version}"
        )
    print(version.strip(), flush=True)


def extract_source(repository: str, version: str, digest: str, staging: Path) -> Path:
    archive = verified_download(
        f"https://codeload.github.com/{repository}/tar.gz/refs/tags/{version}", digest
    )
    with tarfile.open(archive) as source:
        source.extractall(staging, filter="data")
    return staging / f"{repository.split('/')[-1]}-{version}"


def build(source: Path, build_dir: Path, *options: str) -> None:
    subprocess.run(
        [
            "cmake",
            "-S",
            str(source),
            "-B",
            str(build_dir),
            "-G",
            "Visual Studio 17 2022",
            "-A",
            "x64",
            "-T",
            "host=x64",
            "-DBUILD_SHARED_LIBS=OFF",
            "-DCMAKE_POLICY_DEFAULT_CMP0091=NEW",
            "-DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded",
            *options,
        ],
        check=True,
    )
    subprocess.run(
        ["cmake", "--build", str(build_dir), "--config", "Release", "--parallel", "4"],
        check=True,
    )


def main() -> None:
    if os.name != "nt" or not shutil.which("cmake"):
        raise SystemExit(
            "Use Windows with CMake and Visual Studio 2022 C++ tools to prepare Tesseract."
        )
    if RUNTIME.exists():
        verify_ocr_runtime(RUNTIME)
        return

    WORK.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="ocr-build-", dir=WORK) as temporary:
        staging = Path(temporary)
        lept = extract_source(
            "DanBloomberg/leptonica",
            LEPTONICA,
            "fa2b40c5caea96d1bb93a97486262aed8731b69ce25a84a6bf5d25323e33f631",
            staging,
        )
        tess = extract_source(
            "tesseract-ocr/tesseract",
            TESSERACT,
            "b02cf6f37cfc95be5bf7e4b2d39e51997b1ac41f7beb4e2bd16777bb67561c79",
            staging,
        )
        lept_build = staging / "lept-build"
        lept_install = staging / "lept-install"
        tess_build = staging / "tess-build"
        build(
            lept,
            lept_build,
            f"-DCMAKE_INSTALL_PREFIX={lept_install}",
            "-DBUILD_PROG=OFF",
            "-DSW_BUILD=OFF",
            *(
                f"-DENABLE_{codec}=OFF"
                for codec in ("ZLIB", "PNG", "GIF", "JPEG", "TIFF", "WEBP", "OPENJPEG")
            ),
        )
        subprocess.run(
            ["cmake", "--install", str(lept_build), "--config", "Release"],
            check=True,
        )
        build(
            tess,
            tess_build,
            f"-DCMAKE_PREFIX_PATH={lept_install}",
            "-DWIN32_MT_BUILD=ON",
            "-DGRAPHICS_DISABLED=ON",
            "-DOPENMP_BUILD=OFF",
            "-DENABLE_NATIVE=OFF",
            "-DBUILD_TRAINING_TOOLS=OFF",
            "-DDISABLE_TIFF=ON",
            "-DDISABLE_ARCHIVE=ON",
            "-DDISABLE_CURL=ON",
        )
        runtime = staging / "Tesseract"
        data = runtime / "tessdata"
        data.mkdir(parents=True)
        shutil.copy2(tess_build / "bin" / "Release" / "tesseract.exe", runtime)
        shutil.copy2(tess / "LICENSE", runtime / "Tesseract-LICENSE.txt")
        shutil.copy2(tess / "AUTHORS", runtime / "Tesseract-AUTHORS.txt")
        shutil.copy2(lept / "leptonica-license.txt", runtime / "Leptonica-LICENSE.txt")
        for name, digest in MODELS.items():
            shutil.copy2(verified_download(f"{MODELS_URL}/{name}", digest), data / name)
        license_file = verified_download(
            f"{MODELS_URL}/LICENSE", MODEL_LICENSE_SHA256, filename="tessdata-fast-LICENSE.txt"
        )
        shutil.copy2(license_file, runtime / "models-LICENSE.txt")
        verify_ocr_runtime(runtime)
        runtime.rename(RUNTIME)
    print(f"Prepared {RUNTIME}", flush=True)


if __name__ == "__main__":
    main()
