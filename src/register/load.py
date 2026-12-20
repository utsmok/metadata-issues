"""Collect the issues from their sources: the curated YAML files, the coded
API behavior items, the monitor runs, and the Open Journal Browser
data issue counts."""

import csv
import json
from collections import defaultdict
from collections.abc import Iterable, Mapping
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml

from .model import Event, Example, Issue, Status
from .text import DETECTABILITY, DOCUMENTED, HANDLING, HARM, SUBTYPES

#: The bibliofabric commit the items were coded at (seed/README.md).
CODING_COMMIT = "0d71fb2"
QUIRKS_URL = "https://github.com/utsmok/bibliofabric/blob/{commit}/docs/{api}/upstream-quirks.md"
OJB_JOURNAL = "https://journalbrowser.samuelmok.cc/ut/journals/{key}"
"""Where an example journal's page is; the issue pages link each ISSN-L."""

_OUTCOMES: dict[str, Status] = {
    "reproduced": "confirmed",
    "not_reproduced": "not seen",
    "inconclusive": "inconclusive",
}


def providers(path: Path) -> dict[str, str]:
    """Provider ids to display names."""
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _doc_anchor(lines: str) -> str:
    start, _, end = lines.partition("-")
    return f"#L{start}-L{end}" if end else f"#L{start}" if start else ""


def _report(name: str, statement: str, why: str, reproduce: str | None, standard: str | None):
    parts = [f"Hello {name} team,", "", statement, "", why]
    if reproduce:
        parts += ["", f"How to see it: {reproduce}"]
    if standard:
        parts += ["", f"Relevant standard: {standard}."]
    parts += [
        "",
        "Could you fix this, or document it so that users of the API can handle it?",
        "",
        "Thank you.",
    ]
    return "\n".join(parts)


def item_issues(path: Path, names: Mapping[str, str]) -> dict[str, dict[str, Any]]:
    """One issue record per coded item that harms the user of the API.
    Items coded as harmless (``NONE``) describe correct behavior and stay out."""
    found: dict[str, dict[str, Any]] = {}
    with path.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["harm"] not in HARM:
                continue
            api, name = row["api"], names.get(row["api"], row["api"])
            severity, why = HARM[row["harm"]]
            standard = row["standard_ref"] if row["standard_ref"] not in ("", "none") else None
            route = row["route"].strip()
            reproduce = row["probe_recipe"].strip() or None
            url = QUIRKS_URL.format(commit=CODING_COMMIT, api=api) + _doc_anchor(row["doc_lines"])
            found[row["item_id"]] = {
                "id": row["item_id"],
                "title": row["statement"],
                "kind": "api",
                "providers": [api],
                "category": SUBTYPES.get(row["subtype"]),
                "severity": severity,
                "what_happens": row["statement"],
                "why_it_matters": why,
                "who_is_affected": f"Anyone who uses the {name} API"
                + (f" at {route}." if route else "."),
                "how_to_notice": DETECTABILITY.get(row["detectability"]),
                "provider_documents": DOCUMENTED.get(row["provider_documented"]),
                "standard": standard,
                "handling": HANDLING.get(row["client_handling"]),
                "reproduce": reproduce,
                "evidence": [{"label": f"bibliofabric notes on {name}", "url": url}],
                "report_text": _report(name, row["statement"], why, reproduce, standard),
                "item_ids": [row["item_id"]],
            }
    return found


def curated(directory: Path) -> list[dict[str, Any]]:
    """The hand-written issue files, in file name order."""
    return [
        yaml.safe_load(path.read_text(encoding="utf-8"))
        for path in sorted(directory.glob("*.yaml"))
    ]


def monitor_history(directory: Path | None) -> dict[str, list[Event]]:
    """Every targeted probe outcome per codebook item, oldest first, from a
    checkout of the bibliofabric monitor-data branch."""
    if directory is None:
        return {}
    index = json.loads((directory / "index.json").read_text(encoding="utf-8"))
    events: dict[str, list[Event]] = defaultdict(list)
    for run in sorted(index["runs"], key=lambda run: run["started_utc"]):
        results = directory / "runs" / run["run_id"] / "results.jsonl"
        if not results.is_file():
            continue
        day = datetime.fromisoformat(run["started_utc"]).date()
        for line in results.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            status = _OUTCOMES.get(row.get("raw_outcome", ""))
            if row.get("kind") != "targeted" or status is None:
                continue
            for item in row.get("item_ids") or []:
                events[item].append(
                    Event(day=day, status=status, source=f"Nightly API check ({row['probe']})")
                )
    return events


