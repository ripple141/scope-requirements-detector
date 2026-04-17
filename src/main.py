"""
jira-ai-pm: AI-powered Jira ticket generator from PRD documents.

Usage:
  jira-ai-pm plan <document>              # Phase 1: generate & review breakdown
  jira-ai-pm execute <breakdown.json>     # Phase 2: push approved breakdown to Jira
  jira-ai-pm run <document>              # Plan then optionally execute in one flow
"""
from __future__ import annotations
import json
import os
import sys
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich import box
from rich.prompt import Confirm
from rich.text import Text

from src.ingest import read_document
from src.analyzer import analyze_document
from src.planner import build_breakdown
from src.executor import JiraClient
from src.models import ProjectBreakdown, IssueType, Priority

console = Console()

PRIORITY_COLORS = {
    Priority.HIGHEST: "red",
    Priority.HIGH: "orange3",
    Priority.MEDIUM: "yellow",
    Priority.LOW: "cyan",
    Priority.LOWEST: "blue",
}


@click.group()
def cli():
    """AI-powered Jira ticket generator for Technical Program Managers."""
    pass


@cli.command()
@click.argument("document", type=click.Path(exists=True))
@click.option("--project-key", "-k", help="Jira project key (e.g. HC, PROJ)")
@click.option("--output", "-o", type=click.Path(), help="Save breakdown JSON to file")
@click.option("--verbose", "-v", is_flag=True, help="Show story descriptions")
def plan(document: str, project_key: str | None, output: str | None, verbose: bool):
    """Phase 1: Analyze a PRD and generate a structured Jira ticket breakdown."""
    _check_env(["ANTHROPIC_API_KEY"])

    console.print(f"\n[bold cyan]Reading document:[/] {document}")
    doc_text = read_document(document)
    console.print(f"[dim]  {len(doc_text):,} characters extracted[/]")

    with console.status("[bold green]Analyzing document with Claude...[/]"):
        analysis = analyze_document(doc_text, project_key=project_key)

    breakdown = build_breakdown(analysis)
    _render_breakdown(breakdown, verbose=verbose)

    if output:
        _save_breakdown(breakdown, analysis, output)
        console.print(f"\n[green]Breakdown saved to:[/] {output}")
    else:
        default_path = Path(document).stem + "_breakdown.json"
        if Confirm.ask(f"\nSave breakdown to [cyan]{default_path}[/]?", default=True):
            _save_breakdown(breakdown, analysis, default_path)
            console.print(f"[green]Saved to:[/] {default_path}")


@cli.command()
@click.argument("breakdown_file", type=click.Path(exists=True))
@click.option("--dry-run", is_flag=True, help="Preview without creating tickets")
@click.option("--yes", "-y", is_flag=True, help="Skip confirmation prompt")
def execute(breakdown_file: str, dry_run: bool, yes: bool):
    """Phase 2: Push an approved breakdown JSON to Jira."""
    _check_env(["ANTHROPIC_API_KEY", "JIRA_BASE_URL", "JIRA_EMAIL", "JIRA_API_TOKEN"])

    with open(breakdown_file) as f:
        data = json.load(f)

    breakdown = build_breakdown(data["analysis"])
    _render_breakdown(breakdown)

    if dry_run:
        console.print("\n[yellow]DRY RUN — no tickets will be created[/]")
        client = JiraClient()
        client.push_breakdown(breakdown, dry_run=True)
        return

    if breakdown.preflight_blockers:
        console.print("\n[bold red]PREFLIGHT BLOCKERS — resolve before creating tickets:[/]")
        for b in breakdown.preflight_blockers:
            console.print(f"  [red]✗[/] {b}")
        if not yes:
            if not Confirm.ask("\nProceed anyway?", default=False):
                console.print("[yellow]Aborted.[/]")
                sys.exit(0)

    if not yes:
        if not Confirm.ask(
            f"\nCreate [bold]{breakdown.total_tickets()}[/] tickets in project [cyan]{breakdown.project_key}[/]?",
            default=False,
        ):
            console.print("[yellow]Aborted.[/]")
            sys.exit(0)

    client = JiraClient()

    with console.status("[bold green]Creating tickets in Jira...[/]") as status:
        created = client.push_breakdown(breakdown)

    console.print(f"\n[bold green]✓ Done![/]")
    console.print(f"  Epics created:  [cyan]{len(created['epics'])}[/] — {', '.join(created['epics'][:5])}")
    console.print(f"  Stories created: [cyan]{len(created['stories'])}[/] — {', '.join(created['stories'][:5])}")

    jira_url = os.environ["JIRA_BASE_URL"].rstrip("/")
    console.print(f"\n[link={jira_url}/issues/?jql=project={breakdown.project_key}]View in Jira →[/link]")


