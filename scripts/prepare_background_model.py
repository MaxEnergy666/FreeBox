"""Prepare the pinned BiRefNet Lite model for local use and Windows packaging."""

import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from prepare_libreoffice import WORK, sha256, verified_download

RUNTIME = WORK / "BiRefNet"
MODEL = "birefnet-lite-512.onnx"
MODEL_REPOSITORY = "https://huggingface.co/studioludens/birefnet-lite-512"
MODEL_REVISION = "962e67969ec6acec9c19fab76acee4f5e22e990c"
MODEL_URL = f"{MODEL_REPOSITORY}/resolve/{MODEL_REVISION}/onnx/model_fp16.onnx"
MODEL_SHA256 = "eff9216bb2f9d3f023d9c2b7196845a7485739ab1f231593633e4d2344ffc516"
LICENSE_NAME = "BiRefNet-LICENSE.txt"
LICENSE_URL = f"{MODEL_REPOSITORY}/raw/{MODEL_REVISION}/LICENSE"
LICENSE_SHA256 = "b5cd5faac84a0acb8a6bdb8aeef0919e528891be27216df84eab398d7c8bd2aa"


def verify_background_model(directory: Path) -> None:
    for name, digest in ((MODEL, MODEL_SHA256), (LICENSE_NAME, LICENSE_SHA256)):
        file = directory / name
        if not file.is_file() or sha256(file) != digest:
            raise SystemExit(f"Missing or invalid {name}. Run scripts/prepare_background_model.py.")


def main() -> None:
    if not RUNTIME.exists():
        model = verified_download(MODEL_URL, MODEL_SHA256, filename=MODEL)
        license_file = verified_download(LICENSE_URL, LICENSE_SHA256, filename=LICENSE_NAME)
        with TemporaryDirectory(prefix="background-model-", dir=WORK) as temporary:
            staging = Path(temporary) / RUNTIME.name
            staging.mkdir()
            shutil.copy2(model, staging / MODEL)
            shutil.copy2(license_file, staging / LICENSE_NAME)
            staging.rename(RUNTIME)
    verify_background_model(RUNTIME)
    print(f"Prepared {RUNTIME}", flush=True)


if __name__ == "__main__":
    main()
