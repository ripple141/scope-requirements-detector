"""Converts raw analysis JSON into structured ProjectBreakdown for review."""
from __future__ import annotations
from src.models import JiraTicket, ProjectBreakdown, Priority, IssueType


_PRIORITY_MAP = {
    "highest": Priority.HIGHEST,
    "high": Priority.HIGH,
    "medium": Priority.MEDIUM,
    "low": Priority.LOW,
    "lowest": Priority.LOWEST,
}


def build_breakdown(analysis: dict) -> ProjectBreakdown:
    """Convert Claude's analysis dict into a typed ProjectBreakdown."""
    epics = [_build_epic(e) for e in analysis.get("epics", [])]
    stories = [_build_story(s, analysis.get("fix_versions", [])) for s in analysis.get("stories", [])]

    # Wire stories to epics by matching summary text
    epic_index = {e.summary.lower(): e.summary for e in epics}
    for story in stories:
        raw_parent = (story.parent_key or "").lower()
        if raw_parent in epic_index:
            story.parent_key = epic_index[raw_parent]

    return ProjectBreakdown(
        project_name=analysis.get("project_name", "Unnamed Project"),
        project_key=analysis.get("suggested_key", "PROJ"),
        fix_versions=analysis.get("fix_versions", []),
        epics=epics,
        stories=stories,
        preflight_blockers=analysis.get("preflight_blockers", []),
        preflight_warnings=analysis.get("preflight_warnings", []),
        metadata={
            "summary": analysis.get("summary", ""),
            "assumptions": analysis.get("assumptions", []),
        },
    )


def _build_epic(raw: dict) -> JiraTicket:
    return JiraTicket(
        summary=raw["summary"],
        description=raw.get("description", ""),
        issue_type=IssueType.EPIC,
        priority=_PRIORITY_MAP.get(raw.get("priority", "medium").lower(), Priority.MEDIUM),
        labels=raw.get("labels", []),
        assignee=raw.get("assignee_role"),
        epic_name=raw.get("epic_name", raw["summary"]),
    )


def _build_story(raw: dict, fix_versions: list[str]) -> JiraTicket:
    description = raw.get("description", "")
    criteria = raw.get("acceptance_criteria", "")
    if criteria:
        description = f"{description}\n\n**Definition of Done:**\n{criteria}"

    fix_version = raw.get("fix_version")
    if not fix_version and fix_versions:
        fix_version = fix_versions[0]

    return JiraTicket(
        summary=raw["summary"],
        description=description,
        issue_type=IssueType.STORY,
        priority=_PRIORITY_MAP.get(raw.get("priority", "medium").lower(), Priority.MEDIUM),
        fix_version=fix_version,
        labels=raw.get("labels", []),
        assignee=raw.get("assignee_role"),
        parent_key=raw.get("epic_summary"),  # resolved to actual key after epic creation
    )
