"""Command-line interface for prompt-regression."""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .core import load_cases, load_outputs, run_with_command, run_with_outputs


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="prompt-regression",
        description=(
            "Regression-test prompts against golden cases with offline, "
            "lexical scoring (contains / regex / exact / similarity)."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run golden cases and score the outputs")
    run.add_argument("cases", help="golden cases file (JSONL)")
    source = run.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--outputs",
        metavar="FILE",
        help="recorded model outputs (JSONL with id/output) to score offline",
    )
    source.add_argument(
        "--cmd",
        metavar="TEMPLATE",
        help=(
            "shell command to run per case; {input} is replaced with the "
            "shell-quoted case input and stdout is scored. WARNING: this "
            "executes the command you supply — only use commands you trust."
        ),
    )
    run.add_argument(
        "--timeout",
        type=float,
        default=30.0,
        help="per-case timeout in seconds for --cmd (default: 30)",
    )
    run.add_argument(
        "--min-pass-rate",
        type=float,
        default=1.0,
        metavar="RATE",
        help="exit 0 only if pass rate >= RATE (0..1, default: 1.0, i.e. all pass)",
    )
    run.add_argument("--json", action="store_true", help="print the report as JSON")
    return parser


def _print_text_report(report) -> None:
    for result in report.results:
        status = "PASS" if result.passed else "FAIL"
        print(f"{status} {result.id}")
        for reason in result.reasons:
            print(f"     - {reason}")
    print(
        f"\n{report.passed}/{report.total} passed "
        f"(pass rate {report.pass_rate:.1%})"
    )


def main(argv=None) -> int:
    args = _build_parser().parse_args(argv)

    if args.command == "run":
        if not 0.0 <= args.min_pass_rate <= 1.0:
            print("error: --min-pass-rate must be between 0 and 1", file=sys.stderr)
            return 2
        try:
            cases = load_cases(args.cases)
            if args.outputs:
                report = run_with_outputs(cases, load_outputs(args.outputs))
            else:
                report = run_with_command(cases, args.cmd, timeout=args.timeout)
        except (OSError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2

        if args.json:
            print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
        else:
            _print_text_report(report)
        return 0 if report.pass_rate >= args.min_pass_rate else 1

    return 2  # pragma: no cover - argparse enforces subcommands


if __name__ == "__main__":
    raise SystemExit(main())
