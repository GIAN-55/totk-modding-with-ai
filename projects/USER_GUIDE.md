# User guide — TOTK modding with AI

*Versión en español: [GUIA_USUARIO.md](GUIA_USUARIO.md)*

This folder (`projects/`) is where **your** mods will live. Every mod you
request gets its own subfolder here. This guide tells you everything you
need to know to use the system — which in practice means: **how to ask the
AI for things**.

## What this is

An environment where an AI (working in VS Code) does the heavy lifting of
*Tears of the Kingdom* modding for you: researching game data, editing
files, compiling code mods, testing them in the emulator and iterating.
You ask in plain language; the AI executes, verifies and shows you evidence.

## What you need (one time only)

1. **Windows x64.**
2. **Eden** (Switch emulator, recent nightly) installed and able to run
   TOTK normally.
3. **Your own game files** — keys, firmware and the game, dumped from your
   own console. For legal reasons these cannot be redistributed: the repo
   neither includes nor downloads them.
4. **Python 3.10+** on PATH.
5. **VS Code** with an AI agent (this environment is designed around that
   way of working).

You don't need to configure anything manually in advance: the first time,
just tell the AI *"help me set up the environment"* and it will check
what's missing, ask you for the paths, and get everything ready.

## How work happens: you ask, the AI executes

There are no commands to learn. Examples of things you can say:

- *"I want a mod that makes weapons unbreakable"*
- *"Make me a mod that swaps the combat music for this other track —
  I want to hear it to validate it"*
- *"Research whether X is possible before implementing it"*
- *"The previous mod crashes when opening the map, debug it"*

The AI investigates, implements in `projects/<your-mod>/`, compiles, tests
it in the emulator autonomously, and shows you captures or data proving it
works — or what fails and why.

## The four working modes

When the AI tests your mod in the emulator, it can do it in four ways.
You can ask for any of them at any time — no need to decide in advance:

**1. Autonomous invisible** *(default)* — The AI works alone. The emulator
runs in the background: no interrupting windows, no sound, no stealing
focus from whatever you're doing. You can use your PC normally and barely
notice tests are running.

**2. Visible supervised** — *"I want to watch you test it"* — The game
window appears on your monitor (small or large, your choice) so you can
watch the testing live. The AI stays in control of everything.

**3. Collaborative** — *"Let's play together"* — You and the AI share
control of the game. If the AI detects that its actions don't produce
what it expects (because you're intervening), it will ask you instead of
fighting for control. Useful for scenarios requiring live human judgment.

**4. You test, the AI observes** — *"I want to try it myself"* — The AI
prepares the exact scenario (save, location, conditions) and hands control
to you. You play and validate; the AI watches the game in near real-time,
analyzes what happens, and accompanies you. Ideal for audio mods that must
be heard, visual effects that must be judged, or complex mechanics.

Modes 1 and 2 cover most cases. Modes 3 and 4 are for complex mods or
validations only a human can make.

## What a typical cycle looks like

1. You request the mod (or the change).
2. The AI researches feasibility and tells you the plan.
3. It implements, compiles and deploys to the test emulator.
4. It tests autonomously and/or with you depending on the mode.
5. It shows you evidence: in-game captures, data, logs.
6. You iterate: *"change this"*, *"test again"*, *"now also make it…"*.

You can interrupt at any time — mid-test, mid-development. The game doesn't
break because of it: the AI pauses, reads the current state and adapts to
your new instruction.

## Good practices

- **Ask for explicit validation when it matters**: *"I want to verify it
  myself before accepting it"* and the AI will prepare the exact spot.
- **If anything interrupts or annoys you, say so**: the environment is
  designed not to annoy; if it does, that's an environment bug and it
  gets fixed.
- **Your profile's saves are already cloned** into the test environment:
  scenarios depending on your playthrough work without extra steps.

## What's underneath (in case you're curious)

Every tool in the system has its own technical manual in `tools/` (meant
for the AI, not for you): game file editing, the C++ mod toolchain, live
debugging, emulator automation. You don't need to read them to use the
system — but they're there if curiosity takes you.
