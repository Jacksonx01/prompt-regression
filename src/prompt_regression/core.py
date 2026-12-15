"""Core logic for prompt-regression.

Golden cases are JSONL rows: {"id", "input", "expect": {...}}.
Outputs come either from a recorded outputs JSONL file or from running a
user-supplied shell command per case. Scoring is purely lexical
(contains / not_contains / regex / exact / difflib similarity) — it does
not judge meaning, factuality, or quality beyond those checks.
"""

from __future__ import annotations

import difflib
import json
import re
import shlex
import subprocess
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Case:
    id: str
    input: str
    expect: dict = field(default_factory=dict)


@dataclass
class CaseResult:
    id: str
    passed: bool
    reasons: list = field(default_factory=list)  # failure reasons; empty if passed
    output: str | None = None


@dataclass
class Report:
    results: list

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def passed(self) -> int:
        return sum(1 for r in self.results if r.passed)

    @property
    def failed(self) -> int:
        return self.total - self.passed

    @property
    def pass_rate(self) -> float:
        return self.passed / self.total if self.total else 0.0

    def to_dict(self) -> dict:
        return {
            "total": self.total,
            "passed": self.passed,
            "failed": self.failed,
            "pass_rate": round(self.pass_rate, 4),
            "cases": [
                {
                    "id": r.id,
                    "passed": r.passed,
                    "reasons": r.reasons,
                    "output": r.output,
                }
                for r in self.results
            ],
        }


def _load_jsonl(path) -> list:
    rows = []
    text = Path(path).read_text(encoding="utf-8")
    for lineno, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{lineno}: invalid JSON: {exc}") from exc
        if not isinstance(row, dict):
            raise ValueError(f"{path}:{lineno}: each line must be a JSON object")
        rows.append(row)
    return rows


def load_cases(path) -> list:
    """Load golden cases from a JSONL file."""
    cases = []
    seen = set()
    for row in _load_jsonl(path):
        if "id" not in row:
            raise ValueError(f"{path}: case is missing 'id': {row!r}")
        case_id = str(row["id"])
        if case_id in seen:
            raise ValueError(f"{path}: duplicate case id {case_id!r}")
        seen.add(case_id)
        expect = row.get("expect") or {}
        if not isinstance(expect, dict):
            raise ValueError(f"{path}: case {case_id!r}: 'expect' must be an object")
        cases.append(Case(id=case_id, input=str(row.get("input", "")), expect=expect))
    if not cases:
        raise ValueError(f"{path}: no cases found")
    return cases


def load_outputs(path) -> dict:
    """Load recorded outputs JSONL ({"id", "output"}) into an id -> output dict."""
    outputs = {}
    for row in _load_jsonl(path):
        if "id" not in row or "output" not in row:
            raise ValueError(f"{path}: output row needs 'id' and 'output': {row!r}")
        outputs[str(row["id"])] = str(row["output"])
    return outputs


def similarity(a: str, b: str) -> float:
    """Lexical similarity ratio in [0, 1] via difflib.SequenceMatcher."""
    return difflib.SequenceMatcher(None, a, b).ratio()


def check_output(expect: dict, output: str) -> list:
    """Return a list of failure reasons (empty means the output passes)."""
    reasons = []

    for needle in expect.get("contains") or []:
        if str(needle) not in output:
            reasons.append(f"missing required substring: {needle!r}")

    for needle in expect.get("not_contains") or []:
        if str(needle) in output:
            reasons.append(f"contains forbidden substring: {needle!r}")

    pattern = expect.get("regex")
    if pattern is not None:
        try:
            matched = re.search(str(pattern), output, flags=re.DOTALL) is not None
        except re.error as exc:
            reasons.append(f"invalid regex {pattern!r}: {exc}")
        else:
            if not matched:
                reasons.append(f"output does not match regex: {pattern!r}")

    if "exact" in expect and expect["exact"] is not None:
        if output.strip() != str(expect["exact"]).strip():
            reasons.append(
                f"output is not exactly {expect['exact']!r} (got {output.strip()!r})"
            )

    if "min_similarity" in expect and expect["min_similarity"] is not None:
        reference = expect.get("reference")
        if reference is None:
            reasons.append("min_similarity set but no 'reference' text to compare with")
        else:
            score = similarity(str(reference), output)
            threshold = float(expect["min_similarity"])
            if score < threshold:
                reasons.append(
                    f"similarity {score:.3f} is below min_similarity {threshold:.3f}"
                )

    return reasons


def run_with_outputs(cases: list, outputs: dict) -> Report:
    """Score cases against recorded outputs. Missing ids fail."""
    results = []
    for case in cases:
        if case.id not in outputs:
            results.append(
                CaseResult(case.id, False, ["no output recorded for this case id"], None)
            )
            continue
        output = outputs[case.id]
        reasons = check_output(case.expect, output)
        results.append(CaseResult(case.id, not reasons, reasons, output))
    return Report(results)


def run_with_command(cases: list, command_template: str, timeout: float = 30.0) -> Report:
    """Run a shell command per case, substituting {input} (shell-quoted).

    WARNING: this executes the user-supplied command template in a shell,
    once per case. Only pass commands you trust. The case input is passed
    through shlex.quote so it cannot break out of its argument position,
    but the template itself is arbitrary code by design.
    """
    if "{input}" not in command_template:
        raise ValueError("command template must contain the {input} placeholder")
    results = []
    for case in cases:
        command = command_template.replace("{input}", shlex.quote(case.input))
        try:
            proc = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            results.append(
                CaseResult(case.id, False, [f"command timed out after {timeout}s"], None)
            )
            continue
        output = proc.stdout.strip()
        if proc.returncode != 0:
            stderr = proc.stderr.strip().splitlines()
            detail = stderr[-1] if stderr else "no stderr"
            results.append(
                CaseResult(
                    case.id,
                    False,
                    [f"command exited with code {proc.returncode}: {detail}"],
                    output or None,
                )
            )
            continue
        reasons = check_output(case.expect, output)
        results.append(CaseResult(case.id, not reasons, reasons, output))
    return Report(results)
