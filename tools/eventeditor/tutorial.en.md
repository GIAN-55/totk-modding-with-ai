# TOTK EventEditor v1.3.4 — .bfevfl eventflows (GUI launch VERIFIED)

Visual eventflow editor: the logic of events/cutscenes/memories/quests in
the game is editable DATA, not code. Exe:
`app/TOTK Event Editor/TOTK Event Editor.exe` — starts and stays alive
(smoke test 2025-12). Active fork by cargocult-mods.

## What it's for in our mods

- Geoglyphs/memories: memory triggers are eventflows — candidate for pure
  romfs modding without touching exefs.
- Custom NPCs/quests: dialogue + event logic.
- restite.org lets you visualize eventflows online to understand them
  before editing.

## Human use

Standard GUI: open the `.bfevfl` (or `.bfevfl.zs` — decompress first if the
tool doesn't), edit the node graph, save. Eventflows live in the romfs under
`Event/`. Requires the romfs dump for reference.

## AI/automation use

- No documented CLI — editing is GUI/manual. The AI can: read the format
  (BYML-like, TKVSC potentially decodes it), prepare the file, and leave
  fine graph editing to the human; or automate simple edits via TKVSC if
  the format is supported.
- Verification: reopen the file in the editor after editing + load the scene
  in Eden and trigger the event.

AI note: the bundle includes the python source code (handles TOTK zstd
natively — totk_zs.py) — potentially reusable for headless scripting of the
bfevfl format without the GUI.

## Limitations

- Graph Auto Layout in development.
- Does not edit MSBT (dialogue) — use MSBT Editor or TKVSC for that.

## Obtaining it

GitHub: cargocult-mods/totk-event-editor (or the upstream links in
docs/COMMUNITY_TOOLS.md).
