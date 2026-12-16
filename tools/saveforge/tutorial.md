# saveforge tutorial

## Status

Deferred experimental tooling. Do not use Saveforge as part of the minimum
active mod-dev flow.

It can parse and write TOTK `progress.sav` files headlessly by wrapping the
MIT-licensed Marc Robledo savegame editor vendored under `vendor/`. Local
file roundtrip was exercised, but editor-written saves are not yet verified
in-game and the isolated save-fixture design is still incomplete.

## Commands

```bat
node tools/saveforge/saveforge.js inspect <progress.sav>
node tools/saveforge/saveforge.js build <base.sav> <profile.json> -o <out.sav>
```

A profile can describe position, stats, pouch items and selected save flags.
Treat all generated saves as unverified until a controlled Eden boot proves
that the game accepts them and loads the expected state.

## Hard isolation rules

- Never write to the user's real Eden profile or real save data.
- Never write into a shared runtime save slot directly as the design for
  fixture isolation.
- Do not commit saves or generated fixture output.
- A file-write roundtrip is not proof that the game accepts the save.

## Current integration truth

`edenctl run` has an experimental `--save-fixture` option, but the fixture
system is not a validated capability. Do not rely on it for verdicts until
deterministic isolated save creation is tested end to end.

## Evidence required before activation

1. A synthetic save boots in an isolated Eden runtime.
2. The game writes back without corruption.
3. Memory or save-file readback confirms the intended state.
4. The test runtime never shares mutable state with the user profile.

Until those checks exist, Saveforge is advanced reference tooling only.

## Credits

Built on the Savegame Editor for The Legend of Zelda: Tears of the Kingdom
by Marc Robledo (https://github.com/marcrobledo/savegame-editors), MIT
license. `vendor/` holds an adapted copy of the editor's client-side
JavaScript; all credit for the save format research and implementation goes
to the original author.
