"""Check the answers of APIs against the OpenAPI description each provider
publishes.

``register spec-check`` loads each description, sends a few ordinary GET
requests one at a time, and stores what Schemathesis finds as one JSON file
per run. The build reads the stored runs and makes one issue per API whose
answers differed from its description at least once.
"""

import json
import time
import urllib.error
import urllib.request
from collections import defaultdict
from collections.abc import Mapping
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import schemathesis
import yaml
from openapi_spec_validator import validate
from schemathesis import checks

from .model import Event, Status

USER_AGENT = (
    "metadata-issues/1.0 (+https://utsmok.github.io/metadata-issues/; mailto:s.mok@utwente.nl)"
)
PAUSE = 1.1
"""Seconds between two requests; every target is a different host, so this
keeps the whole run at about one request per second."""
TIMEOUT = 30
SOURCE = "Nightly check against the published API description"


def _message(exc: BaseException) -> str:
    lines = [line.strip() for line in str(exc).strip().splitlines() if line.strip()]
    return " ".join(lines[:4])[:400] or type(exc).__name__


def _failures(exc: BaseException) -> list[str]:
    """One line per failure Schemathesis reports: what is wrong and, for a
    schema violation, where in the answer."""
    found = []
    for failure in getattr(exc, "exceptions", [exc]):
        title = getattr(failure, "title", None)
        detail = getattr(failure, "validation_message", None)
        if title is None or detail is None:
            text = getattr(failure, "message", None)
            body = (
                " ".join(line.strip() for line in text.splitlines() if line.strip()) if text else ""
            )
            found.append(f"{title}. {body}" if title and body else _message(failure))
            continue
        where = "/".join(str(part) for part in getattr(failure, "instance_path", []))
        found.append(f"{title}: {detail}" + (f" (at /{where})" if where else ""))
    return found


