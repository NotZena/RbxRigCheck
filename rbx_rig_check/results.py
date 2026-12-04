from dataclasses import dataclass, field
from enum import Enum
from typing import List


class Severity(str, Enum):
    PASS = "PASS"
    WARNING = "WARNING"
    ERROR = "ERROR"


@dataclass(frozen=True)
class Finding:
    check_id: str
    severity: Severity
    title: str
    summary: str
    reason: str
    object_name: str = ""
    bone_name: str = ""
    vertex_indices: tuple[int, ...] = ()

    def format_vertex_preview(self, limit: int = 12) -> str:
        if not self.vertex_indices:
            return ""
        shown = ", ".join(str(idx) for idx in self.vertex_indices[:limit])
        total = len(self.vertex_indices)
        if total > limit:
            return f"{total} vertices (first {limit}: {shown}, ...)"
        return f"{total} vertex/vertices ({shown})"


@dataclass
class ScanReport:
    armature_name: str
    findings: List[Finding] = field(default_factory=list)

    @property
    def error_count(self) -> int:
        return sum(1 for item in self.findings if item.severity == Severity.ERROR)

    @property
    def warning_count(self) -> int:
        return sum(1 for item in self.findings if item.severity == Severity.WARNING)

    @property
    def pass_count(self) -> int:
        return sum(1 for item in self.findings if item.severity == Severity.PASS)