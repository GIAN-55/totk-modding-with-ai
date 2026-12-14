# tkmm-ai-env: isolated TKMM mirror for mod compatibility testing

## What it is

`tkmm-ai-env` is a private, isolated copy of the user's TKMM installation
and profile. It contains `Tkmm.exe` plus TKMM's portable data directory
`.data2`, synchronized from the real installation into this folder.

It is not a modified TKMM and it is not a replacement installation. It is a
test mirror. The real TKMM installation is always read-only for agents.

## What it is for

Use it when a mod must be evaluated against the user's real mod loadout:

1. Reproduce the user's TKMM profile without changing it.
2. Add or stage a candidate mod in the mirror.
3. Merge or inspect the resulting deployment.
4. Use that merged output as input for the isolated Eden test environment.
5. Report compatibility problems with the real loadout instead of testing
   only a bare mod list.

This is especially important for visual or compatibility-sensitive mods. A
result produced without the user's real merged profile is not decisive user
validation.

## Obtaining and installing

Install TKMM separately and make sure your normal installation already works.
This repository does not redistribute TKMM or the user's profile.

Then populate the mirror from the repository root:

```bash
python tools/tkmm-ai-env/setup_tkmm_ai_env.py --source "C:/path/to/TKMM" --verify
```

`--source` may be either the directory containing `Tkmm.exe` or the full
path to `Tkmm.exe`. You can also set `TKMM_AI_ENV_SOURCE` once and omit
`--source` later.

Use `--mirror` when you need `.data2` to match the source exactly:

```bash
python tools/tkmm-ai-env/setup_tkmm_ai_env.py --source "C:/path/to/TKMM" --mirror --verify
```

Close TKMM before synchronizing. The first copy can be several GiB.

## Data safety rules

- Never write to the source TKMM installation.
- Never merge experimental mods in the user's real profile.
- Treat this folder as disposable test state. It is gitignored.
- Only `setup_tkmm_ai_env.py`, `tutorial.md` and `tutorial_es.md` are meant
  to be versioned here.
- If the mirror becomes inconsistent, delete only the contents of this
  folder except the setup script and tutorials, then repopulate it.

## Use, for the AI

The mod-dev agent may use this tool, but must not develop or refactor TKMM
itself.

Recommended workflow:

1. Refresh the mirror with the setup script.
2. Record the mirror state you are using: profile name if available, mod
   list, order and timestamp.
3. Stage the candidate mod in the mirror, not in the real installation.
4. Use TKMM's merge/deploy output as the test input for `eden-ai-env`.
5. If a step requires the TKMM GUI and cannot be automated reliably, ask the
   user to perform that step. Do not claim a merge happened unless the output
   exists and can be inspected.

Important limitation: current TKMM releases include `Tkmm.CLI`, and upstream
confirms commands for installing and packaging mods. That CLI has not been
validated locally in this mirror yet, and no current merge automation command
has been confirmed. Use the CLI only after checking `--help` and running a
smoke test. Do not invent merge flags and do not simulate a successful merge.

## Use, for the human

You can run the mirrored `Tkmm.exe` to inspect the copied profile. Any
experimental change should be done there only if you accept that the mirror
is disposable. Your normal TKMM installation remains untouched.

## Troubleshooting

- If setup says the source is missing, pass the directory that actually
  contains `Tkmm.exe`, not the repository mirror.
- If copied files seem stale, close TKMM and rerun with `--mirror --verify`.
- If Windows refuses to move or copy files, close TKMM and any tool using
  the mirror, then retry.
- If the mirror occupies too much disk, it can be regenerated from the real
  installation. Do not delete the real `.data2` by mistake.

## Credits

TKMM is a third-party TOTK mod manager/merger. This repository only provides
an isolation and testing wrapper around a local installation.