def _unreadable(url: str) -> tuple[str, bool]:
    """Why a description did not load, and whether the fault is the
    description itself (True) rather than the network or the server."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:
            document = yaml.safe_load(answer.read())
    except urllib.error.HTTPError as exc:
        return f"The description answers HTTP {exc.code}.", exc.code < 500
    except (OSError, TimeoutError) as exc:
        return _message(exc), False
    except yaml.YAMLError as exc:
        return f"The description is not valid JSON or YAML. {_message(exc)}", True
    try:
        validate(document)
    except Exception as exc:  # the validator raises its own error classes
        return f"The description is not valid OpenAPI. {_message(exc)}", True
    return "Schemathesis could not read the description.", False


def _request(schema: Any, target: Mapping[str, Any], request: Mapping[str, Any]) -> dict:
    path = request["path"]
    result: dict[str, Any] = {"path": path, "url": None, "status": None, "failures": []}
    result["error"] = None
    try:
        operation = schema[path]["GET"]
    except KeyError:
        result["failures"].append(f"The description has no GET {path}.")
        return result
    case = operation.Case(
        path_parameters=request.get("path_parameters"), query=request.get("query")
    )
    try:
        response = case.call(
            base_url=target.get("base_url"), headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT
        )
    except Exception as exc:  # network errors come in several library classes
        result["error"] = _message(exc)
        return result
    result["url"] = response.request.url
    result["status"] = response.status_code
    if response.status_code == 429 or response.status_code >= 500:
        result["error"] = f"The API answered HTTP {response.status_code}."
        return result
    for check in (
        checks.status_code_conformance,
        checks.content_type_conformance,
        checks.response_schema_conformance,
    ):
        try:
            case.validate_response(response, checks=[check])
        except Exception as exc:  # Schemathesis raises one class per kind of failure
            result["failures"].extend(_failures(exc))
    return result


def check(targets: list[dict[str, Any]]) -> dict[str, Any]:
    """One run over every target."""
    apis = []
    for target in targets:
        entry: dict[str, Any] = {
            "provider": target["provider"],
            "spec": target["spec"],
            "description_error": None,
            "description_invalid": False,
            "requests": [],
        }
        try:
            schema = schemathesis.openapi.from_url(target["spec"], wait_for_schema=TIMEOUT)
        except Exception as exc:  # loader errors come in several classes
            message, invalid = _unreadable(target["spec"])
            entry["description_error"] = message if invalid else f"{message} {_message(exc)}"
            entry["description_invalid"] = invalid
            schema = None
        if schema is not None:
            for request in target["requests"]:
                entry["requests"].append(_request(schema, target, request))
                time.sleep(PAUSE)
        apis.append(entry)
    return {
        "day": datetime.now(UTC).date().isoformat(),
        "schemathesis": schemathesis.__version__,
        "apis": apis,
    }


def status(api: Mapping[str, Any]) -> Status:
    """The outcome of one API in one run."""
    if api["description_error"]:
        return "confirmed" if api["description_invalid"] else "inconclusive"
    if any(request["failures"] for request in api["requests"]):
        return "confirmed"
    if any(request["error"] for request in api["requests"]):
        return "inconclusive"
    return "not seen"


def _findings(api: Mapping[str, Any]) -> list[str]:
    if api["description_error"]:
        return [api["description_error"]]
    return [
        f"GET {request['url'] or request['path']}: {failure}"
        for request in api["requests"]
        for failure in request["failures"]
    ]


def _record(key: str, api: Mapping[str, Any], day: date, name: str) -> dict[str, Any]:
    spec = api["spec"]
    findings = _findings(api)
    listed = "\n".join(f"- {finding}" for finding in findings)
    record: dict[str, Any] = {
        "id": key,
        "kind": "api",
        "providers": [api["provider"]],
        "severity": "Extra work",
        "who_is_affected": "Developers who generate client code from the description or check "
        "answers against it, and anyone who reads the description to learn what the API sends.",
        "how_to_notice": "Check a few answers against the published description, for example "
        "with Schemathesis.",
        "evidence": [{"label": f"The OpenAPI description of the {name} API", "url": spec}],
        "item_ids": [key],
        "findings": findings,
        "findings_on": day,
    }
    if api["description_error"]:
        return record | {
            "title": f"The published description of the {name} API is not valid",
            "what_happens": f"{name} publishes an OpenAPI description of its API, a file that "
            "lists the routes, the parameters, and the shape of each answer. The file does not "
            "pass OpenAPI validation.",
            "why_it_matters": "Tools that generate client code or check answers from the "
            "description stop at the first error, so they cannot use the description at all.",
            "report_text": f"Hello {name} team,\n\nThe OpenAPI description you publish at {spec} "
            f"does not pass OpenAPI validation. A check on {day:%B} {day.day}, {day.year} "
            f"found:\n\n{listed}\n\nCould you correct the description?\n\nThank you.",
        }
    return record | {
        "title": f"Answers of the {name} API differ from its published description",
        "what_happens": f"{name} publishes an OpenAPI description of its API, a file that "
        "lists the routes, the parameters, and the shape of each answer. A nightly check sends "
        "a few ordinary requests and compares the answers with the description. Some answers "
        "differ from it.",
        "why_it_matters": "Client code generated from the description rejects answers that "
        "differ from it, or reads their fields wrongly. People who read the description to "
        "write their own code expect an answer that the API does not send.",
        "reproduce": "\n".join(
            f"GET {request['url']}" for request in api["requests"] if request["failures"]
        )
        or None,
        "report_text": f"Hello {name} team,\n\nSome answers of your API differ from the OpenAPI "
        f"description you publish at {spec}. A check on {day:%B} {day.day}, {day.year} "
        f"found:\n\n{listed}\n\nCould you update the description or the API so that they "
        "match?\n\nThank you.",
    }


def spec_issues(
    directory: Path | None, names: Mapping[str, str]
) -> tuple[dict[str, dict[str, Any]], dict[str, list[Event]]]:
    """Issue records and check histories from a folder of stored runs. An
    API gets an issue once a run confirmed a difference; the record shows
    the differences of the last such run."""
    if directory is None:
        return {}, {}
    history: dict[str, list[Event]] = defaultdict(list)
    found: dict[str, tuple[Mapping[str, Any], date]] = {}
    for path in sorted(directory.glob("*.json")):
        run = json.loads(path.read_text(encoding="utf-8"))
        day = date.fromisoformat(run["day"])
        for api in run["apis"]:
            key = f"{api['provider']}-api-description"
            outcome = status(api)
            history[key].append(Event(day=day, status=outcome, source=SOURCE))
            if outcome == "confirmed":
                found[key] = (api, day)
    records = {
        key: _record(key, api, day, names.get(api["provider"], api["provider"]))
        for key, (api, day) in found.items()
    }
    return records, {key: history[key] for key in records}
