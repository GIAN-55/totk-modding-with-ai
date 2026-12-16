# PhysicsTool: physics parameters and map editing

## What it is

A GUI editor for TOTK physics data that also includes map editing
(MainField, shrines). Actively maintained. Executable on a prepared machine:
`%LOCALAPPDATA%/totk-modding-ai/physicstool/app/PhysicsTool-2.3.0-win-x64/PhysicsTool.exe`.

## What it is for

- Cloth/physics parameters of actors (physics mods).
- Placing and moving actors in scenes visually, an alternative or
  complement to Starlight.
- Collision generation/editing in some flows.

## Obtaining and installing

Release `2.3.0 win-x64` from github.com/KB0MB/PhysicsTool. Unzip into
`%LOCALAPPDATA%/totk-modding-ai/physicstool/app/`. No installer, no admin. User tutorials exist on gamebanana.

## Setup (per machine)

On first run the tool asks for the romfs dump location; point it at the
user's game dump. Nothing else.

## Use, for the AI

GUI-only for fine editing. The effective split:

- The AI pre-processes scene `.banc`/`.byml` files with TKVSC (they are
  data; batch coordinate placement is better scripted than hand-dragged).
- PhysicsTool is for visual verification and fine manual work by the
  human, not for the AI's batch edits.
- Verification: reload the scene in Eden (fast travel or title+save) and
  confirm the actor appears and behaves.

## Use, for the human

Standard GUI. Load the map or actor physics files, edit, save. The
upstream repo and gamebanana have usage tutorials if you want depth; for
typical sessions the AI prepares everything and you only adjust visually.

## Credits

- **PhysicsTool** by **KB0MB** (github.com/KB0MB/PhysicsTool), actively
  maintained.