def combine(histories: Iterable[list[Event]]) -> list[Event]:
    """One history from the histories of several items: per day the most
    severe status wins, and only the days the status changed stay, plus
    the last check."""
    rank = {"confirmed": 0, "inconclusive": 1, "not seen": 2}
    per_day: dict[date, Event] = {}
    for history in histories:
        for event in history:
            kept = per_day.get(event.day)
            if kept is None or rank[event.status] < rank[kept.status]:
                per_day[event.day] = event
    ordered = [per_day[day] for day in sorted(per_day)]
    changes = [e for i, e in enumerate(ordered) if i == 0 or e.status != ordered[i - 1].status]
    if ordered and changes[-1] is not ordered[-1]:
        changes.append(ordered[-1])
    return changes


def _text(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, dict) and "value" in value:
        return f"{value['value']:,.0f} {value.get('currency') or ''}".strip()
    if isinstance(value, list):
        return ", ".join(t for t in (_text(v) for v in value) if t)
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)


def ojb_issues(path: Path | None) -> tuple[dict[str, dict[str, Any]], date | None]:
    """The Open Journal Browser data issue counts by id, and the day they
    were counted."""
    if path is None:
        return {}, None
    feed = json.loads(path.read_text(encoding="utf-8"))
    counted = feed.get("verified_at") or feed["generated_at"]
    return {issue["id"]: issue for issue in feed["issues"]}, datetime.fromisoformat(counted).date()


def data_examples(issue: Mapping[str, Any], names: Mapping[str, str]) -> list[Example]:
    """The examples of one OJB data issue, as text."""
    return [
        Example(
            key=example["key"],
            title=example.get("title"),
            value=_text(example.get("value")),
            kept="; ".join(
                f"{names.get(source, source)}: {_text(value)}"
                for source, value in (example.get("kept") or {}).items()
            )
            or None,
            note=example.get("note"),
        )
        for example in issue.get("examples", [])
    ]


def _example_line(example: Example) -> str:
    """One example as a line of a report: the record, its value, and the
    value of the other sources."""
    line = f"- {example.key}" + (f" ({example.title})" if example.title else "")
    if example.value:
        line += f": {example.value}"
    if example.kept:
        line += f"; other sources: {example.kept}"
    return line


def assemble(
    *,
    items: Mapping[str, dict[str, Any]],
    curated_files: list[dict[str, Any]],
    history: Mapping[str, list[Event]],
    data: Mapping[str, dict[str, Any]],
    counted_on: date | None,
    names: Mapping[str, str],
) -> list[Issue]:
    """Every issue: the curated files first, then the coded items no
    curated file covers. A curated file with an item's id overrides the
    generated fields it sets; one with other ids replaces the items it
    lists. Data issue counts attach to the curated files that name them."""
    records = {key: dict(value) for key, value in items.items()}
    for entry in curated_files:
        base = records.get(entry["id"], {})
        for item in entry.get("item_ids", []):
            if item != entry["id"]:
                records.pop(item, None)
        records[entry["id"]] = {**base, **entry}
    issues = []
    for record in records.values():
        issue = Issue.model_validate(record)
        events = combine(history.get(item, []) for item in issue.item_ids)
        counted = [data[key] for key in issue.data_issue_ids if key in data]
        if issue.data_issue_ids and counted_on is not None:
            issue.count = sum(entry["count"] for entry in counted)
            issue.examples = [e for entry in counted for e in data_examples(entry, names)][:10]
            if issue.report_text:
                issue.report_text = issue.report_text.replace(
                    "{examples}", "\n".join(_example_line(e) for e in issue.examples)
                )
            events.append(
                Event(
                    day=counted_on,
                    status="confirmed" if issue.count else "not seen",
                    source="Open Journal Browser data check",
                    detail=f"{issue.count:,} records",
                )
            )
        issue.history = events
        issues.append(issue)
    return issues


def unclaimed_data_issues(data: Mapping[str, dict[str, Any]], issues: Iterable[Issue]) -> list[str]:
    """Data issue ids that no curated file names; the build lists them so
    that each gets a written issue."""
    claimed = {key for issue in issues for key in issue.data_issue_ids}
    return sorted(key for key in data if key not in claimed)
