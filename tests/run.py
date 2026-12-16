#!/usr/bin/env python3
"""Single entry point for repository system tests.

Discovers declarative cases under tests/system, tests/harness and
tests/projects/<name>, executes them, and writes one evidence bundle per
run into tests/results/<run_id>/ (manifest.json + summary.txt + artifacts).

Case files are ``*.case.json`` with this common schema:

    {
      "id": "unique-case-id",
      "level": "L0" | "L1" | "L2" | "L3",
      "kind": "checks" | "command",
      ... kind-specific fields ...
    }

kind "checks": inline assertions evaluated by the runner (synthetic L0
fixtures). Fields: ``checks`` (list of {actual, op, expected}), optional
``expected_verdict`` ("passed"/"failed") for runner self-classification
tests.

kind "command": run an external command. Fields: ``command`` (argv list),
optional ``cwd`` (repo-relative), ``timeout_s`` (default 600),
``expect_exit`` (default 0), ``output_contains`` (optional substring that
must appear in stdout+stderr), ``inconclusive_on_exit`` (optional list of
exit codes that mean the check could not run in this environment, e.g. a
service not started; verdict inconclusive instead of failed).
Placeholders ``{RUN_DIR}`` (this run's artifact dir, repo-relative) and
``{VENV_PYTHON}`` (resolved venv interpreter) are substituted in every
argv element.

Verdicts: passed, partial, inconclusive, failed. A run verdict is
``failed`` if any case failed, ``partial`` if any case is
inconclusive/partial and none failed, else ``passed``. Infrastructure
errors (discovery/runner failures) are reported separately and yield exit
code 3.

Exit codes: 0 all passed, 1 at least one failed, 2 no failures but at
least one inconclusive/partial, 3 infrastructure error.

Usage:
    python tests/run.py                 # run the "system" suite
    python tests/run.py --suite harness # run one suite
    python tests/run.py --list          # list discovered suites and cases
    python tests/run.py --selftest      # runner self-classification gate
"""
from __future__ import annotations

import argparse
import json
import operator
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
TEST_DIR = ROOT / "tests"
FIXTURE = TEST_DIR / "fixtures" / "selftest.json"
RESULTS = TEST_DIR / "results"
SUITE_DIRS = ("system", "harness", "unit")
DEFAULT_TIMEOUT_S = 600
DEFAULT_KEEP_RESULTS = 10
RUN_ID_RE = re.compile(r"^\d{8}T\d{6}\.\d+Z-")

OPERATORS = {
    "==": operator.eq,
    "!=": operator.ne,
    ">": operator.gt,
    ">=": operator.ge,
    "<": operator.lt,
    "<=": operator.le,
}
VERDICTS = {"passed", "partial", "inconclusive", "failed"}
LEVELS = {"L0", "L1", "L2", "L3"}


def venv_python() -> str:
    for rel in (".venv/Scripts/python.exe", ".venv/bin/python.exe", ".venv/bin/python"):
        cand = ROOT / rel
        if cand.exists():
            return rel.replace("/", "\\") if sys.platform == "win32" else rel
    return sys.executable


def evaluate_assertion(assertion: dict[str, Any]) -> dict[str, Any]:
    """Evaluate one data-defined comparison and retain its evidence."""
    if not isinstance(assertion, dict):
        raise ValueError("Each check must be an object")
    if not {"actual", "op", "expected"} <= assertion.keys():
        raise ValueError("Each check requires actual, op, and expected")

    actual = assertion["actual"]
    operation = assertion["op"]
    expected = assertion["expected"]
    if not isinstance(operation, str) or operation not in OPERATORS:
        raise ValueError(f"Unsupported assertion operator: {operation!r}")

    try:
        passed = bool(OPERATORS[operation](actual, expected))
        reason = (
            None
            if passed
            else f"{actual!r} {operation} {expected!r} evaluated false"
        )
    except (TypeError, ValueError) as exc:
        passed = False
        reason = f"Could not compare {actual!r} {operation} {expected!r}: {exc}"

    result = {
        "actual": actual,
        "op": operation,
        "expected": expected,
        "passed": passed,
    }
    if reason:
        result["failure_reason"] = reason
    return result


