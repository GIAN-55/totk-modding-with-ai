# MSBT Editor (AeonSake) — dialogue/text — DOES NOT START on this machine (2025-12)

Exe: `app/current/MSBT Editor.exe` (velopack launcher at `app/MSBT Editor.exe`).
Status: **the process dies silently at startup** (Electron, rc=0 with no
window or error; the velopack updater does run and relaunches the exe but it
dies). Undiagnosed — possible Electron/GPU issue in this environment.

## Alternative that DOES work: TKVSC

**TKVSC already reads/writes MSBT** (the bridge decodes it to YAML). For
text/dialogue mods the main channel is the bridge `tkvsc_read`/`tkvsc_write`
over the `.msbt` inside the `.pack.zs` files — verified in real use. The GUI
editor is a nice-to-have for comfortable human editing, not a requirement.

## If diagnosis is resumed

Try: `--no-sandbox`, `--disable-gpu`, `ELECTRON_ENABLE_LOGGING=1`, or the
installer version instead of portable. Upstream: msbt-editor.aeonsake.com
(GitLab, active).
