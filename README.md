# Metadata issue register

A public register of problems in the APIs and data of scholarly metadata
providers, such as OpenAlex, Crossref, DataCite, and DOAJ. Each issue says
what happens, why it matters, how it was found, and its current status, and
gives a report text that you can send to the provider.

The site: https://utsmok.github.io/metadata-issues/

## Where the issues come from

- `seed/items.csv`: API behavior documented in the
  [bibliofabric](https://github.com/utsmok/bibliofabric) client and coded
  with a fixed codebook (copied from the `oa-paper` study at commit
  `45aef68`; the items point to the bibliofabric notes at commit `0d71fb2`).
  Items coded as harmless stay out of the register.
- `issues/*.yaml`: issues written by hand. A file whose `id` is a codebook
  item id overrides the generated fields it sets. A file with its own `id`
  and an `item_ids` list replaces those items. A file with
  `data_issue_ids` takes its counts and examples from Open Journal Browser.
- The bibliofabric monitor (`monitor-data` branch of bibliofabric) sets the
  status of the items its nightly probes cover.
- Open Journal Browser (`/api/v1/public/data-issues`) counts the data
  issues.
- `seed/specs.yaml`: APIs that publish an OpenAPI description, with a few
  ordinary GET requests each. `register spec-check` sends them and checks
  the answers against the description with Schemathesis. The nightly
  workflow stores each run on the `spec-data` branch, and the build makes
  an issue for each API whose answers differed from its description.
- `seed/incidents.csv`: incidents Open Journal Browser hit in production,
  shown on the provider pages.
- `seed/providers.yaml`: provider ids and display names.

## Build the site

```bash
uv sync
git -C ../bibliofabric worktree add --detach /tmp/monitor-data origin/monitor-data
git worktree add --detach /tmp/spec-data origin/spec-data
curl -s https://journalbrowser.samuelmok.cc/api/v1/public/data-issues -o /tmp/ojb.json
uv run register build --monitor /tmp/monitor-data --specs /tmp/spec-data \
  --ojb /tmp/ojb.json --out site
```

The three options are optional. Without `--monitor` and `--ojb`, every
issue shows as documented. Without `--specs`, the build leaves out the
description issues. The build warns about each data issue that no issue
file names. To run the description check yourself, use
`uv run register spec-check --out /tmp/spec-data`. It sends about one
request per second.

The GitHub Actions workflow in `.github/workflows/pages.yml` runs the
description check and publishes the site every night, and rebuilds the site
from the stored checks on every push to `main`.

## Write an issue

Copy an existing file in `issues/` and change it. Write for a reader who
does not program: plain words, complete sentences, and the effect on the
reader's numbers. Set `ready_to_share: true` and `reviewed_on` only after a
person has checked the issue and its report text.

## Checks

```bash
uv run ruff check
uv run ruff format --check
uv run pytest
```

## Licence

The code is under the MIT licence. The text of the issues is under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
