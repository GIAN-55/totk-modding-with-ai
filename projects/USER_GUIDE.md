# User guide: TOTK modding with AI

*[Spanish version](GUIA_USUARIO.md)*

This folder (`projects/`) is where **your** mod workspaces will live. Every
mod you request gets its own outer subfolder for notes, research, backups
and test assets. The clean mod payload is normally the inner folder
`projects/<mod-name>/<mod-name>/`; only that inner folder is imported into
TKVSC or TKMM. You do not need to manage this distinction manually, but it
explains why a project folder may contain more than the distributable mod.
This guide tells you what you need to know to use the system, which in
practice means: **how to ask the AI for things**.

## What this is

An environment where an AI (working in VS Code) does the heavy lifting of
*Tears of the Kingdom* modding for you: researching game data, editing
files, compiling code mods, testing them in the emulator and iterating.
You ask in plain language; the AI executes, verifies and shows you evidence.

Current status: the environment is still in development. Automatic
end-to-end validation of a whole mod and the collaborative handoff modes
are not finished yet, so some capabilities described below are partial.
A command existing or a capture being taken is not proof of a mod's
effect: only explicit in-game verification counts.

## What you need (one time only)

1. **Windows x64.**
2. **Eden** (Switch emulator, recent nightly) installed and able to run
   TOTK normally, with your keys and firmware working.
3. **Your own game files**: keys, firmware and the game, dumped from
   your own console. For legal reasons these cannot be redistributed:
   the repo neither includes nor downloads them. You will also need the
   game dumped to files on disk; see the last section of this guide.
4. **TKMM** (Tears of the Kingdom Mod Manager) installed: this is what
   merges and installs mods into the emulator.
5. **Python 3.10+** on PATH. The Python environment is created once with
   `python SETUP/setup_repo_env.py` run from the repository root; after
   that, Python commands use the root `.venv`.
6. **Node.js with npm**: used to install the locked local JavaScript
   dependencies of the file-editing bridge.
7. **VS Code** with the TKVSC extension installed, plus an AI agent
   working inside it (this environment is designed around that way of
   working).
8. **Permissions for the AI**: when your AI agent asks, grant it full
   permissions inside the cloned repository folder. Outside the repo it
   should write only to dedicated machine-local artifact folders that it
   explains first (for example `%LOCALAPPDATA%/totk-modding-ai` or the
   isolated Eden runtime), never to your real TKMM or Eden profiles.

You don't need to configure anything else manually in advance: the first
time, just tell the AI *"help me set up the environment"* and it will
check what's missing, ask you for the paths, and get everything ready.

## One thing only you can do: press F5

The AI's access to game files goes through a VS Code extension that must
be running in a special window. When you start a work session (or when
the AI tells you the bridge is down):

1. Open the repository folder in VS Code.
2. Press **F5** (the `Run TKVSC Bridge` launch configuration).
3. A second VS Code window opens (Extension Development Host). **Leave
   it open** while you work with the AI. You can minimize it, just never
   close it.

## While the AI works: what not to touch

The AI tests your mods by actually playing the game in a controlled
emulator window. For that to work, during test sessions:

- **Do NOT move, resize, minimize or close the Eden window** the AI
  opened. It looks like a normal game window but it is positioned and
  sized deliberately.
- **Do NOT close VS Code**, neither the main window nor the Extension
  Development Host one.
- **Do NOT close terminals** the AI has running.
- **Do NOT open Eden yourself** while a test is running; two instances
  interfere with each other.

Everything else is fine: keep using your browser, other apps, even other
games. The AI's input never touches your mouse or keyboard.

If anything interrupts or annoys you, say so: the environment is designed
not to annoy; if it does, that's an environment bug and it gets fixed.

## How work happens: you ask, the AI executes

There are no commands to learn. Examples of things you can say:

- *"I want a mod that makes weapons unbreakable"*
- *"Make me a mod that swaps the combat music for this other track,
  I want to hear it to validate it"*
