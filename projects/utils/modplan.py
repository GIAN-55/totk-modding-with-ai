#!/usr/bin/env python3
"""modplan: pre-flight validation for mod work (Phase 5 agent-readiness).

A mod-dev agent writes a brief.json BEFORE touching game files or booting
Eden. `modplan check` validates it against the verification capability
catalog (docs/knowledge-base/capabilities.json) and the live oracle registry
(scenario.ORACLE_STATUS), so an impossible or unverifiable plan fails in
seconds instead of after expensive Eden boots.

Brief format (projects/<name>/brief.json):

    {
      "goal": "what the mod must do",
      "expected_result": "observable effect that proves it",
      "asserts": ["assert_visual", "assert_speed"],   // oracles the plan relies on
      "effect": "sky_color_fog_brightness_outdoors",   // optional effect_map key
      "scenario": "tests/harness/scenarios/x.json",    // optional, must exist
      "macros_needed": [],                            // complex actions required
      "evidence_plan": "how vanilla-vs-mod or memory proof will be produced",
      "open_questions": []                            // things only the user can answer
    }

Commands:
    modplan check <brief.json> [--allow-unverified]
    modplan effects                     # list effect_map entries
    modplan template > brief.json       # print a starter brief
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
KNOWLEDGE = REPO / "docs" / "knowledge-base"
CAPS_PATH = KNOWLEDGE / "capabilities.json"
sys.path.insert(0, str(REPO / "tools" / "eden-ai-env"))

REQUIRED_FIELDS = ("goal", "expected_result", "evidence_plan")


def load_caps() -> dict:
    return json.loads(CAPS_PATH.read_text(encoding="utf-8"))


def oracle_statuses() -> dict:
    """Live oracle statuses from the scenario runner (single source)."""
    import scenario
    return dict(scenario.ORACLE_STATUS)


def check_brief(path: Path, allow_unverified: bool = False,
                repo: Path = REPO) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    checks: list[dict] = []

    def rec(name, ok, detail=""):
        checks.append({"check": name, "pass": bool(ok), "detail": detail})
        if not ok:
            errors.append(f"{name}: {detail}")

    try:
        brief = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        return {"ok": False, "errors": [f"brief unreadable: {e}"],
                "warnings": [], "checks": []}

    for f in REQUIRED_FIELDS:
        rec(f"field.{f}", bool(str(brief.get(f, "")).strip()),
            "missing or empty" if not str(brief.get(f, "")).strip() else "")

    caps = load_caps()
    statuses = oracle_statuses()

    # Asserts must exist and be usable in the capabilities catalog. The
    # catalog can block an assert even when its low-level mechanism is live,
    # because primitive operation and mod-verdict authority are different.
    for a in brief.get("asserts", []) or []:
        entry = caps.get("asserts", {}).get(a)
        if entry is None:
            rec(f"assert.{a}", False, "unknown assert (not in capabilities catalog)")
            continue
        catalog_status = entry.get("status", "unverified")
        live = statuses.get(a, "unverified")
        if catalog_status in {"unverified", "blocked"} and not allow_unverified:
            rec(f"assert.{a}", False,
                f"catalog status={catalog_status}; validate the dependency first "
                "or pass --allow-unverified")
            continue
        if live == "unverified" and not allow_unverified:
            rec(f"assert.{a}", False,
                f"oracle status={catalog_status}/live={live}; "
                "validate the oracle first or pass --allow-unverified")
        else:
            rec(f"assert.{a}", True,
                f"catalog={catalog_status}/live={live}")
        if (entry.get("requires_corroboration")
                or entry.get("verdict_authority") == "insufficient_alone"):
            warnings.append(
                f"assert.{a}: insufficient alone for a mod verdict; "
                "corroborating state/deployment evidence is required")

    # effect_map lookup when declared
    eff = brief.get("effect")
    if eff:
        em = caps.get("effect_map", {}).get(eff)
        if em is None:
            rec(f"effect.{eff}", False, "unknown effect key")
        else:
            st = em.get("status", "")
            if st in ("not_testable", "blocked"):
                rec(f"effect.{eff}", False,
                    f"{st} with current oracles: {em.get('reason', '')}")
            elif st in ("partial", "testable_with_forced_save"):
                warnings.append(f"effect.{eff}: {st} - {em.get('reason', '')}")
                checks.append({"check": f"effect.{eff}", "pass": True,
                               "detail": f"{st} (warning)"})
            else:
                checks.append({"check": f"effect.{eff}", "pass": True,
                               "detail": st})

    # declared macros must not silently require unbuilt capabilities
    gaps = set(caps.get("known_gaps", []))
    for m in brief.get("macros_needed", []) or []:
        if any(g.split(" ")[0] in str(m).lower() for g in gaps):
            warnings.append(f"macro '{m}' may depend on a known gap: "
                            f"{sorted(gaps)}")

    # scenario file must exist if referenced
    sc = brief.get("scenario")
    if sc:
        sp = Path(sc)
        if not sp.is_absolute():
            sp = repo / sp
        rec("scenario.exists", sp.is_file(), str(sp))

    # open_questions are allowed but must be explicit
    oq = brief.get("open_questions") or []
    if oq:
        warnings.append(f"{len(oq)} open question(s) for the user: {oq}")

    ok = not errors
    return {"ok": ok, "brief": str(path), "errors": errors,
            "warnings": warnings, "checks": checks}


def template() -> dict:
    return {
        "goal": "",
        "expected_result": "",
        "asserts": [],
        "effect": "",
        "scenario": "",
        "macros_needed": [],
        "evidence_plan": "",
        "open_questions": [],
    }


def main() -> int:
    ap = argparse.ArgumentParser(prog="modplan")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check")
    p.add_argument("brief")
    p.add_argument("--allow-unverified", action="store_true")
    p.add_argument("--json", action="store_true")
    sub.add_parser("effects")
    sub.add_parser("template")
    args = ap.parse_args()

    if args.cmd == "check":
        res = check_brief(Path(args.brief), args.allow_unverified)
        if args.json:
            print(json.dumps(res, indent=2))
        else:
            for c in res["checks"]:
                print(f"[{'PASS' if c['pass'] else 'FAIL'}] {c['check']}"
                      + (f" - {c['detail']}" if c["detail"] else ""))
            for w in res["warnings"]:
                print(f"[WARN] {w}")
            for e in res["errors"]:
                print(f"[FAIL] {e}")
            print("VERDICT:", "ok" if res["ok"] else "blocked")
        return 0 if res["ok"] else 1
    if args.cmd == "effects":
        caps = load_caps()
        for k, v in caps.get("effect_map", {}).items():
            print(f"{v.get('status', '?'):24} {k}"
                  + (f"  ({v.get('reason', '')})" if v.get("reason") else ""))
        return 0
    if args.cmd == "template":
        print(json.dumps(template(), indent=2))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
