"""Uses Claude to extract project scope and requirements from document text."""
from __future__ import annotations
import json
import os
from pathlib import Path

import anthropic

FRAMEWORK_PATH = Path(__file__).parent.parent.parent / "prompts" / "tpm_framework.md"

SYSTEM_PROMPT = FRAMEWORK_PATH.read_text()

ANALYSIS_PROMPT = """Analyze the following document and extract the complete project scope and requirements.

Return a JSON object with this exact structure:
{{
  "project_name": "string — full project name",
  "suggested_key": "string — 2-6 char Jira project key (uppercase letters only)",
  "summary": "string — 2-3 sentence description of what this project delivers",
  "fix_versions": ["list of milestone/release names found in the doc, e.g. V1, V1.1"],
  "epics": [
    {{
      "summary": "4-5 word title",
      "epic_name": "Full section name",
      "description": "What this epic covers",
      "priority": "High|Medium|Low",
      "labels": ["label1", "label2"],
      "assignee_role": "Engineering Manager or team name"
    }}
  ],
  "stories": [
    {{
      "summary": "4-5 word action phrase",
      "description": "Full requirement text verbatim from source",
      "acceptance_criteria": "Specific, testable definition of done",
      "epic_summary": "must match one of the epic summaries above",
      "priority": "Highest|High|Medium|Low|Lowest",
      "fix_version": "which milestone this belongs to",
      "labels": ["label1", "label2"],
      "assignee_role": "individual engineer or role"
    }}
  ],
  "preflight_blockers": ["list of blocking prerequisites not yet met"],
  "preflight_warnings": ["list of non-blocking issues to watch"],
  "assumptions": ["list of assumptions made during mapping"]
}}

Rules:
- Epic summaries must be 4-5 words, title-case
- Story summaries must be 4-5 words, action-oriented
- Every story must map to exactly one epic
- Include ALL requirements — do not skip vague ones, flag them in preflight_warnings instead
- If a requirement is too vague for an actionable story, include it with a note in the description
- For enumerated catalogs or check lists, group by category into epics; individual items become stories

Document to analyze:
{document_text}"""


def analyze_document(document_text: str, *, project_key: str | None = None) -> dict:
    """Send document to Claude and get structured ticket breakdown."""
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    prompt = ANALYSIS_PROMPT.format(document_text=document_text[:50000])  # safe token limit

    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=8192,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
        extra_headers={"anthropic-beta": "prompt-caching-2024-07-31"},
    )

    response_text = message.content[0].text

    # Extract JSON from response (Claude sometimes wraps in markdown)
    json_str = _extract_json(response_text)
    result = json.loads(json_str)

    if project_key:
        result["suggested_key"] = project_key.upper()

    return result


def _extract_json(text: str) -> str:
    """Pull JSON from a response that may contain markdown fences."""
    if "```json" in text:
        start = text.index("```json") + 7
        end = text.index("```", start)
        return text[start:end].strip()
    if "```" in text:
        start = text.index("```") + 3
        end = text.index("```", start)
        return text[start:end].strip()
    # Find first { and last }
    start = text.find("{")
    end = text.rfind("}") + 1
    if start >= 0 and end > start:
        return text[start:end]
    return text
