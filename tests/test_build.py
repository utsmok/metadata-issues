"""The register's assembly rules: which coded items become issues, how
curated files override or replace them, how check results set the status,
and that the site renders."""

import json
from datetime import date
from pathlib import Path

from register import load, specs
from register.build import build
from register.model import Event, Status

ROOT = Path(__file__).parent.parent
NAMES = load.providers(ROOT / "seed" / "providers.yaml")


def _item(item_id: str, harm: str = "H1") -> dict[str, str]:
    return {
        "item_id": item_id,
        "api": "datacite",
        "doc_lines": "15-20",
        "statement": f"Statement of {item_id}.",
        "route": "/dois",
        "mechanism": "M1",
        "subtype": "repeat",
        "trigger": "TR_LARGE",
        "detectability": "D1",
        "protocol_native": "no",
        "harm": harm,
        "standard_ref": "none",
        "provider_documented": "partial",
        "client_handling": "guarded",
        "probe_id": "",
        "t0_status": "not_probed",
        "coder": "test",
        "probe_recipe": "GET /dois?page[number]=11",
        "notes": "",
    }


def _items(tmp_path: Path, rows: list[dict[str, str]]) -> Path:
    path = tmp_path / "items.csv"
    header = list(rows[0])
    lines = [",".join(header)] + [",".join(row[key] for key in header) for row in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_harmless_items_stay_out_and_others_read_plainly(tmp_path):
    items = load.item_issues(
        _items(tmp_path, [_item("datacite-01"), _item("datacite-02", "NONE")]), NAMES
    )
    assert list(items) == ["datacite-01"]
    record = items["datacite-01"]
    assert record["severity"] == "Wrong data"
    assert record["who_is_affected"] == "Anyone who uses the DataCite API at /dois."
    assert record["evidence"][0]["url"].endswith("/docs/datacite/upstream-quirks.md#L15-L20")
    assert "Hello DataCite team," in record["report_text"]


def test_curated_files_override_or_replace_items():
    items = {
        "a-01": {
            "id": "a-01",
            "title": "A",
            "kind": "api",
            "providers": ["datacite"],
            "what_happens": "x",
            "why_it_matters": "y",
            "item_ids": ["a-01"],
        },
        "a-02": {
            "id": "a-02",
            "title": "B",
            "kind": "api",
            "providers": ["datacite"],
            "what_happens": "x",
            "why_it_matters": "y",
            "item_ids": ["a-02"],
        },
    }
    curated = [
        {"id": "a-01", "title": "Plain title"},
        {
            "id": "case",
            "title": "Case",
            "kind": "api",
            "providers": ["datacite"],
            "what_happens": "x",
            "why_it_matters": "y",
            "item_ids": ["a-02"],
        },
    ]
    issues = load.assemble(
        items=items, curated_files=curated, history={}, data={}, counted_on=None, names=NAMES
    )
    assert {i.id: i.title for i in issues} == {"a-01": "Plain title", "case": "Case"}


def test_history_keeps_changes_and_the_last_check():
    def at(day: int, status: Status) -> Event:
        return Event(day=date(2026, 12, day), status=status, source="probe")

    history = load.combine(
        [
            [at(1, "not seen"), at(2, "not seen"), at(3, "not seen")],
            [at(2, "confirmed"), at(3, "not seen")],
        ]
    )
    assert [(e.day.day, e.status) for e in history] == [
        (1, "not seen"),
        (2, "confirmed"),
        (3, "not seen"),
    ]


def test_data_counts_set_the_status_and_fill_the_report():
    curated = [
        {
            "id": "issn-country",
            "title": "T",
            "kind": "data",
            "providers": ["issn"],
            "what_happens": "x",
            "why_it_matters": "y",
            "data_issue_ids": ["journal-country-issn-rejected"],
            "report_text": "Examples:\n{examples}",
        }
    ]
    data = {
        "journal-country-issn-rejected": {
            "count": 2,
            "examples": [
                {
                    "key": "0001-6764",
                    "title": "Acta",
                    "value": "II",
                    "kept": {"openalex": "AR"},
                    "note": "II is not an ISO 3166-1 country code.",
                }
            ],
        }
    }
    [issue] = load.assemble(
        items={},
        curated_files=curated,
        history={},
        data=data,
        counted_on=date(2026, 12, 20),
        names=NAMES,
    )
    assert (issue.status, issue.count) == ("confirmed", 2)
    assert issue.report_text == "Examples:\n- 0001-6764 (Acta): II; other sources: OpenAlex: AR"


def test_the_site_builds_from_the_repository(tmp_path):
    feed = tmp_path / "ojb.json"
    feed.write_text(json.dumps({"generated_at": "2026-12-20T00:00:00+00:00", "issues": []}))
    issues = build(root=ROOT, out=tmp_path / "site", monitor=None, ojb=feed)
    site = tmp_path / "site"
    assert (site / "index.html").is_file() and (site / "about.html").is_file()
    assert all((site / "issues" / f"{issue.id}.html").is_file() for issue in issues)
    exported = json.loads((site / "issues.json").read_text())
    assert len(exported["issues"]) == len(issues)


def _api(provider: str, failures: list[str], *, invalid: str | None = None) -> dict:
    request = {"path": "/works", "url": "https://api.example.org/works", "status": 200}
    return {
        "provider": provider,
        "spec": "https://api.example.org/openapi.json",
        "description_error": invalid,
        "description_invalid": invalid is not None,
        "requests": [] if invalid else [request | {"failures": failures, "error": None}],
    }


def test_description_checks_become_issues_once_confirmed(tmp_path):
    runs = {
        "2026-12-19": [
            _api("crossref", ["Response violates schema: 13 is not of type string"]),
            _api("openalex", []),
            _api("dryad", [], invalid="The description is not valid OpenAPI."),
        ],
        "2026-12-20": [_api("crossref", []), _api("openalex", [])],
    }
    for day, apis in runs.items():
        (tmp_path / f"{day}.json").write_text(json.dumps({"day": day, "apis": apis}))
    records, history = specs.spec_issues(tmp_path, NAMES)

    assert sorted(records) == ["crossref-api-description", "dryad-api-description"]
    crossref = records["crossref-api-description"]
    assert crossref["findings"] == [
        "GET https://api.example.org/works: Response violates schema: 13 is not of type string"
    ]
    assert crossref["findings_on"] == date(2026, 12, 19)
    assert [e.status for e in history["crossref-api-description"]] == ["confirmed", "not seen"]
    assert records["dryad-api-description"]["title"].endswith("is not valid")
