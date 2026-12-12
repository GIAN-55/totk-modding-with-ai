# tools/ — installed modding tools (Project 1)

Each subdirectory has its tutorial: `tutorial.md` (Spanish) and
`tutorial.en.md` (English) — human usage, AI usage, verification and
limitations. Read before use.

| Dir | Tool | Status 2026-12-12 |
|---|---|---|
| `tkvsc-bridge/` | the VS Code bridge extension itself + exefs helper (our code) | active |
| `subsdk/` | exlaunch + devkitPro — C++ mod toolchain | **VERIFIED end-to-end in Eden** |
| `starlight/` | map/terrain/collision editor | **BUILT from GPL source** — rootDir/Starlight.exe |
| `eventeditor/` | TOTK EventEditor — .bfevfl eventflows | GUI verified |
| `physicstool/` | PhysicsTool — physics + maps | GUI verified |
| `msbt-editor/` | MSBT Editor — dialogue | does NOT start here; use TKVSC |
| `MeshCodec/` | .bfres.mc decode | decode verified; NO encoder exists anywhere |
| `McSharp/` | C# .mc experiment | DO NOT USE — reference only |
| `gdb/` | Eden GDB stub client + nso_text 1.2.1 | verified in RE sessions |
| `eden-test/` | isolated portable Eden runtime: benchmark, execution modes, DSU input | M0+M0.5 completed — logic/visual modes and end-to-end input verified |
| `ghidra_12.2_PUBLIC/` | NSO RE | occasional — prefer the symbols CSV |

References without installation: `docs/reference/exking_symbols.csv` (137k
1.2.1 symbols), objmap-totk (web), restite.org (eventflows, web),
EPD zeldamods wiki (engine, web).

External toolchain: devkitPro lives in `C:\msys64\opt\devkitpro` (not here,
due to size); MSVC 14.51 + portable Windows SDK for native Windows builds.

## Note on binaries and downloads

Large third-party binaries are NOT in version control (they are
re-downloadable). Each tutorial has an "obtaining it" section with the
upstream source. What IS in version control: our own scripts, shims,
configs, patches and documentation.

## Eden automation direction (Project 2)

`eden-test/` isolates the runtime and now also provides the verified M0.5
foundation: logic mode (`--null-render` + hidden windows), visual mode
(managed small window, zero focus theft) and full Switch input injection
through a pure-Python DSU/cemuhook server — no fork, no AutoHotkey, no
window focus needed. Next is M1: reactive bootstrap sequences
(title→save→gameplay) plus the subsdk in-game agent for memory/oracle.
