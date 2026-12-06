import os
from threading import Event

import pytest

from freebox.core.errors import TaskCancelled, TaskError
from freebox.tools.file.rename import RenameMode, RenameRule, preview_renames, rename_file

windows_rename = pytest.mark.skipif(os.name != "nt", reason="Windows no-replace rename")


@pytest.mark.parametrize(
    ("rule", "names"),
    [
        (RenameRule(RenameMode.PREFIX, "已阅 "), ["已阅 一 旧.TXT", "已阅 二 旧"]),
        (RenameRule(RenameMode.SUFFIX, " 完成"), ["一 旧 完成.TXT", "二 旧 完成"]),
        (RenameRule(RenameMode.NUMBER, first_number=9), ["一 旧_009.TXT", "二 旧_010"]),
        (RenameRule(RenameMode.REPLACE, "旧", "新"), ["一 新.TXT", "二 新"]),
    ],
)
def test_preview_preserves_extensions_and_file_contents(tmp_path, rule, names) -> None:
    sources = (tmp_path / "一 旧.TXT", tmp_path / "二 旧")
    for source in sources:
        source.write_bytes(b"content")
    entries = preview_renames(sources, rule, Event())
    assert [entry.name for entry in entries] == names
    assert all(entry.ready for entry in entries)
    assert set(tmp_path.iterdir()) == set(sources)
    assert all(source.read_bytes() == b"content" for source in sources)


def test_duplicate_targets_are_detected_per_folder(tmp_path) -> None:
    other = tmp_path / "其他 文件夹"
    other.mkdir()
    sources = (tmp_path / "x资料.txt", tmp_path / "xx资料.txt", other / "x资料.txt")
    for source in sources:
        source.touch()
    entries = preview_renames(sources, RenameRule(RenameMode.REPLACE, "x"), Event())
    assert [entry.ready for entry in entries] == [False, False, True]
    assert "同一个名称" in entries[0].issue and "同一个名称" in entries[1].issue


@pytest.mark.parametrize("prefix", ["目录/", "目录\\", "<", "COM¹.", "NUL.", "中" * 256])
def test_invalid_target_is_blocked(tmp_path, prefix) -> None:
    source = tmp_path / "文件.txt"
    source.touch()
    (entry,) = preview_renames((source,), RenameRule(RenameMode.PREFIX, prefix), Event())
    assert entry.issue
    assert not entry.ready


def test_preview_distinguishes_directory_conflict_unchanged_and_missing(tmp_path) -> None:
    existing = tmp_path / "a旧.txt"
    unchanged = tmp_path / "原名.txt"
    missing = tmp_path / "b旧.txt"
    folder = tmp_path / "文件夹旧.txt"
    existing.touch()
    unchanged.touch()
    folder.mkdir()
    existing.with_name("a新.txt").mkdir()
    entries = preview_renames(
        (existing, unchanged, missing, folder), RenameRule(RenameMode.REPLACE, "旧", "新"), Event()
    )
    assert [entry.issue for entry in entries] == [
        "已有同名文件或文件夹",
        "",
        "原文件已移动或删除",
        "只支持普通文件。",
    ]
    assert not any(entry.ready for entry in entries)


@windows_rename
def test_late_conflict_and_cancel_preserve_files(tmp_path) -> None:
    source = tmp_path / "原 文件.txt"
    source.write_bytes(b"source")
    cancellation = Event()
    (entry,) = preview_renames((source,), RenameRule(RenameMode.PREFIX, "新 "), cancellation)
    target = tmp_path / entry.name
    target.write_bytes(b"keep")
    with pytest.raises(TaskError, match="已有同名"):
        rename_file(entry, cancellation)
    assert (source.read_bytes(), target.read_bytes()) == (b"source", b"keep")

    target.unlink()
    cancellation.set()
    with pytest.raises(TaskCancelled):
        rename_file(entry, cancellation)
    assert not target.exists()
    assert source.read_bytes() == b"source"


@windows_rename
def test_preview_does_not_apply_to_a_replacement_file(tmp_path) -> None:
    source = tmp_path / "原件.txt"
    backup = tmp_path / "已移走.txt"
    source.write_bytes(b"original")
    (entry,) = preview_renames((source,), RenameRule(RenameMode.PREFIX, "新 "), Event())
    source.rename(backup)
    source.write_bytes(b"replacement")
    with pytest.raises(TaskError, match="原文件已被替换"):
        rename_file(entry, Event())
    assert backup.read_bytes() == b"original"
    assert source.read_bytes() == b"replacement"
    assert not (tmp_path / entry.name).exists()


@windows_rename
def test_can_change_only_the_case_without_rewriting_contents(tmp_path) -> None:
    source = tmp_path / "文件 A.TxT"
    source.write_bytes(b"\x00\x01\xff")
    (entry,) = preview_renames((source,), RenameRule(RenameMode.REPLACE, "A", "a"), Event())
    output = rename_file(entry, Event())
    assert output.name == "文件 a.TxT"
    assert [path.name for path in tmp_path.iterdir()] == [output.name]
    assert output.read_bytes() == b"\x00\x01\xff"
