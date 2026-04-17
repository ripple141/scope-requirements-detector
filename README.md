# jira-ai-pm

AI-powered Jira ticket generator for Technical Program Managers. Feed it a PRD, get back a complete Jira project breakdown (epics, stories, fix versions, labels) built on TPM best practices — then push it to Jira in one command.

> Built from TPM expert knowledge sessions (Ripple Patel's framework). The mapping rules are grounded in real TPM practice, not generic AI guessing.

---

## How It Works

Two phases, one command or separate:

```
Phase 1 — Plan           Phase 2 — Execute
───────────────          ─────────────────
PRD / doc file           breakdown.json
      │                        │
      ▼                        ▼
  Claude API              Jira REST API
      │                        │
      ▼                        ▼
 breakdown.json         Epics + Stories
 (review before          created in Jira
  touching Jira)
```

**Phase 1 (Plan):** Claude reads your document, applies TPM hierarchy rules, and outputs a structured breakdown: epics mapped to PRD sections, stories for each requirement row, fix versions tied to milestones, labels by platform/module/tier. You review it in terminal before anything touches Jira.

**Phase 2 (Execute):** Once you approve, the tool creates epics first, then stories linked to their parent epics — with correct fix versions, labels, and priorities. Engineers create their own sub-tasks from there.

---

## Quick Start

### 1. Install

```bash
git clone https://github.com/your-org/jira-ai-pm.git
cd jira-ai-pm
pip install -e .
```

### 2. Configure

```bash
cp .env.example .env
# Edit .env with your API keys
```

Required environment variables:
| Variable | Where to get it |
|----------|----------------|
| `ANTHROPIC_API_KEY` | [console.anthropic.com](https://console.anthropic.com) |
| `JIRA_BASE_URL` | Your org's Jira URL, e.g. `https://nvidia.atlassian.net` |
| `JIRA_EMAIL` | Your Atlassian account email |
| `JIRA_API_TOKEN` | [id.atlassian.com/manage-profile/security/api-tokens](https://id.atlassian.com/manage-profile/security/api-tokens) |

Load your `.env`:
```bash
source .env   # or use direnv / dotenv
```

### 3. Run

**One-shot (plan + optional execute):**
```bash
jira-ai-pm run my_prd.docx --project-key HC
```

**Step-by-step (recommended for first use):**
```bash
# Step 1: Generate and review the breakdown
jira-ai-pm plan my_prd.docx --project-key HC

# Review the saved breakdown JSON, edit if needed, then:
# Step 2: Push approved breakdown to Jira
jira-ai-pm execute my_prd_breakdown.json
```

**Dry run (see what would be created without touching Jira):**
```bash
jira-ai-pm execute my_prd_breakdown.json --dry-run
```

---

## Supported Input Formats

| Format | Notes |
|--------|-------|
| `.docx` | Microsoft Word (recommended) |
| `.md` | Markdown PRDs |
| `.txt` | Plain text |
| `.pdf` | Requires `pip install -e ".[pdf]"` |

---

## TPM Framework (the rules behind the AI)

The AI is grounded in a specific TPM expert framework. Key rules:

**Hierarchy:**
- **Epic** = top-level requirement category (PRD section header). Assigned to EM.
- **Story** = individual requirement row or catalog item. Assigned to engineer.
- **Task** = engineers create themselves. This tool never creates tasks.

**Ticket hygiene:**
- Summary: 4-5 words max, action-oriented
- Description: full requirement text verbatim
- Acceptance criteria: included as "Definition of Done" in description
- Fix Version: most important field — all queries are built off it
- Labels: hardware platform (`gb200`, `h100`), module (`catalog`, `toolkit`, `oss`), tier

**For large check catalogs (e.g., 200+ health checks):**
- Check *categories* (thermal, ECC, NVLink) → epics
- Individual checks → stories within those epics
- Avoids burying check priorities in tasks

See [`prompts/tpm_framework.md`](prompts/tpm_framework.md) for the complete rule set used in the AI prompt.

---

## Pre-flight Checks

The tool automatically flags blockers before creating any tickets:

- Jira project doesn't exist yet (requires IT request — cannot self-serve)
- No fix versions defined
- nSpect registration not completed (required before PLC)

You can proceed past warnings but must explicitly confirm blockers.

---

## Commands

```
jira-ai-pm plan <document> [options]     # Analyze doc, generate breakdown for review
jira-ai-pm execute <breakdown.json>      # Push approved breakdown to Jira
jira-ai-pm run <document> [options]      # Plan + optionally execute in one flow
```

**Options:**
```
--project-key, -k   Jira project key (e.g. HC, PROJ, GHC)
--output, -o        Save breakdown to specific JSON file
--dry-run           Preview without creating tickets
--yes, -y           Skip confirmation prompts
--verbose, -v       Show story descriptions in terminal output
```

---

## Editing the Breakdown Before Pushing

The `plan` command saves a JSON file. Edit it freely before running `execute`:

```json
{
  "analysis": {
    "epics": [
      {
        "summary": "Thermal Validation Checks",
        "priority": "High",
        ...
      }
    ],
    "stories": [...]
  }
}
```

Common edits:
- Adjust story priorities
- Fix epic/story summaries to match your team's language
- Assign fix versions more precisely
- Add or remove labels
- Split an epic into two by duplicating and adjusting `epic_summary` references in stories

---

## Extending the TPM Knowledge Base

The AI's behavior is controlled by `prompts/tpm_framework.md`. To incorporate additional expert knowledge:

1. Run knowledge sessions with experienced TPMs in your org
2. Extract the framework rules from the session notes
3. Add rules to `prompts/tpm_framework.md`
4. No code changes needed — the prompt is read at runtime

---

## Running Tests

```bash
pip install -e ".[dev]"
pytest tests/ -v
```

Tests cover planner logic and doc ingestion without requiring API keys.

---

## Architecture

```
src/
├── ingest/          # Document → plain text (.docx, .pdf, .md, .txt)
├── analyzer/        # Plain text → structured JSON (Claude API)
├── planner/         # JSON → typed ProjectBreakdown (pure Python)
├── executor/        # ProjectBreakdown → Jira tickets (Jira REST API v3)
├── models/          # JiraTicket, ProjectBreakdown, Priority, IssueType
└── main.py          # CLI (click + rich)
prompts/
└── tpm_framework.md # Expert TPM rules injected into Claude's system prompt
examples/
└── sample_prd.md    # Sample PRD for testing
```

---

## Pre-requisites (for Jira project creation)

Before running `execute`, ensure:
1. **Jira project exists** — submit an IT request; you cannot self-serve a new project
2. **nSpect registration** — must be completed before PLC can be initiated
3. **Fix versions configured** — the tool will create them if you have permission, otherwise create manually first
4. **Workflow** — recommend Lepton workflow over default (has Verification + QA Readiness statuses)

---

## Contributing

This tool is designed to grow with TPM expert input. To contribute:
- Add TPM rules to `prompts/tpm_framework.md`
- Add tests in `tests/`
- Open a PR — CI runs automatically on push

---

*Built on expert knowledge from NVIDIA TPM team. Part of the AI Agent Skill initiative.*
