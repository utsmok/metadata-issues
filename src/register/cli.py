"""Command line: ``register build`` renders the site."""

import argparse
import logging
from pathlib import Path

from . import load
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
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    issues = build(root=args.root, out=args.out, monitor=args.monitor, ojb=args.ojb)
    logger.info("built %d issues into %s", len(issues), args.out)
    if args.ojb is not None:
        data, _ = load.ojb_issues(args.ojb)
        for key in load.unclaimed_data_issues(data, issues):
            logger.warning("data issue %s has no issue file", key)
    return 0
