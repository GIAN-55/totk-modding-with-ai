# TOTK Modding with AI — agent-driven modding environment for Tears of the Kingdom

**Windows x64 only.**

A toolkit and methodology for modding *Zelda: Tears of the Kingdom* with an
AI agent (working in VS Code) doing the heavy lifting: reading and writing
game files through structured operations, compiling code-injection mods,
verifying results in the emulator, and iterating — while you just confirm,
validate and request changes.

Built for agents like **Devin (SWE 2.1)** — the $20/month plan with unlimited
usage is enough; no expensive frontier models required. Any MCP-capable
agent can use the bridge, though.

## Start here

**You don't operate this system — the AI operates it for you.** The journey:

1. **Read `projects/USER_GUIDE.md`** (or `GUIA_USUARIO.md` in Spanish). It
   is the user guide: how to ask the AI for things in plain language and
   the four interaction modes. No commands or tools to learn.
2. **Ask the AI to set up the environment.** It installs and configures
   the tools and the automated emulator test environment — where it will
   test mods without bothering you — and verifies everything works. You
   just confirm paths and permissions.
3. **Request mods.** The AI knows how to use the complete project — game
   file editing, C++ mods, autonomous emulator testing, debugging —
   because every tool has its technical manual written for it in `tools/`.

The technical documents in this README and in `tools/` are written for the
AI, not for you. Your interface with the system is the conversation.

## What's inside

- **`tools/tkvsc-bridge/`** — the core piece: a VS Code extension that
  bridges the TKVSC API (TotK VS Code) to a local RPC server + MCP stdio
  proxy, so the AI can read/write mod project files (byml/aamp/msbt/xlnk/
  sarc, zstd-compressed) with automatic backups and game-verified safety
  rules. See its README.
- **`AGENTS.md`** — the agent contract: hard rules learned the hard way
  (verify against the game, never hand-edit binaries, backup policy, GDB
  stub discipline). Drop it in your workspace and your agent inherits a
  year of painful lessons.
- **`tools/*/tutorial.en.md` + `tutorial.md`** — per-tool tutorials in
  English and Spanish, written for a dual audience (humans / AI agents):
  what the tool is for, how the AI should drive it, how to verify, and the
  traps already solved. Covered tools:
  - **subsdk/exlaunch** — C++ code-injection mods, toolchain verified
    end-to-end in the Eden emulator (hello-world boot with 0 exceptions),
    plus `smoke_test.py` automating deploy→boot→log-analysis.
  - **Starlight** — map/terrain editor: how to compile it free from GPL
    source on Windows **without admin rights** (portable SDK, rc/mt shims,
    subst drive against MAX_PATH, dependency pins — all documented).
  - **MeshCodec / McSharp** — the truth about `.bfres.mc`: decoding works,
    no public encoder exists; design your mods accordingly.
  - **EventEditor, PhysicsTool, MSBT Editor, Ghidra, GDB stub** — usage,
    verification and limitations.
  - **eden-test** — isolated portable Eden runtime plus a reproducible boot
    benchmark harness, non-intrusive automation (zero focus theft, managed
    window, muted audio, low priority), full Switch input injection over
    UDP/cemuhook in stock Eden, and occlusion-independent capture via
    PrintWindow. The foundation for autonomous mod testing.
- **`docs/COMMUNITY_TOOLS.md`** — catalog of the TOTK modding community
  ecosystem: what exists, activity status, what each thing is for.
- **`docs/reference/`** — reference data: 137k community-named symbols for
  TOTK 1.2.1 (`exking_symbols.csv` — grep before any reverse engineering)
  and the community data spreadsheet.
- **`tools/tkvsc-bridge/exefs_patch.js`** — pchtxt/cheat editing with automatic backups.

## What is NOT here (by design)

- **Third-party binaries** (EventEditor, PhysicsTool, MSBT Editor, Ghidra,
  devkitPro, exlaunch, Starlight source): all re-downloadable/re-clonable —
  each tutorial documents exactly where and how, including the patches and
  pins needed (e.g. imgui-node-editor `596c6eb~1`, `GIT_STATIC` for Starlight).
- **Game-derived data** (game dumps, `nso_text` binaries): copyright — never
  redistributable. The tutorials explain how to produce them locally from
  your own game.
- The author's internal design documents and mod projects (they live in a
  private branch). The public `projects/` directory is where **your** mods
  will live — start by reading `projects/USER_GUIDE.md` (en) /
  `projects/GUIA_USUARIO.md` (es): how to ask the AI for things, the setup
  at a high level, and the four interaction modes.

## Quick start (technical reference — the AI does this for you)