@cli.command()
@click.argument("document", type=click.Path(exists=True))
@click.option("--project-key", "-k", help="Jira project key")
@click.option("--dry-run", is_flag=True)
@click.option("--yes", "-y", is_flag=True)
def run(document: str, project_key: str | None, dry_run: bool, yes: bool):
    """Plan and optionally execute in one flow."""
    _check_env(["ANTHROPIC_API_KEY"])

    console.print(f"\n[bold cyan]Reading document:[/] {document}")
    doc_text = read_document(document)

    with console.status("[bold green]Analyzing with Claude...[/]"):
        analysis = analyze_document(doc_text, project_key=project_key)

    breakdown = build_breakdown(analysis)
    _render_breakdown(breakdown, verbose=False)

    if breakdown.preflight_blockers:
        console.print("\n[bold red]PREFLIGHT BLOCKERS:[/]")
        for b in breakdown.preflight_blockers:
            console.print(f"  [red]✗[/] {b}")

    if not yes:
        if not Confirm.ask(
            f"\nCreate [bold]{breakdown.total_tickets()}[/] tickets in [cyan]{breakdown.project_key}[/]?",
            default=False,
        ):
            breakdown_file = Path(document).stem + "_breakdown.json"
            _save_breakdown(breakdown, analysis, breakdown_file)
            console.print(f"[yellow]Breakdown saved for later review:[/] {breakdown_file}")
            console.print(f"Run [cyan]jira-ai-pm execute {breakdown_file}[/] when ready.")
            return

    _check_env(["JIRA_BASE_URL", "JIRA_EMAIL", "JIRA_API_TOKEN"])
    client = JiraClient()

    with console.status("[bold green]Creating tickets...[/]"):
        created = client.push_breakdown(breakdown, dry_run=dry_run)

    if not dry_run:
        console.print(f"\n[bold green]✓ {breakdown.total_tickets()} tickets created[/]")
        console.print(f"  Epics: {', '.join(created['epics'])}")


def _render_breakdown(breakdown: ProjectBreakdown, verbose: bool = False):
    """Pretty-print the full breakdown to terminal."""
    console.print()
    console.print(Panel(
        f"[bold]{breakdown.project_name}[/]\n"
        f"[dim]Project Key:[/] [cyan]{breakdown.project_key}[/]   "
        f"[dim]Fix Versions:[/] {', '.join(breakdown.fix_versions) or 'none'}\n\n"
        f"{breakdown.metadata.get('summary', '')}",
        title="[bold]Project Scope[/]",
        border_style="cyan",
    ))

    if breakdown.preflight_blockers:
        console.print("\n[bold red]⚠ Preflight Blockers[/]")
        for b in breakdown.preflight_blockers:
            console.print(f"  [red]✗[/] {b}")

    if breakdown.preflight_warnings:
        console.print("\n[yellow]⚠ Warnings[/]")
        for w in breakdown.preflight_warnings:
            console.print(f"  [yellow]![/] {w}")

    console.print(f"\n[bold]Epics[/] ({len(breakdown.epics)})")
    for epic in breakdown.epics:
        color = PRIORITY_COLORS.get(epic.priority, "white")
        stories = breakdown.stories_for_epic(epic.summary)
        console.print(
            f"  [bold {color}]■[/] [bold]{epic.summary}[/] "
            f"[dim]({len(stories)} stories | {epic.priority.value})[/]"
        )
        if verbose:
            console.print(f"    [dim]{epic.description}[/]")
        for story in stories:
            s_color = PRIORITY_COLORS.get(story.priority, "white")
            fv = f" [dim][{story.fix_version}][/]" if story.fix_version else ""
            console.print(
                f"    [dim]└─[/] [{s_color}]{story.summary}[/{s_color}]{fv}"
            )
            if verbose:
                console.print(f"       [dim]{story.description[:120]}...[/]")

    # Stories without epics
    orphans = [s for s in breakdown.stories if not any(
        s.parent_key and s.parent_key.lower() == e.summary.lower()
        for e in breakdown.epics
    )]
    if orphans:
        console.print(f"\n[yellow]Unmatched Stories[/] ({len(orphans)}) — will need manual epic assignment")
        for s in orphans:
            console.print(f"  [yellow]?[/] {s.summary}")

    console.print(
        f"\n[bold]Total:[/] {len(breakdown.epics)} epics, "
        f"{len(breakdown.stories)} stories [dim]({breakdown.total_tickets()} tickets)[/]"
    )

    if breakdown.metadata.get("assumptions"):
        console.print("\n[dim]Assumptions made during analysis:[/]")
        for a in breakdown.metadata["assumptions"]:
            console.print(f"  [dim]• {a}[/]")


def _save_breakdown(breakdown: ProjectBreakdown, analysis: dict, path: str):
    data = {
        "analysis": analysis,
        "stats": {
            "epics": len(breakdown.epics),
            "stories": len(breakdown.stories),
            "total": breakdown.total_tickets(),
        },
    }
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def _check_env(required: list[str]):
    missing = [k for k in required if not os.environ.get(k)]
    if missing:
        console.print(f"[bold red]Missing environment variables:[/] {', '.join(missing)}")
        console.print("Copy [cyan].env.example[/] to [cyan].env[/] and fill in values.")
        sys.exit(1)


if __name__ == "__main__":
    cli()
