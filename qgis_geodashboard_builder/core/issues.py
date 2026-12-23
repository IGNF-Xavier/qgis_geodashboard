"""Signalement structuré : le cœur renvoie des codes, l'interface les présente."""

from __future__ import annotations

from dataclasses import dataclass

from .i18n import colon

ERROR = "error"
WARNING = "warning"
INFO = "info"


@dataclass(frozen=True)
class Issue:
    code: str
    severity: str
    message: str
    where: str = ""

    def __str__(self) -> str:
        place = f"{self.where}{colon()}" if self.where else ""
        return f"[{self.severity}] {place}{self.message}"


def errors(issues: list[Issue]) -> list[Issue]:
    return [issue for issue in issues if issue.severity == ERROR]
