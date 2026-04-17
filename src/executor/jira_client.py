"""Pushes a ProjectBreakdown to Jira via REST API v3."""
from __future__ import annotations
import os
import time
from typing import Any

import requests
from requests.auth import HTTPBasicAuth

from src.models import JiraTicket, ProjectBreakdown, IssueType


class JiraClient:
    def __init__(
        self,
        base_url: str | None = None,
        email: str | None = None,
        api_token: str | None = None,
    ):
        self.base_url = (base_url or os.environ["JIRA_BASE_URL"]).rstrip("/")
        self.auth = HTTPBasicAuth(
            email or os.environ["JIRA_EMAIL"],
            api_token or os.environ["JIRA_API_TOKEN"],
        )
        self.headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    def _post(self, path: str, payload: dict) -> dict:
        resp = requests.post(
            f"{self.base_url}/rest/api/3/{path}",
            json=payload,
            auth=self.auth,
            headers=self.headers,
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()

    def _get(self, path: str) -> dict:
        resp = requests.get(
            f"{self.base_url}/rest/api/3/{path}",
            auth=self.auth,
            headers=self.headers,
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()

    def get_project(self, project_key: str) -> dict:
        return self._get(f"project/{project_key}")

    def create_fix_version(self, project_key: str, version_name: str) -> dict:
        return self._post("version", {
            "name": version_name,
            "project": project_key,
            "released": False,
        })

    def ensure_fix_versions(self, project_key: str, versions: list[str]) -> dict[str, str]:
        """Create fix versions if they don't exist. Returns name → id mapping."""
        existing = self._get(f"project/{project_key}/versions")
        existing_names = {v["name"]: v["id"] for v in existing}
        version_ids: dict[str, str] = {}

        for name in versions:
            if name in existing_names:
                version_ids[name] = existing_names[name]
            else:
                result = self.create_fix_version(project_key, name)
                version_ids[name] = result["id"]

        return version_ids

    def create_epic(self, ticket: JiraTicket, project_key: str) -> str:
        """Create an epic and return its Jira key."""
        payload = _build_payload(ticket, project_key, issue_type="Epic")
        if ticket.epic_name:
            payload["fields"]["customfield_10011"] = ticket.epic_name  # Epic Name field
        result = self._post("issue", payload)
        return result["key"]

    def create_story(
        self,
        ticket: JiraTicket,
        project_key: str,
        epic_key: str,
        version_ids: dict[str, str],
    ) -> str:
        """Create a story linked to its parent epic."""
        payload = _build_payload(ticket, project_key, issue_type="Story")
        # Link to epic (Jira Cloud uses parent field)
        payload["fields"]["parent"] = {"key": epic_key}
        # Fix version
        if ticket.fix_version and ticket.fix_version in version_ids:
            payload["fields"]["fixVersions"] = [{"id": version_ids[ticket.fix_version]}]
        result = self._post("issue", payload)
        return result["key"]

    def push_breakdown(
        self,
        breakdown: ProjectBreakdown,
        *,
        dry_run: bool = False,
        rate_limit_ms: int = 200,
    ) -> dict[str, list[str]]:
        """
        Push all epics then stories. Returns dict with 'epics' and 'stories' keys
        containing the created Jira keys.
        """
        created: dict[str, list[str]] = {"epics": [], "stories": []}
        project_key = breakdown.project_key

        if dry_run:
            print(f"[DRY RUN] Would create {len(breakdown.epics)} epics and {len(breakdown.stories)} stories in {project_key}")
            return created

        # Ensure fix versions exist
        version_ids = self.ensure_fix_versions(project_key, breakdown.fix_versions)

        # Epic summary → Jira key mapping
        epic_key_map: dict[str, str] = {}

        for epic in breakdown.epics:
            jira_key = self.create_epic(epic, project_key)
            epic.jira_key = jira_key
            epic_key_map[epic.summary.lower()] = jira_key
            created["epics"].append(jira_key)
            time.sleep(rate_limit_ms / 1000)

        for story in breakdown.stories:
            parent_summary = (story.parent_key or "").lower()
            epic_key = epic_key_map.get(parent_summary)
            if not epic_key:
                print(f"  Warning: no epic found for story '{story.summary}', skipping parent link")
                epic_key = created["epics"][0] if created["epics"] else None

            if epic_key:
                jira_key = self.create_story(story, project_key, epic_key, version_ids)
                story.jira_key = jira_key
                created["stories"].append(jira_key)
                time.sleep(rate_limit_ms / 1000)

        return created


def _build_payload(ticket: JiraTicket, project_key: str, issue_type: str) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "project": {"key": project_key},
        "summary": ticket.summary,
        "issuetype": {"name": issue_type},
        "priority": {"name": ticket.priority.value},
    }

    if ticket.description:
        fields["description"] = {
            "type": "doc",
            "version": 1,
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": ticket.description}],
                }
            ],
        }

    if ticket.labels:
        fields["labels"] = ticket.labels

    if ticket.assignee:
        # assignee is a role string, not a Jira account ID — skip if not a real ID
        if "@" not in ticket.assignee and len(ticket.assignee) < 30:
            pass  # skip role strings; PMs will assign manually
        else:
            fields["assignee"] = {"id": ticket.assignee}

    return {"fields": fields}
