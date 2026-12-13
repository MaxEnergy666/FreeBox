from pathlib import Path
from unittest.mock import Mock

import pytest


@pytest.fixture
def builder(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import build_windows

    return build_windows


@pytest.mark.parametrize(
    ("package", "expected"),
    [
        ("openpyxl", ["LICENCE.rst"]),
        ("et-xmlfile", ["LICENCE.rst", "LICENCE.python", "AUTHORS.txt"]),
        ("pypdf", ["LICENSE"]),
    ],
)
def test_excel_and_pdf_notices(builder, tmp_path, package, expected):
    builder.copy_package_notices(package, tmp_path)
    for name in expected:
        assert (tmp_path / name).stat().st_size > 0


def test_missing_declared_notice_stops_build(builder, tmp_path, monkeypatch):
    info = Mock(files=[])
    info.metadata.get_all.return_value = ["LICENCE.rst"]
    monkeypatch.setattr(builder, "distribution", lambda package: info)
    with pytest.raises(RuntimeError, match="LICENCE.rst"):
        builder.copy_package_notices("example", tmp_path)


def test_bundle_keeps_modules_and_omits_local_install_paths(builder, tmp_path, monkeypatch):
    bundle = tmp_path / "dist" / "FreeBox"
    metadata = bundle / "_internal" / "example.dist-info"
    metadata.mkdir(parents=True)
    (metadata / "direct_url.json").write_text('{"url": "file:///local"}')
    (metadata / "METADATA").write_text("Version: 1.0")
    office = tmp_path / "office"
    cache = office / "program" / "__pycache__"
    cache.mkdir(parents=True)
    (cache / "module.pyc").write_bytes(b"cached")
    (cache.parent / "module.py").write_text("value = 1")
    for name in ("OCR_RUNTIME", "BACKGROUND_MODEL"):
        (tmp_path / name).mkdir()
        monkeypatch.setattr(builder, name, tmp_path / name)
    monkeypatch.setattr(builder, "RUNTIME", office)
    monkeypatch.setattr(builder, "copy_notices", Mock())

    builder.prepare_bundle_files(bundle)

    assert not (metadata / "direct_url.json").exists()
    assert (metadata / "METADATA").read_text() == "Version: 1.0"
    program = bundle / "LibreOffice" / "program"
    assert not (program / "__pycache__").exists()
    assert (program / "module.py").read_text() == "value = 1"
    assert (cache / "module.pyc").read_bytes() == b"cached"


def test_move_artifact_retries_only_sharing_violations(builder, tmp_path, monkeypatch):
    monkeypatch.setattr(builder.time, "sleep", Mock())
    busy = PermissionError()
    busy.winerror = 32
    source = Mock()
    target = tmp_path / "installer.exe"
    source.replace.side_effect = [busy, None]
    builder.move_artifact(source, target)
    assert source.replace.call_count == 2

    denied = PermissionError()
    denied.winerror = 5
    source.replace.side_effect = [denied]
    with pytest.raises(PermissionError):
        builder.move_artifact(source, target)
