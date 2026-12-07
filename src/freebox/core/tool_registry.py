from dataclasses import dataclass


@dataclass(frozen=True)
class ToolInfo:
    id: str
    title: str
    category: str
    description: str
    formats: tuple[str, ...]
    icon: str = "document"
    aliases: tuple[str, ...] = ()