def evaluate_checks_case(case: dict[str, Any]) -> dict[str, Any]:
    checks = case.get("checks")
    if not isinstance(checks, list):
        raise ValueError(f"{case.get('id')}: checks must be a list")
    evaluated = [evaluate_assertion(check) for check in checks]
    actual_verdict = "passed" if all(c["passed"] for c in evaluated) else "failed"
    expected_verdict = case.get("expected_verdict", "passed")
    match = actual_verdict == expected_verdict
    return {
        "id": case["id"],
        "level": case.get("level", "L0"),
        "kind": "checks",
        "expected_verdict": expected_verdict,
        "actual_verdict": actual_verdict,
        "verdict": "passed" if match else "failed",
        "classification_match": match,
        "checks": evaluated,
        "duration_s": 0.0,
    }


def substitute(value: str, run_dir_rel: str) -> str:
    return value.replace("{RUN_DIR}", run_dir_rel).replace("{VENV_PYTHON}", venv_python())


def evaluate_command_case(case: dict[str, Any], run_dir: Path, run_dir_rel: str) -> dict[str, Any]:
    started = datetime.now(timezone.utc)
    command = case.get("command")
    if not isinstance(command, list) or not all(isinstance(a, str) for a in command):
        raise ValueError(f"{case.get('id')}: command must be a list of strings")
    argv = [substitute(a, run_dir_rel) for a in command]
    cwd_rel = case.get("cwd", ".")
    cwd = (ROOT / cwd_rel).resolve()
    timeout_s = float(case.get("timeout_s", DEFAULT_TIMEOUT_S))
    expect_exit = int(case.get("expect_exit", 0))
    inconclusive_on_exit = [int(c) for c in case.get("inconclusive_on_exit", [])]
    output_contains = case.get("output_contains")

    popen_kw: dict[str, Any] = {}
    if sys.platform == "win32":
        # Case commands are console apps (python.exe etc.). Without this,
        # Windows pops a visible conhost window in the foreground for every
        # case whenever the parent has no console. Output is already
        # captured via pipes, so the window is pure intrusion.
        popen_kw["creationflags"] = subprocess.CREATE_NO_WINDOW
    proc = subprocess.run(
        argv,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=timeout_s,
        env=None,
        **popen_kw,
    )
    output = (proc.stdout or "") + (proc.stderr or "")
    duration = (datetime.now(timezone.utc) - started).total_seconds()

    artifacts_dir = run_dir / "artifacts" / case["id"]
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    (artifacts_dir / "stdout.txt").write_text(proc.stdout or "", encoding="utf-8")
    (artifacts_dir / "stderr.txt").write_text(proc.stderr or "", encoding="utf-8")

    if proc.returncode in inconclusive_on_exit:
        verdict = "inconclusive"
        reasons = [f"exit {proc.returncode} mapped to inconclusive (environment not available)"]
        if output_contains and output_contains not in output:
            reasons.append(f"output does not contain {output_contains!r}")
    else:
        reasons = []
        if proc.returncode != expect_exit:
            reasons.append(f"exit {proc.returncode} != expected {expect_exit}")
        if output_contains and output_contains not in output:
            reasons.append(f"output does not contain {output_contains!r}")
        verdict = "passed" if not reasons else "failed"
    result = {
        "id": case["id"],
        "level": case.get("level", "L1"),
        "kind": "command",
        "verdict": verdict,
        "exit_code": proc.returncode,
        "expected_exit": expect_exit,
        "duration_s": round(duration, 3),
        "artifacts": [f"artifacts/{case['id']}/stdout.txt", f"artifacts/{case['id']}/stderr.txt"],
    }
    if reasons:
        result["failure_reasons"] = reasons
        result["output_tail"] = output[-2000:]
    return result


def evaluate_case(case: dict[str, Any], run_dir: Path, run_dir_rel: str) -> dict[str, Any]:
    if not isinstance(case, dict):
        raise ValueError("Each case must be an object")
    if not isinstance(case.get("id"), str) or not case["id"]:
        raise ValueError("Each case requires a non-empty string id")
    level = case.get("level", "L0")
    if level not in LEVELS:
        raise ValueError(f"{case['id']}: level must be one of {sorted(LEVELS)}")
    kind = case.get("kind")
    if kind == "checks":
        return evaluate_checks_case(case)
    if kind == "command":
        try:
            return evaluate_command_case(case, run_dir, run_dir_rel)
        except subprocess.TimeoutExpired:
            return {
                "id": case["id"],
                "level": level,
                "kind": "command",
                "verdict": "inconclusive",
                "failure_reasons": [f"timeout after {case.get('timeout_s', DEFAULT_TIMEOUT_S)}s"],
                "duration_s": float(case.get("timeout_s", DEFAULT_TIMEOUT_S)),
            }
    raise ValueError(f"{case['id']}: unknown kind {kind!r} (expected checks|command)")


