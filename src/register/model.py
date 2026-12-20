"""The issue record every page and the JSON export read."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Kind = Literal["api", "data"]
Status = Literal["confirmed", "not seen", "inconclusive", "documented"]

#: The text each status shows, in the order the index sorts them.
STATUS_TEXT: dict[str, str] = {
    "confirmed": "Confirmed",
    "inconclusive": "Check inconclusive",
    "not seen": "Not seen in the last check",
    "documented": "Documented, not checked automatically",
}


class Link(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str
    url: str


class Example(BaseModel):
    """One record that shows a data issue."""

    model_config = ConfigDict(extra="forbid")

    key: str
    title: str | None = None
    value: str | None = None
    kept: str | None = None
    note: str | None = None


class Event(BaseModel):
    """One check of the issue: a monitor run or a data count."""

    model_config = ConfigDict(extra="forbid")

    day: date
    status: Status
    source: str
    detail: str | None = None


class Issue(BaseModel):
    """One issue. Curated YAML files and the generated records share this
    shape; a curated file overrides the fields it sets."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9][a-z0-9._-]*$")
    title: str
    kind: Kind
    providers: list[str]
    category: str | None = None
    severity: str | None = None
    what_happens: str
    why_it_matters: str
    who_is_affected: str | None = None
    how_to_notice: str | None = None
    provider_documents: str | None = None
    standard: str | None = None
    handling: str | None = None
    reproduce: str | None = None
    evidence: list[Link] = []
    report_text: str | None = None
    upstream_report: str | None = None
    ready_to_share: bool = False
    reviewed_on: date | None = None
    item_ids: list[str] = []
    """Codebook items this issue covers; their monitor probes set the status."""
    data_issue_ids: list[str] = []
    """OJB data issue ids this issue covers; their counts set the status."""
    count: int | None = None
    examples: list[Example] = []
    findings: list[str] = []
    """What the last confirming check against a published API description
    found, one line per difference."""
    findings_on: date | None = None
    history: list[Event] = []

    @property
    def status(self) -> Status:
        return self.history[-1].status if self.history else "documented"

    @property
    def checked_on(self) -> date | None:
        return self.history[-1].day if self.history else None
