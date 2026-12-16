# Mod-dev flow contract

Status: target contract. This flow is not fully implemented yet.

## Role split

The mod-dev agent designs mods. The repo-dev agent maintains the system.
The user/planner decides goals and acceptance.

Mod-dev may decide:

- what game behavior or content should change;
- which mechanic, file, actor or data table is relevant;
- which tool recipe applies;
- what observable result would support or falsify the hypothesis;
- whether to iterate, stop or escalate.

Mod-dev must not improvise:

- binary edits;
- emulator setup;
- deployment commands;
- ad-hoc test frameworks;
- visual interpretation as the sole proof of success.


## Project workspace contract

`projects/<name>/` is the whole working environment for one mod or research
thread: notes, briefs, reference material, reverse-engineering scratch data,
backups and test assets. It is not automatically the distributable mod root.

The payload root is normally:

```text
projects/<name>/<name>/
```

Only that inner payload directory is passed to TKVSC and TKMM as the mod
project. Put payload content there:

```text
projects/<name>/<name>/romfs/    data mods
projects/<name>/<name>/exefs/    exefs/code-mod outputs
projects/<name>/<name>/cheats/   cheat files when applicable
projects/<name>/<name>/subsdk/   subsdk payload when applicable
```

Do not mix notes, dumps, analysis cache or test evidence into the inner
payload directory. The outer workspace may contain them; the mod payload
must remain clean enough to import, package and merge.

## Expected flow

1. Understand the user request and restate the observable goal.
2. Classify the mod type: romfs, exefs, save, visual, actor, gameplay,
   world, audio, text or mixed.
3. Consult active knowledge, reference data and the game dump before
   touching files.
4. Form a hypothesis: what will change, why it should work and what effect
   should be observable.
5. Check testability before promising evidence. If the system cannot prove
   the effect, mark it `not_testable` or `needs_human` instead of guessing.
6. Use validated tool operations for edit, build, package, merge and deploy.
7. Test in an isolated controlled environment with declared initial state.
8. Accept only machine-readable verdicts backed by evidence: `proven`,
   `failed`, `inconclusive`, `blocked_system`, `needs_human` or
   `not_testable`.
9. Iterate the mod hypothesis or stop. If the system itself fails, leave the
   mod-dev role and report the system failure to repo-dev.

## Required system guarantees

Before this flow can be considered usable, the system must provide:

- a safe structured edit path;
- reproducible package and merge;
- declared deployment with hashes or equivalent identity;
- isolated runtime and save state;
- controlled baseline and modded runs when comparison matters;
- memory, state or deterministic measurements for verdicts;
- evidence bundles that connect inputs, execution and outputs.

## Visual mods

The mod-dev agent is not required to interpret images. Captures may be kept
for human audit, but the verdict must come from deterministic visual
metrics, memory/state evidence or a controlled comparison protocol.

## Stop rules

Stop and report instead of improvising when:

- required knowledge is missing or contradictory;
- the only available evidence would be ambiguous;
- deployment state cannot be determined;
- the test environment touches user state;
- a system tool fails outside the mod hypothesis.
