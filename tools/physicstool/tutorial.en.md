# PhysicsTool 2.3.0 — physics + maps (GUI launch VERIFIED)

Exe: `app/PhysicsTool-2.3.0-win-x64/PhysicsTool.exe` — starts OK (smoke test
2025-12). Actively maintained (KB0MB). Not just physics: includes TOTK map
editing (MainField/shrines) — alternative/complement to Starlight.

## What it's for

- Cloth/physics params of actors (physics mods).
- Map editing: place/move actors in scenes — useful for the chest pilot if
  GUI is preferred over direct .banc scripting.
- Collision generation/editing in some flows.

## Human use

GUI; requires pointing at the romfs dump on first run. Upstream docs in the
KB0MB/PhysicsTool repo (gamebanana has user tutorials).

## AI use

GUI-only for fine editing. The AI can pre-process the scene .banc/.byml with
TKVSC and use PhysicsTool for human visual verification. For batch
coordinate placement prefer direct scripting (.banc files are data; TKVSC
edits them) and reserve PhysicsTool for visual QA.

## Verification

Saved changes → reload scene in Eden (fast travel or title+save) → actor
appears/behaves correctly.

## Obtaining it

GitHub: KB0MB/PhysicsTool — release 2.3.0 win-x64.
