"""Command line: ``register build`` renders the site, and ``register
spec-check`` checks API answers against the published API descriptions."""

import argparse
import json
import logging
from pathlib import Path

import yaml

from . import load, specs
from .build import build

logger = logging.getLogger("register")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="register", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("build", help="render the site")
    run.add_argument("--root", type=Path, default=Path.cwd(), help="repository root")
    run.add_argument("--out", type=Path, default=Path("site"), help="output folder")
    run.add_argument(
        "--monitor", type=Path, help="checkout of the bibliofabric monitor-data branch"
    )
    run.add_argument("--ojb", type=Path, help="saved answer of /api/v1/public/data-issues")
    run.add_argument("--specs", type=Path, help="folder of stored spec-check runs")
    check = sub.add_parser("spec-check", help="check API answers against their descriptions")
    check.add_argument("--root", type=Path, default=Path.cwd(), help="repository root")
    check.add_argument("--out", type=Path, required=True, help="folder for the run file")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    if args.command == "spec-check":
        targets = yaml.safe_load((args.root / "seed" / "specs.yaml").read_text(encoding="utf-8"))
        result = specs.check(targets)
        args.out.mkdir(parents=True, exist_ok=True)
        path = args.out / f"{result['day']}.json"
        path.write_text(json.dumps(result, indent=1), encoding="utf-8")
        for api in result["apis"]:
            logger.info("%s: %s", api["provider"], specs.status(api))
        logger.info("wrote %s", path)
        return 0

    issues = build(
        root=args.root, out=args.out, monitor=args.monitor, ojb=args.ojb, spec_runs=args.specs
    )
    logger.info("built %d issues into %s", len(issues), args.out)
    if args.ojb is not None:
        data, _ = load.ojb_issues(args.ojb)
        for key in load.unclaimed_data_issues(data, issues):
            logger.warning("data issue %s has no issue file", key)
    return 0
