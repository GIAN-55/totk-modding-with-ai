# tkmm-ai-env: isolated TKMM mirror for mod compatibility testing

## What it is

`tkmm-ai-env` is a private, isolated copy of the user's TKMM installation
and profile. The repository holds only scripts, patches and documentation;
`Tkmm.exe`, TKMM's portable `.data2` and build outputs live in a
machine-local mirror outside the repository.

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

The default mirror home is `%LOCALAPPDATA%/totk-modding-ai/tkmm-ai-env` on
Windows. Override it with `TKMM_AI_ENV_HOME`, or override the whole local
artifact root with `TOTK_MODDING_LOCAL`.

Use `--mirror` when you need `.data2` to match the source exactly:

```bash
python tools/tkmm-ai-env/setup_tkmm_ai_env.py --source "C:/path/to/TKMM" --mirror --verify
```

Close TKMM before synchronizing. The first copy can be several GiB.

## Data safety rules

- Never write to the source TKMM installation.
- Never merge experimental mods in the user's real profile.
- Treat generated local contents as disposable test state. They are gitignored.
- Versioned content here is limited to SETUP/build/wrapper scripts, patches
  and documentation. Binaries, `.data2`, caches, logs and merge outputs are
  machine-local ignored state.
- If the mirror becomes inconsistent, refresh or recreate it with the setup
  script. Do not delete tracked scripts, patches or documentation.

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

Important limitation: upstream `Tkmm.CLI` does not provide merge automation.
This repository patches and builds a private CLI with `mods profiles` and
`mods merge`, then exposes it through `tkmmcli.py`. That wrapper is the
active experimental path, but merge semantics and BYML behavior are still
under validation. Always inspect output and never simulate a successful merge.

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

## tkvsc-tkmm-cli addon (VS Code integration)

The `BladesawStudios.tkvsc-tkmm-cli` addon (bundles `Tkmm.CLI.exe`, adds the
"Package as TKCL" command) is not published on the VS Code marketplace.
Install it from upstream source with:

```
python tools/tkmm-ai-env/install_tkmm_cli_addon.py --check   # status
python tools/tkmm-ai-env/install_tkmm_cli_addon.py             # clone, build, install
```

The script clones `BladesawStudios/tkvsc-addons` (pinned ref in the script),
runs `npm ci` + `esbuild`, and copies the built extension into
`~/.vscode/extensions/`. Restart VS Code afterwards. The bundled
`Tkmm.CLI.exe` inside the addon is the same CLI used directly from
`tkmm-cli/bin/` for `mods install` / `mods package`.

## Headless merge CLI (no GUI)

`Tkmm.CLI.exe` upstream has no merge command. This repo ships
`tkmm-merge-cli.patch` (adds `mods profiles` and
`mods merge <profile> <output>`) and `build_tkmm_cli.py` which clones
TKMM-Team/Tkmm at a pinned ref, applies the patch and builds with .NET 10.

Prerequisite: .NET 10 SDK, per-user install without admin:

```
python SETUP/setup_dotnet10.py            # installs to %LOCALAPPDATA%/dotnet10
```

Build and deploy into this mirror (shares `.data2` profiles, never touches
the user's real TKMM or Atmosphere folders; output goes only where passed):

```
python tools/tkmm-ai-env/build_tkmm_cli.py
cd tools/tkmm-ai-env
./Tkmm.CLI.exe mods profiles                         # list profiles, * = current
./Tkmm.CLI.exe mods merge "new_mods" "C:/tmp/merged" # merge to explicit dir
```

The built exe must live next to `.data2` in the external mirror home
(AppContext.BaseDirectory rule).

## Warning: GUI merge in this mirror writes to the real Eden load dir

TKMM config is global: `%LOCALAPPDATA%/tkmm2/Config.json`, shared by the
real install and this mirror (`MergeOutput` points at the user's real
Eden `load/<tid>/TKMM`). There is no per-install config override
upstream. The CLI is fully isolated: `tkmmcli.py` exports
`TKMM_MERGE_OUTPUT=<mirror>/Merged-cli` and the patched CLI applies it
in memory (CLI paths never save config). For the GUI there is no safe
automatic path: treat mirror GUI merges as supervised-only, snapshot
`eden/load/<tid>/TKMM` first, or avoid GUI merge entirely and use
`tkmmcli.py mods merge <profile> <dir>`.
