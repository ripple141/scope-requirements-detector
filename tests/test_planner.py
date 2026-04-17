"""Unit tests for the ticket planner — no API calls required."""
import pytest
from src.planner import build_breakdown
from src.models import IssueType, Priority


SAMPLE_ANALYSIS = {
    "project_name": "GPU Health Checks",
    "suggested_key": "GHC",
    "summary": "Validates GPU health across thermal, memory, and NVLink dimensions.",
    "fix_versions": ["V1", "V1.1"],
    "epics": [
        {
            "summary": "Thermal Validation Checks",
            "epic_name": "Thermal Validation",
            "description": "All thermal sensor and throttling checks",
            "priority": "High",
            "labels": ["gb200", "h100"],
            "assignee_role": "Thermal EM"
        },
        {
            "summary": "Memory Integrity Checks",
            "epic_name": "Memory Integrity",
            "description": "ECC and bandwidth validation",
            "priority": "High",
            "labels": ["h100"],
            "assignee_role": "Memory EM"
        }
    ],
    "stories": [
        {
            "summary": "Report GPU junction temperature",
            "description": "GPU junction temp must be reported vs TDP thresholds",
            "acceptance_criteria": "Test passes when temp delta < 5°C from TDP",
            "epic_summary": "Thermal Validation Checks",
            "priority": "High",
            "fix_version": "V1",
            "labels": ["gb200", "thermal", "functional"],
            "assignee_role": "engineer"
        },
        {
            "summary": "Validate ECC single-bit errors",
            "description": "ECC single-bit error counts must be retrievable per GPU",
            "acceptance_criteria": "Count returned within 100ms for all attached GPUs",
            "epic_summary": "Memory Integrity Checks",
            "priority": "Medium",
            "fix_version": "V1",
            "labels": ["h100", "ecc"],
            "assignee_role": "engineer"
        }
    ],
    "preflight_blockers": ["Jira project GHC does not exist — submit IT request"],
    "preflight_warnings": [],
    "assumptions": []
}


def test_build_breakdown_structure():
    bd = build_breakdown(SAMPLE_ANALYSIS)
    assert bd.project_name == "GPU Health Checks"
    assert bd.project_key == "GHC"
    assert len(bd.epics) == 2
    assert len(bd.stories) == 2
    assert bd.total_tickets() == 4


def test_epic_types():
    bd = build_breakdown(SAMPLE_ANALYSIS)
    for epic in bd.epics:
        assert epic.issue_type == IssueType.EPIC


def test_story_types():
    bd = build_breakdown(SAMPLE_ANALYSIS)
    for story in bd.stories:
        assert story.issue_type == IssueType.STORY


def test_story_epic_linking():
    bd = build_breakdown(SAMPLE_ANALYSIS)
    thermal_story = bd.stories[0]
    assert thermal_story.parent_key == "Thermal Validation Checks"


def test_acceptance_criteria_in_description():
    bd = build_breakdown(SAMPLE_ANALYSIS)
    story = bd.stories[0]
    assert "Definition of Done" in story.description
    assert "5°C" in story.description


def test_fix_versions():
    bd = build_breakdown(SAMPLE_ANALYSIS)
    assert "V1" in bd.fix_versions
    assert bd.stories[0].fix_version == "V1"


def test_preflight_blockers():
    bd = build_breakdown(SAMPLE_ANALYSIS)
    assert len(bd.preflight_blockers) == 1
    assert "IT request" in bd.preflight_blockers[0]


def test_stories_for_epic():
    bd = build_breakdown(SAMPLE_ANALYSIS)
    thermal_stories = bd.stories_for_epic("Thermal Validation Checks")
    assert len(thermal_stories) == 1
    assert thermal_stories[0].summary == "Report GPU junction temperature"
