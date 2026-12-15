# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-15

### Added

- `prompt-regression run` with golden cases in JSONL
  (`id` / `input` / `expect`).
- Offline scoring of recorded outputs (`--outputs outputs.jsonl`) and live
  scoring via a user-supplied shell command (`--cmd '... {input}'`, input
  shell-quoted, per-case `--timeout`).
- Lexical matchers: `contains`, `not_contains`, `regex`, `exact`, and
  `min_similarity` against a `reference` text (difflib ratio).
- Per-case pass/fail reasons, summary pass rate, `--min-pass-rate`
  threshold for CI exit codes, and `--json` reports.
- English and Chinese READMEs, examples (passing and failing output sets),
  and a zero-dependency test suite.
