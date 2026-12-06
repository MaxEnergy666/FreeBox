import os
import re
import stat
from collections import Counter
from dataclasses import dataclass, replace
from enum import StrEnum
from pathlib import Path
from threading import Event

from freebox.core.errors import TaskCancelled, TaskError
from freebox.core.tool_registry import ToolInfo

RENAME_TOOL = ToolInfo(
    "batch-rename", "批量重命名", "文件管理", "按规则预览并重命名多个文件。", ("改名", "rename")
)
INVALID_NAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
DEVICE_NAME = re.compile(r"CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[1-9¹²³]", re.I)


class RenameMode(StrEnum):
    PREFIX = "prefix"
    SUFFIX = "suffix"
    NUMBER = "number"
    REPLACE = "replace"


@dataclass(frozen=True)
class RenameRule:
    mode: RenameMode
    text: str = ""
    replacement: str = ""
    first_number: int = 1

    def name_for(self, source: Path, index: int) -> str:
        stem = source.stem
        match self.mode:
            case RenameMode.PREFIX:
                stem = self.text + stem
            case RenameMode.SUFFIX:
                stem += self.text
            case RenameMode.NUMBER:
                stem = f"{stem}_{self.first_number + index:03}"
            case RenameMode.REPLACE:
                stem = stem.replace(self.text, self.replacement)
        return stem + source.suffix if stem else ""


@dataclass(frozen=True)
class RenameEntry:
    source: Path
    name: str
    identity: tuple[int, int] | None = None
    issue: str = ""

    @property
    def ready(self) -> bool:
        return not self.issue and self.name != self.source.name


def _file_identity(path: Path) -> tuple[int, int]:
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode):
        raise TaskError("只支持普通文件。")
    return info.st_dev, info.st_ino


def _invalid_name(name: str) -> str:
    if (
        not name
        or name.endswith((".", " "))
        or INVALID_NAME.search(name)
        or DEVICE_NAME.fullmatch(name.split(".", 1)[0].rstrip())
    ):
        return "不可用的文件名"
    if len(name.encode("utf-16-le", errors="surrogatepass")) > 510:
        return "文件名太长"
    return ""


def _preview_entry(path: Path, name: str) -> RenameEntry:
    identity = None
    issue = _invalid_name(name)
    if not issue:
        try:
            identity = _file_identity(path)
            target = path.with_name(name)
            if path != target and os.path.lexists(target):
                issue = "已有同名文件或文件夹"
        except FileNotFoundError:
            issue = "原文件已移动或删除"
        except TaskError as error:
            issue = str(error)
        except OSError:
            issue = "无法检查原文件"
    return RenameEntry(path, name, identity, issue)


def preview_renames(
    sources: tuple[Path, ...], rule: RenameRule, cancellation: Event
) -> list[RenameEntry]:
    if rule.mode != RenameMode.NUMBER and not rule.text:
        raise TaskError("请填写改名规则。")
    entries = []
    for index, path in enumerate(sources):
        if cancellation.is_set():
            raise TaskCancelled
        entries.append(_preview_entry(path, rule.name_for(path, index)))
    targets = Counter(entry.source.with_name(entry.name) for entry in entries if entry.ready)
    return [
        replace(entry, issue="本批有多个文件将使用同一个名称")
        if entry.ready and targets[entry.source.with_name(entry.name)] > 1
        else entry
        for entry in entries
    ]


def rename_file(entry: RenameEntry, cancellation: Event) -> Path:
    if not entry.ready or entry.identity is None:
        raise TaskError("请重新预览后确认改名。")
    if os.name != "nt":
        raise TaskError("当前版本仅支持在 Windows 上执行批量重命名。")
    source = entry.source
    target = source.with_name(entry.name)
    try:
        if _file_identity(source) != entry.identity:
            raise TaskError("原文件已被替换，请重新选择。")
        if cancellation.is_set():
            raise TaskCancelled
        # Windows rename does not replace an existing directory entry.
        return source.rename(target)
    except FileExistsError as error:
        raise TaskError("已有同名文件或文件夹，已保留原文件。") from error
    except FileNotFoundError as error:
        raise TaskError("原文件已移动或删除。") from error
    except OSError as error:
        if source != target and os.path.lexists(target):
            raise TaskError("已有同名文件或文件夹，已保留原文件。") from error
        raise TaskError("无法改名，请检查文件是否被占用或没有修改权限。") from error
