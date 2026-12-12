# User guide: TOTK modding with AI

*Versión en español: [GUIA_USUARIO.md](GUIA_USUARIO.md)*

This folder (`projects/`) is where your mods will live. Every mod you
request gets its own subfolder here.

This guide tells you the only thing you really need to know: how to ask
the AI for things.

## What this is

An environment where an AI (working in VS Code) does the modding work for
you: researching game data, editing files, compiling code mods, testing
them in the emulator and iterating. You ask in plain language; the AI
executes, verifies and shows you evidence.

## First time setup

You don't need to configure anything yourself. Just open this folder in
VS Code and tell the AI: **"help me set up the environment"**. It will
check what's missing, ask you for the paths (where Eden is, where your
game is), install what's needed and verify everything works.

What you need to have installed or available:

- Windows x64.
- Eden (Switch emulator, recent nightly) able to run TOTK.
- Your own game files (keys, firmware, game) dumped from your own console.
- Python 3.10+.

## How to ask for things

There are no commands. Examples of what you can say:

- "I want a mod that makes weapons unbreakable"
- "Make a mod that swaps the combat music, and I want to hear it myself
  to validate it"
- "Research whether X is possible before implementing it"
- "The mod crashes when I open the map, debug it"
- "Show me how you're testing it"

The AI investigates, implements in `projects/<your-mod>/`, tests in the
emulator, and shows you captures or data proving it works (or what fails
and why).

## The four ways testing can happen

You can ask for any of these at any time, even in the middle of a test:

**1. Autonomous (default).** The AI works alone. The emulator runs in the
background: no interrupting windows, no sound, no stealing focus. You use
your PC normally and barely notice tests are running.

**2. Watch it live.** "I want to watch you test it." The game window
appears on your monitor (small or large, your choice) so you can follow
the testing. The AI stays in control.

**3. Play together.** You and the AI share control of the game. If the AI
notices its actions are not producing what it expects (because you are
intervening), it will ask you instead of fighting for control.

**4. You test, the AI watches.** The AI prepares the exact scenario (save,
location, conditions) and hands control to you. You play and validate;
the AI observes and analyzes in near real-time. Ideal for things only
you can judge, like whether a music mod sounds right.

Most mods use modes 1 and 2. Modes 3 and 4 are for complex mods or
validations only a human can make.

## What a typical cycle looks like

1. You request the mod (or a change).
2. The AI researches feasibility and tells you the plan.
3. It implements, compiles and tests, with or without you depending on
   the mode.
4. It shows you evidence: in-game captures, data, logs.
5. You iterate: "change this", "test again", "now also make it...".

You can interrupt at any time. The game does not break: the AI pauses,
reads the current state and adapts to your new instruction.

## Good practices

- If validation matters to you, say so: "I want to verify it myself
  before accepting it" and the AI will prepare the exact spot.
- If anything interrupts or annoys you while tests run, say so. The
  environment is designed not to annoy; if it does, that is a bug and it
  gets fixed.
- Your saves are already cloned into the test environment, so scenarios
  depending on your playthrough work without extra steps.
