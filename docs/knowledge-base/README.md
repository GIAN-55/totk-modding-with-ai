# Public knowledge base

This directory distributes the agent knowledge base as a zip bundle instead
of loose tracked files.

Tracked files:

- `knowledge_bundle.public.zip`: curated portable knowledge subset.
- `README.md`: this guide.

## Install or materialize

The repository setup normally materializes the bundle automatically:

```bash
python SETUP/setup_repo_env.py
```

To run the step manually:

```bash
python docs/knowledge-base/scripts/knowledge_bootstrap.py docs/knowledge-base/knowledge_bundle.public.zip
```

The extracted loose tree appears under `docs/knowledge-base/` and is ignored
by git. Start at `docs/knowledge-base/index.json` after extraction.

## Content boundary

The public bundle contains curated markdown knowledge, capability metadata
and small JSON tables. Bulk datasheet CSV exports are not included. Use the
reference spreadsheet in `docs/game-data/` when exact bulk rows are needed,
or export the spreadsheet locally with `docs/knowledge-base/scripts/export_datasheet.js`.

Some markdown files mention dataset CSV paths. In this public branch those
paths describe optional local exports, not files shipped in the zip.

## Regenerate or inspect

After materializing the bundle, the packaging utilities in `docs/knowledge-base/scripts/`
can inspect or rebuild compatible bundles. Do not commit extracted loose
knowledge files to this branch unless the distribution design is changed
explicitly.

## Trust rules

Knowledge is not proof. Markdown topic files carry trust metadata, and exact
values that affect edits must still be checked against the game dump or the
reference data. A knowledge fact is never a substitute for in-game evidence.
