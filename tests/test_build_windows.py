from pathlib import Path
from unittest.mock import Mock
from zipfile import ZipFile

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


def test_only_approved_desktop_runtime_is_bundled(builder, tmp_path, monkeypatch):
    import windows_runtime as runtime

    package = tmp_path / "test.vsix"
    with ZipFile(package, "w") as archive:
        for name in runtime.FILES:
            archive.writestr(runtime.DIRECTORY + name, name.encode())
        archive.writestr("debug_nonredist/msvcp140.dll", b"debug")
    download = Mock(return_value=package)
    monkeypatch.setattr(runtime, "verified_download", download)
    internal = tmp_path / "_internal"
    numpy = internal / "numpy.libs"
    numpy.mkdir(parents=True)
    alias = numpy / ("msvcp140-" + "0" * 32 + ".dll")
    names = ["ucrtbase.dll", "api-ms-win-core-file.dll", "api-ms-win-crt-math.dll"]
    for path in [alias, internal / "vcruntime140.dll", *(internal / n for n in names)]:
        path.write_bytes(b"from host")
    runtime.prepare_windows_runtime(tmp_path)
    download.assert_called_once_with(runtime.URL, runtime.SHA256)
    assert not any((internal / n).exists() for n in names)
    assert alias.read_bytes() == b"msvcp140.dll"
    assert (internal / "vcruntime140.dll").read_bytes() == b"vcruntime140.dll"
    (internal / "msvcp140d.dll").touch()
    with pytest.raises(RuntimeError, match="msvcp140d"):
        runtime.prepare_windows_runtime(tmp_path)
