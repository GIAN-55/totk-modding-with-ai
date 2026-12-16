# TOTK EventEditor: eventflow editing (.bfevfl)

## What it is

A visual editor for TOTK eventflows: the logic of events, cutscenes,
memories and quests, which in this game is editable DATA, not code.
Executable on a prepared machine:
`%LOCALAPPDATA%/totk-modding-ai/eventeditor/app/TOTK Event Editor/TOTK Event Editor.exe`.

## What it is for

- Memory/geoglyph triggers and similar: they are eventflows, candidates
  for pure romfs modding without touching exefs.
- Custom NPC/quest logic: dialogue flow, event branching.
- Understanding how a vanilla event works before modifying it (the
  restite.org web viewer is also useful for that).

## Obtaining and installing

Download the release bundle from github.com/cargocult-mods/totk-event-editor
(active fork; the original upstream is linked in docs/COMMUNITY_TOOLS.md).
Unzip into `%LOCALAPPDATA%/totk-modding-ai/eventeditor/app/`. No installer, no admin.

## Setup (per machine)

Nothing beyond unzipping. First run needs no special configuration. Keep
the game romfs dump handy as reference material; the editor does not
require it but working without vanilla reference is blind.

## Use, for the AI

- No documented CLI; fine graph editing is GUI/manual.
- What the AI can do headless: read the format (BYML-like; TKVSC
  potentially decodes it), prepare files, perform simple structured edits
  through TKVSC if the format is supported, and leave the fine graph work
  to the human.
- The bundle includes the tool's python source, which handles TOTK zstd
  natively (`totk_zs.py`); reusable for headless scripting of the bfevfl
  format without the GUI.
- Verification: reopen the file in the editor after editing, then load
  the scene in Eden and trigger the event.

## Use, for the human

Standard GUI: open the `.bfevfl` (decompress `.zs` first if the build you
have does not do it), edit the node graph, save. Eventflows live in the
romfs under `Event/`. Graph auto-layout is still limited upstream; expect
some manual node arranging.

## Credits

- **TOTK Event Editor**, original authors and the active maintenance fork
  by **cargocult-mods** (github.com/cargocult-mods/totk-event-editor).
- restite.org for the online eventflow viewer used as reference.