def run_selftest() -> list[dict[str, Any]]:
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    if not isinstance(fixture, dict) or not isinstance(fixture.get("cases"), list):
        raise ValueError("Selftest fixture must contain a cases list")
    if len(fixture["cases"]) != 2:
        raise ValueError("Selftest fixture must contain exactly two cases")
    return [evaluate_checks_case(case) for case in fixture["cases"]]


def discover_suites() -> dict[str, list[Path]]:
    """Map suite name -> sorted case file paths."""
    suites: dict[str, list[Path]] = {}
    for name in SUITE_DIRS:
        d = TEST_DIR / name
        if d.is_dir():
            suites[name] = sorted(d.rglob("*.case.json"))
    projects = TEST_DIR / "projects"
    if projects.is_dir():
        for proj in sorted(p for p in projects.iterdir() if p.is_dir()):
            suites[f"projects/{proj.name}"] = sorted(proj.rglob("*.case.json"))
    return suites


def load_cases(paths: list[Path]) -> tuple[list[dict[str, Any]], list[str]]:
    cases, errors = [], []
    for p in paths:
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            cases.append(data)
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{p}: {exc}")
    return cases, errors


def environment_stamp() -> dict[str, Any]:
    def git(*args: str) -> str:
        try:
            out = subprocess.run(
                ["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=10
            )
            return out.stdout.strip()
        except Exception:
            return ""
    return {
        "git_branch": git("branch", "--show-current"),
        "git_commit": git("log", "--oneline", "-1"),
        "python": sys.version.split()[0],
        "platform": sys.platform,
    }


def make_run_id(started_at: datetime, suite: str) -> str:
    base = f"{started_at.strftime('%Y%m%dT%H%M%S.%fZ')}-{suite}"
    run_id = base
    suffix = 1
    while (RESULTS / run_id).exists():
        run_id = f"{base}-{suffix}"
        suffix += 1
    return run_id


def run_verdict(cases: list[dict[str, Any]]) -> str:
    verdicts = {c["verdict"] for c in cases}
    if "failed" in verdicts:
        return "failed"
    if verdicts & {"partial", "inconclusive"}:
        return "partial"
    return "passed"


def format_summary(manifest: dict[str, Any]) -> str:
    lines = [
        f"Run: {manifest['run_id']}",
        f"Suite: {manifest['suite']}",
        f"Verdict: {manifest['verdict']}",
    ]
    for case in manifest["cases"]:
        extra = ""
        if case.get("failure_reasons"):
            extra = " :: " + "; ".join(case["failure_reasons"])
        lines.append(f"- {case['id']} [{case.get('level', '?')}/{case.get('kind', '?')}]: {case['verdict']}{extra}")
    if not manifest["cases"]:
        lines.append("No cases found in this suite.")
    if "error" in manifest:
        lines.append(f"Error: {manifest['error']}")
    return "\n".join(lines) + "\n"


def prune_results(keep: int) -> list[str]:
    """Delete oldest run directories, keeping the newest ``keep``.

    Run ids start with a UTC timestamp, so lexicographic order matches
    chronological order. Only directories that look like runner output are
    candidates; unrelated files inside tests/results are left untouched.
    """
    if keep < 1 or not RESULTS.is_dir():
        return []
    run_dirs = sorted(
        (d for d in RESULTS.iterdir() if d.is_dir() and RUN_ID_RE.match(d.name)),
        key=lambda d: d.name,
    )
    excess = run_dirs[:-keep] if len(run_dirs) > keep else []
    removed = []
    for d in excess:
        shutil.rmtree(d, ignore_errors=True)
        removed.append(d.name)
    return removed


def execute(suite: str, case_paths: list[Path] | None, keep_results: int = DEFAULT_KEEP_RESULTS) -> tuple[Path, dict[str, Any], str]:
    started_at = datetime.now(timezone.utc)
    run_id = make_run_id(started_at, suite)
    run_dir = RESULTS / run_id
    run_dir.mkdir(parents=True)
    run_dir_rel = run_dir.relative_to(ROOT).as_posix()

    cases: list[dict[str, Any]] = []
    errors: list[str] = []
    infra_error = None

    if suite == "selftest":
        try:
            cases = run_selftest()
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            infra_error = str(exc)
    else:
        paths = case_paths if case_paths is not None else []
        raw_cases, load_errors = load_cases(paths)
        errors.extend(load_errors)
        for raw in raw_cases:
            try:
                cases.append(evaluate_case(raw, run_dir, run_dir_rel))
            except (ValueError, KeyError) as exc:
                cid = raw.get("id", "?") if isinstance(raw, dict) else "?"
                cases.append({
                    "id": cid,
                    "level": raw.get("level", "?") if isinstance(raw, dict) else "?",
                    "kind": raw.get("kind", "?") if isinstance(raw, dict) else "?",
                    "verdict": "failed",
                    "failure_reasons": [f"case error: {exc}"],
                    "duration_s": 0.0,
                })

    if infra_error:
        verdict = "failed"
    elif errors and not cases:
        verdict = "failed"
        infra_error = "; ".join(errors)
    elif not cases and not errors:
        verdict = "inconclusive"
    else:
        verdict = run_verdict(cases)
        if errors:
            # unloadable case files are infrastructure problems, not case failures
            infra_error = "; ".join(errors)
            if verdict == "passed":
                verdict = "inconclusive"

    manifest: dict[str, Any] = {
        "run_id": run_id,
        "started_at": started_at.isoformat(timespec="microseconds").replace("+00:00", "Z"),
        "suite": suite,
        "verdict": verdict,
        "environment": environment_stamp(),
        "cases": cases,
    }
    if infra_error:
        manifest["error"] = infra_error

    summary = format_summary(manifest)
    (run_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (run_dir / "summary.txt").write_text(summary, encoding="utf-8")
    pruned = prune_results(keep_results)
    if pruned:
        manifest["pruned_results"] = pruned
        (run_dir / "manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    return run_dir, manifest, summary


def list_suites() -> int:
    suites = discover_suites()
    if not suites:
        print("No suites discovered under tests/system, tests/harness, tests/projects.")
        return 0
    for name, paths in suites.items():
        print(f"{name}: {len(paths)} case(s)")
        for p in paths:
            rel = p.relative_to(TEST_DIR).as_posix()
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                print(f"  - {data.get('id', p.name)} [{data.get('level', '?')}/{data.get('kind', '?')}] {rel}")
            except Exception:
                print(f"  - {p.name} (unreadable) {rel}")
    return 0


def exit_code_for(verdict: str) -> int:
    if verdict == "failed":
        return 1
    if verdict in ("partial", "inconclusive"):
        return 2
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run repository system-test gates.")
    parser.add_argument("--selftest", action="store_true", help="run the synthetic runner-classification gate")
    parser.add_argument("--suite", help="run one suite (system, harness, projects/<name>)")
    parser.add_argument("--list", action="store_true", help="list discovered suites and cases")
    parser.add_argument("--keep-results", type=int, default=DEFAULT_KEEP_RESULTS,
                        help=f"number of recent run directories to keep in tests/results (default {DEFAULT_KEEP_RESULTS})")
    args = parser.parse_args()

    if args.list:
        return list_suites()

    if args.selftest:
        run_dir, manifest, summary = execute("selftest", None, args.keep_results)
    elif args.suite:
        suites = discover_suites()
        if args.suite not in suites:
            print(f"Unknown suite {args.suite!r}. Available: {', '.join(sorted(suites)) or '(none)'}")
            return 3
        run_dir, manifest, summary = execute(args.suite, suites[args.suite], args.keep_results)
    else:
        # default: the product gate suite
        suites = discover_suites()
        paths = suites.get("system", [])
        run_dir, manifest, summary = execute("system", paths, args.keep_results)

    print(f"Run directory: {run_dir}")
    print(summary, end="")
    if manifest.get("pruned_results"):
        print(f"Pruned {len(manifest['pruned_results'])} old run dir(s); kept the {args.keep_results} most recent.")
    return exit_code_for(manifest["verdict"])


if __name__ == "__main__":
    raise SystemExit(main())
