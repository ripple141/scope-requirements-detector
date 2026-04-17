from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class Priority(str, Enum):
    HIGHEST = "Highest"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    LOWEST = "Lowest"


class IssueType(str, Enum):
    EPIC = "Epic"
    STORY = "Story"
    TASK = "Task"


@dataclass
class JiraTicket:
    summary: str          # 4-5 words max per TPM rules
    description: str      # full requirement text + acceptance criteria
    issue_type: IssueType
    priority: Priority = Priority.MEDIUM
    fix_version: Optional[str] = None
    labels: list[str] = field(default_factory=list)
    assignee: Optional[str] = None
    parent_key: Optional[str] = None  # set after epic is created
    epic_name: Optional[str] = None   # only for epics
    jira_key: Optional[str] = None    # populated after creation
    source_text: Optional[str] = None # original requirement text for traceability


@dataclass
class ProjectBreakdown:
    project_name: str
    project_key: str
    fix_versions: list[str]
    epics: list[JiraTicket]
    stories: list[JiraTicket]
    preflight_blockers: list[str]
    preflight_warnings: list[str]
    metadata: dict = field(default_factory=dict)

    def total_tickets(self) -> int:
        return len(self.epics) + len(self.stories)

    def stories_for_epic(self, epic_summary: str) -> list[JiraTicket]:
        return [s for s in self.stories if s.parent_key == epic_summary]
