"""Render the register as a static site: an index, one page per issue and
per provider, an about page, and the issues as JSON."""

import csv
import json
import shutil
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

from jinja2 import Environment, PackageLoader, select_autoescape

from . import load, specs
from .model import STATUS_TEXT, Issue

PACKAGE = Path(__file__).parent


def _env() -> Environment:
    env = Environment(
        loader=PackageLoader("register"),
        autoescape=select_autoescape(),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["day"] = lambda value: f"{value:%B} {value.day}, {value.year}" if value else ""
    env.filters["number"] = lambda value: f"{value:,}"
    return env


def incidents(path: Path) -> dict[str, list[dict[str, str]]]:
    """Production incidents from the Open Journal Browser log, by the
    provider display name the log uses."""
    found: dict[str, list[dict[str, str]]] = defaultdict(list)
    with path.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            found[row["api"]].append(row)
    return found


def build(
    *,
    root: Path,
    out: Path,
    monitor: Path | None,
    ojb: Path | None,
    spec_runs: Path | None = None,
) -> list[Issue]:
    """Build the site from the repository at ``root`` into ``out``."""
    names = load.providers(root / "seed" / "providers.yaml")
    data, counted_on = load.ojb_issues(ojb)
    spec_records, spec_history = specs.spec_issues(spec_runs, names)
    issues = load.assemble(
        items=load.item_issues(root / "seed" / "items.csv", names) | spec_records,
        curated_files=load.curated(root / "issues"),
        history=load.monitor_history(monitor) | spec_history,
        data=data,
        counted_on=counted_on,
        names=names,
    )
    order = list(STATUS_TEXT)
    issues.sort(key=lambda i: (order.index(i.status), i.kind != "data", i.providers[0], i.id))
    by_provider: dict[str, list[Issue]] = defaultdict(list)
    for issue in issues:
        for provider in issue.providers:
            by_provider[provider].append(issue)
    logged = incidents(root / "seed" / "incidents.csv")

    env = _env()
    built = datetime.now(UTC)
    common = {
        "names": names,
        "built": built,
        "counted_on": counted_on,
        "status_text": STATUS_TEXT,
        "ojb_journal": load.OJB_JOURNAL,
    }
    if out.exists():
        shutil.rmtree(out)
    (out / "issues").mkdir(parents=True)
    (out / "providers").mkdir()
    shutil.copytree(PACKAGE / "static", out / "static")

    def write(path: str, template: str, prefix: str, **context) -> None:
        html = env.get_template(template).render(root=prefix, **common, **context)
        (out / path).write_text(html, encoding="utf-8")

    write(
        "index.html",
        "index.html",
        "",
        issues=issues,
        providers=sorted(by_provider, key=lambda p: names.get(p, p).casefold()),
    )
    write("about.html", "about.html", "", total=len(issues))
    for issue in issues:
        write(f"issues/{issue.id}.html", "issue.html", "../", issue=issue)
    for provider, listed in by_provider.items():
        write(
            f"providers/{provider}.html",
            "provider.html",
            "../",
            provider=provider,
            issues=listed,
            incidents=logged.get(names.get(provider, provider), []),
        )
    export = {
        "built": built.isoformat(),
        "issues": [{**issue.model_dump(mode="json"), "status": issue.status} for issue in issues],
    }
    (out / "issues.json").write_text(json.dumps(export, indent=1), encoding="utf-8")
    (out / ".nojekyll").write_text("")
    return issues
