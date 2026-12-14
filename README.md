# TOTK Modding with AI

**Windows x64 only.**

Make mods for *Zelda: Tears of the Kingdom* by talking to an AI agent in
VS Code. You ask for what you want in plain language; the AI edits game
files, compiles code mods, tests them in the emulator and shows you proof.

## Start here

You don't operate this system. The AI operates it for you.

1. Read `projects/USER_GUIDE.md` (or `GUIA_USUARIO.md` in Spanish). It
   explains what you can ask for and the four ways you can watch or take
   part in testing. There are no commands to learn.
2. Ask the AI to set up the environment. It installs and configures
   everything, including the emulator test environment where it will try
   out mods without interrupting you. You only confirm paths and
   permissions.
3. Request mods. Change your mind mid-way, ask for adjustments, or ask
   to test them yourself. The technical manuals in `tools/` are written
   for the AI, not for you.

## What you need

- Windows x64.
- [Eden](https://eden-emulator.github.io/) (a recent nightly) able to run
  TOTK on your PC.
- Your own game files (keys, firmware, game), dumped from your own
  console. They cannot be redistributed, so the repo does not include them.
- Python 3.10+, Node.js with npm, and VS Code with an AI agent. Built for
  agents like Devin (the basic plan is enough), though any MCP-capable
  agent can use it.

## What's inside

- `tools/`: the tools the AI uses, each with its own technical manual.
  Game file editing through TKVSC, C++ mod compilation, community
  editors, live debugging, and the emulator automation harness.
- `projects/`: where your mods will live. Start with the user guide there.
- `docs/`: reference data and a catalog of community tools.

Third-party binaries and game data are not included (they are
re-downloadable or produced from your own game; each manual says how).

## Setup

From the repository root, run `python tools/setup_repo_env.py`. It creates
`.venv`, installs the pinned Python dependencies, and runs `npm ci` to
install the JavaScript dependencies recorded in the lockfile. After setup,
use `.venv\Scripts\python.exe` to run Python tools. Follow the
tool-specific tutorials in `tools/` as needed.

## Status

Validated components include the base toolchain, safe file operations, and
isolated harness boot and capture. Automatic end-to-end testing of real mod
effects remains in development. A passing harness run or a screenshot alone
is not proof that a mod has its intended effect in-game.

Under active development: fully autonomous mod testing, where the AI
boots the game, reaches gameplay, exercises the mod and verifies the
result on its own. Developed with Devin.

---

# Español

**Solo Windows x64.**

Crea mods para *Zelda: Tears of the Kingdom* hablándole a un agente de IA
en VS Code. Tú pides lo que quieres en lenguaje normal; la IA edita los
archivos del juego, compila mods de código, los prueba en el emulador y te
muestra pruebas.

## Empieza aquí

Tú no operas este sistema. La IA lo opera por ti.

1. Lee `projects/GUIA_USUARIO.md` (o `USER_GUIDE.md` en inglés). Explica
   qué puedes pedir y las cuatro formas en que puedes observar o
   participar en las pruebas. No hay comandos que aprender.
2. Pídele a la IA que prepare el entorno. Ella instala y configura todo,
   incluido el entorno de pruebas del emulador donde probará los mods sin
   interrumpirte. Tú solo confirmas rutas y permisos.
3. Pide mods. Cambia de opinión a mitad de camino, pide ajustes o pide
   probarlos tú mismo. Los manuales técnicos en `tools/` están escritos
   para la IA, no para ti.

## Qué necesitas

- Windows x64.
- [Eden](https://eden-emulator.github.io/) (un nightly reciente) capaz de
  correr TOTK en tu PC.
- Tus propios archivos del juego (keys, firmware, juego), dumpeados de tu
  propia consola. No se pueden redistribuir, así que el repo no los incluye.
- Python 3.10+, Node.js con npm y VS Code con un agente de IA. Pensado para
  agentes como Devin (el plan básico es suficiente), aunque cualquier
  agente con MCP puede usarlo.

## Qué hay dentro

- `tools/`: las herramientas que la IA usa, cada una con su manual técnico.
  Edición de archivos del juego mediante TKVSC, compilación de mods C++,
  editores de la comunidad, debugging en vivo y el harness de
  automatización del emulador.
- `projects/`: donde vivirán tus mods. Empieza con la guía de usuario ahí.
- `docs/`: datos de referencia y un catálogo de herramientas de la
  comunidad.

No se incluyen binarios de terceros ni datos del juego (se re-descargan o
se producen desde tu propio juego; cada manual indica cómo).

## Preparación

Desde la raíz del repositorio, ejecuta `python tools/setup_repo_env.py`.
El script crea `.venv`, instala las dependencias de Python fijadas y ejecuta
`npm ci` para instalar las dependencias de JavaScript registradas en el
archivo de bloqueo. Después de la preparación, usa
`.venv\Scripts\python.exe` para ejecutar herramientas de Python. Consulta
los tutoriales específicos de cada herramienta en `tools/` cuando sea
necesario.

## Estado

Los componentes validados incluyen la cadena de herramientas base, las
operaciones seguras de archivos y el arranque y la captura con el harness
aislado. Las pruebas automáticas de extremo a extremo de los efectos reales
de los mods siguen en desarrollo. Que el harness pase una prueba o que haya
una captura de pantalla no demuestra por sí solo que un mod tenga el efecto
esperado dentro del juego.

En desarrollo activo: testing de mods completamente autónomo, donde la IA
arranca el juego, llega al gameplay, ejercita el mod y verifica el
resultado por su cuenta. Desarrollado con Devin.