1. Requirements: Windows x64, VS Code, [TKVSC](https://tkvsc.dev), an Eden
   emulator setup with your own TOTK dump, MSYS2, Python 3.
2. Copy `tools/tkvsc-bridge/` into your workspace, `npm install` inside it,
   load the extension in VS Code (see its README for MCP wiring).
3. Drop `AGENTS.md` at your workspace root and read `tools/README.md`.
4. Follow `tools/subsdk/tutorial.en.md` to verify the C++ mod pipeline with
   a hello-world boot in Eden before writing real mods.

## Status

Verified 2025-12-12: subsdk hello-world boots in Eden with zero exceptions;
MeshCodec decoding validated against real game files; Starlight built from
GPL source and GUI-verified. M0 Eden benchmark completed 2026-12-12: on the
author's modded setup the controlled interleaved series measured 49.42 s
baseline vs 48.49 s optimized to first save access (-0.93 s / -1.9%) — a
modest boot gain, but now reproducible and isolated. M0.5/M0.6 completed
the same day: end-to-end Switch input injection through a pure-Python
DSU/cemuhook server in stock Eden — no fork, no AutoHotkey, no window
focus — plus validated non-intrusive execution: zero focus theft under
dense sampling, the game window pinned to a chosen monitor, muted audio,
below-normal CPU priority, and occlusion-independent capture through
PrintWindow (see `tools/eden-test/`). Next is M1: reactive bootstrap
sequences and the subsdk in-game agent, with four user↔AI interaction
modes (autonomous invisible / visible supervised / collaborative /
AI-dev + human-QA — see `projects/USER_GUIDE.md`). Developed with Devin
(SWE 2.1).

---

# Español

**Solo Windows x64.**

Herramientas y metodología para modear *Zelda: Tears of the Kingdom* con un
agente de IA trabajando en VS Code: leer/escribir archivos del juego con
operaciones estructuradas, compilar mods de inyección de código, verificar
en emulador e iterar — mientras tú solo confirmas, validas y pides cambios.

Pensado para agentes como **Devin (SWE 2.1)** — el plan de 20 USD/mes con
uso ilimitado es suficiente; no hacen falta modelos caros.

## Empieza aquí

**Tú no operas este sistema — la IA lo opera por ti.** El recorrido es:

1. **Lee `projects/GUIA_USUARIO.md`** (o `USER_GUIDE.md` en inglés): cómo
   pedirle cosas a la IA en lenguaje normal y los cuatro modos de trabajo.
   No hay comandos ni herramientas que aprender.
2. **Pídele a la IA que prepare el entorno.** Ella instala y configura las
   herramientas y el entorno de pruebas automatizado del emulador — donde
   probará los mods sin molestarte — y verifica que todo funcione. Tú solo
   confirmas rutas y permisos.
3. **Pide mods.** La IA sabe cómo usar el proyecto completo — edición de
   archivos del juego, mods C++, testing autónomo en emulador, debugging —
   porque cada herramienta tiene su manual técnico para ella en `tools/`.

Los documentos técnicos de este README y de `tools/` están escritos para
la IA, no para ti. Tu interfaz con el sistema es la conversación.

- **`tools/tkvsc-bridge/`** — la pieza central: extensión de VS Code que
  conecta la API de TKVSC con un servidor RPC local + proxy MCP, para que la
  IA lea/escriba archivos de mods con backups automáticos.
- **`AGENTS.md`** — el contrato del agente: reglas duras aprendidas a las
  malas. Los tutoriales por herramienta están en español (`tutorial.md`) e
  inglés (`tutorial.en.md`).
- **`tools/eden-test/`** — runtime portable aislado de Eden, benchmark
  reproducible de boot, automatización no-intrusiva (cero robo de foco,
  ventana controlada, audio silenciado, prioridad baja), input Switch
  completo por UDP/cemuhook en Eden stock y captura independiente de
  oclusión vía PrintWindow. La base del testing autónomo de mods.
- **`docs/`** — catálogo de herramientas de la comunidad y datos de
  referencia (137k símbolos de la comunidad para TOTK 1.2.1).

No incluye binarios de terceros (re-descargables — los tutoriales indican
de dónde y con qué parches) ni datos derivados del juego (copyright).
Los documentos internos de diseño y proyectos del autor viven en una rama
privada. La carpeta pública `projects/` es donde vivirán **tus** mods —
empieza leyendo `projects/GUIA_USUARIO.md` (es) / `projects/USER_GUIDE.md`
(en): cómo pedirle cosas a la IA, el setup en alto nivel y los cuatro
modos de interacción.

Verificado 2025-12-12. M0 de Eden completado 2026-12-12: en el setup modded
del autor, la serie controlada intercalada midió 49.42 s baseline vs 48.49 s
optimizado hasta el primer acceso de save (-0.93 s / -1.9%) — una mejora de
boot modesta, pero reproducible y aislada. M0.5/M0.6 se completaron el mismo
día: input Switch end-to-end inyectado con un servidor DSU/cemuhook en
Python puro sobre Eden stock — sin fork, sin AutoHotkey, sin foco de
ventana — más ejecución no-intrusiva validada: cero robo de foco con
muestreo denso, ventana del juego fijada al monitor elegido, audio
silenciado, prioridad CPU baja y captura independiente de oclusión vía
PrintWindow (ver `tools/eden-test/`). Lo siguiente es M1: secuencias
bootstrap reactivas y el agente subsdk in-game, con cuatro modos de
interacción usuario↔IA (autónomo invisible / visible supervisado /
colaborativo / dev IA + QA humano — ver `projects/GUIA_USUARIO.md`).
Desarrollado con Devin (SWE 2.1).