- *"Research whether X is possible before implementing it"*
- *"The previous mod crashes when opening the map, debug it"*

The AI investigates, implements the clean payload in
`projects/<your-mod>/<your-mod>/`, compiles,
tests it in the emulator autonomously, and shows you captures or data
proving it works, or what fails and why.

## The four working modes

When the AI tests your mod in the emulator, it can do it in four ways.
You can ask for any of them at any time, no need to decide in advance:

**1. Autonomous invisible** *(default)*. The AI works alone. The
emulator runs in the background: no interrupting windows, no sound, no
stealing focus. You can use your PC normally and barely notice tests are
running.

**2. Visible supervised**: *"I want to watch you test it"*. The game
window appears on your monitor so you can watch the testing live. The AI
stays in control of everything.

**3. Collaborative**: *"Let's play together"*. You and the AI share
control of the game. If the AI detects that its actions don't produce
what it expects (because you're intervening), it will ask you instead of
fighting for control. Useful for scenarios requiring live human judgment.

**4. You test, the AI observes**: *"I want to try it myself"*. The AI
prepares the exact scenario (save, location, conditions) and hands
control to you. You play and validate; the AI watches the game in near
real-time, analyzes what happens, and accompanies you. Ideal for audio
mods that must be heard, visual effects that must be judged, or complex
mechanics.

Modes 1 and 2 cover most cases. Modes 3 and 4 are for complex mods or
validations only a human can make.

## What a typical cycle looks like

1. You request the mod (or the change).
2. The AI researches feasibility and tells you the plan.
3. It implements, compiles and deploys to the test emulator.
4. It tests autonomously and/or with you depending on the mode.
5. It shows you evidence: in-game captures, data, logs.
6. You iterate: *"change this"*, *"test again"*, *"now also make it…"*.

You can interrupt at any time, mid-test, mid-development. The game
doesn't break because of it: the AI pauses, reads the current state and
adapts to your new instruction.

## Good practices

- **Ask for explicit validation when it matters**: *"I want to verify it
  myself before accepting it"* and the AI will prepare the exact spot.
- **Your profile's saves are already cloned** into the test environment:
  scenarios depending on your playthrough work without extra steps.
- Mods end up in TKMM like any other mod: you enable/disable them there
  when you play for real.

## The game dump and TKVSC projects (orientation)

Everything above depends on two things that only you can provide, because
they come from your own console. This is an orientation so you know what
to ask for, not a detailed tutorial. For the details, investigate on
your own or ask an AI assistant (ChatGPT, Gemini, or the AI in your VS
Code); it is a well-documented topic in the community.

**1. The game dump.** TKVSC and the tools need the game's files extracted
on disk (the "romfs" and "exefs"). In broad strokes:

- You need your `.nsp`/`.xci` of the base game, your console keys, and
  Eden.
- Eden itself can dump the installed game's files (look for dump options
  in its game or file menus).
- For the **update** files (the game must be at version 1.2.1), the
  typical path is extracting the update `.nsp` with a tool called
  `nstool.exe`.
- The end result you need: a folder with the complete romfs of the
  updated game.

**2. Importing projects in TKVSC.** TKVSC is the VS Code extension that
understands game formats. In broad strokes:

- It needs to know where your dump is: the `TKVSC.romfsPath` setting in
  VS Code points at the romfs folder.
- Mod projects are folders with the game's internal structure
  (`romfs/...`, optionally `exefs/...`). Existing mods you download can
  be opened as projects so the AI can read them, compare them against
  vanilla and use them as reference.
- Your own mods, the ones you request here, are created in that same
  format inside `projects/`.

When you have the dump ready, tell the AI where it is; it will verify
that everything is correctly wired and take it from there.

## What's underneath (in case you're curious)

Every tool in the system has its own technical manual in `tools/` (meant
for the AI, not for you): game file editing, the C++ mod toolchain, live
debugging, emulator automation. You don't need to read them to use the
system, but they're there if curiosity takes you.
