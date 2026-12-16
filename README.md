# TOTK Modding with AI

*[Versión en español](README.es.md)*

**Windows x64 only.**

Create mods for *The Legend of Zelda: Tears of the Kingdom* by talking to
an AI agent in VS Code. You describe what you want in plain language; the
agent researches game data, edits files, builds or packages the mod, tests
it in an isolated emulator environment and reports evidence honestly.

## Start here

You do not need to operate the technical tools yourself.

1. Read `projects/USER_GUIDE.md` or `projects/GUIA_USUARIO.md`. It explains
   what you can ask for, what the agent may ask you to do, and how testing
   can be shared or observed.
2. Ask the AI to set up the environment. It will check requirements, ask
   for your local paths and configure machine-local test copies without
   using your real TKMM or Eden profiles as test state.
3. Request mods, review evidence and iterate.

## What you need

- Windows x64.
- VS Code with the TKVSC extension and an MCP-capable AI agent.
- Python 3.10+ and Node.js with npm.
- A recent Eden nightly able to run TOTK on your PC.
- TKMM installed and working with your normal mod setup.
- Your own keys, firmware, game image and game dump produced from your own
  console. They cannot be redistributed and are not included.

## Repository layout

- `docs/`: community-tool notes, operational knowledge and game reference
  data. `docs/knowledge-base/` contains the public knowledge bundle and
  bootstrap instructions.
- `projects/`: user guide, mod-dev operating contract, project utilities
  and future mod workspaces. The outer `projects/<name>/` folder is a workspace; the clean
  payload imported into TKVSC/TKMM is normally `projects/<name>/<name>/`.
- `tests/`: integrity checks, reusable harness cases and executable input
  templates for automated validation.
- `SETUP/`: repository bootstrap scripts.
- `tools/`: the tool surface used by the agent. `tools/README.md` is the
  inventory, including deferred, broken or incompatible tools.
- `AGENTS.md`: operating rules for the mod-dev agent.

## Setup

From the repository root:

```bash
python SETUP/setup_repo_env.py
```

This creates `.venv`, installs pinned Python dependencies, installs the
locked bridge dependencies with `npm ci` when Node.js is available, and
materializes the public knowledge bundle on first use. After setup, use the
repository `.venv` for Python commands.

Core tools have their own setup steps and bilingual tutorials:

- `tools/tkvsc-aicli-bridge/tutorial.md`
- `tools/tkmm-ai-env/tutorial.md`
- `tools/eden-ai-env/tutorial.md`

Spanish versions are beside them as `tutorial_es.md`.

## Current status

The repository is a usable toolkit foundation, not a guarantee of automatic
end-to-end mod validation. Structured file access, isolated environment
concepts, TKMM mirror automation and Eden harness primitives exist, but many
mod effects still require careful scenario design or human validation.

A successful build, merge, boot or screenshot is not proof that a mod has
its intended effect. The agent must report evidence as proven, failed,
inconclusive, blocked, human-required or not testable.

## Legal and safety boundary

This repository does not include the game, keys, firmware, a full game dump
or copyrighted game binaries. Do not commit or distribute them. Test copies
of TKMM and Eden state are machine-local and isolated; the user's normal
profiles are treated as read-only.
