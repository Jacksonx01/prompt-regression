# prompt-regression

**Regression-test your prompts against golden cases, offline: record model
outputs once, then score every prompt change with contains / regex / exact /
similarity checks and a CI-friendly pass rate.**

**给提示词做回归测试：先把一组标准用例（golden cases）和模型输出存下来，
之后每次改提示词，都用包含/正则/精确匹配/相似度等离线规则自动打分，
通过率不达标就让 CI 报错，防止越改越差。**

[中文说明](README.zh-CN.md) · [English](#quick-start)

You tweak a prompt to fix one case and silently break three others.
prompt-regression is the small, boring safety net: a JSONL file of cases
with expectations, scored deterministically — no API keys, no network, no
LLM judge. Score recorded outputs from any model, or pipe your own model
CLI in live.

- Zero dependencies. Python 3.9+, standard library only.
- Offline and deterministic: same cases + same outputs, same report.
- Matchers: `contains`, `not_contains`, `regex`, `exact`,
  `min_similarity` vs a `reference` text.
- Exit code 1 when the pass rate drops below your threshold — drop it in CI.

## Quick start

```bash
pip install prompt-regression   # once published to PyPI
# or from source:
git clone https://github.com/Jacksonx01/prompt-regression.git
cd prompt-regression && pip install -e .
```

```bash
prompt-regression run examples/cases.jsonl --outputs examples/outputs.jsonl
```

```text
PASS greeting
PASS refund-window
PASS ticket-category
PASS no-password-ask
PASS summary-similarity
PASS chinese-greeting

6/6 passed (pass rate 100.0%)
```

Try the deliberately bad output set to see failure reasons:

```bash
prompt-regression run examples/cases.jsonl --outputs examples/outputs-bad.jsonl
# FAIL greeting
#      - missing required substring: 'Hello'
# ... exit code 1
```

## Case format

One JSON object per line (`cases.jsonl`):

```json
{"id": "refund-window", "input": "How long do customers have to request a refund?", "expect": {"contains": ["30 days"], "regex": "\\d+ days"}}
{"id": "ticket-category", "input": "Classify: 'I was charged twice.'", "expect": {"exact": "billing"}}
{"id": "summary", "input": "Summarize: ...", "expect": {"reference": "The deploy failed.", "min_similarity": 0.7}}
```

Recorded outputs (`outputs.jsonl`), one per case id:

```json
{"id": "refund-window", "output": "Customers can request a refund within 30 days."}
```

A case with no recorded output fails with `no output recorded for this case id`.

## Live mode: `--cmd`

Run any command per case; `{input}` is replaced with the shell-quoted case
input and stdout is scored:

```bash
prompt-regression run cases.jsonl --cmd 'my-model-cli --prompt {input}' --timeout 60
```

> **Warning:** `--cmd` executes the shell command you supply, once per case.
> Only use commands you trust. The case input itself is passed through
> `shlex.quote`, so it cannot break out of its argument position — but the
> template is arbitrary code by design.

## CI gate

```bash
# Fail the build if fewer than 90% of cases pass
prompt-regression run cases.jsonl --outputs outputs.jsonl --min-pass-rate 0.9

# Machine-readable report
prompt-regression run cases.jsonl --outputs outputs.jsonl --json
```

## Library use

```python
from prompt_regression import load_cases, load_outputs, run_with_outputs

report = run_with_outputs(load_cases("cases.jsonl"), load_outputs("outputs.jsonl"))
print(report.passed, "/", report.total, report.pass_rate)
for result in report.results:
    if not result.passed:
        print(result.id, result.reasons)
```

## Honest limits

Scoring is **lexical, not semantic**. `contains` checks substrings
(case-sensitive), `similarity` is a character-level difflib ratio, and
nothing here knows whether an answer is true, helpful, or well written.
That is deliberate: lexical checks are fast, free, and reproducible, and
they catch the regressions that actually ship — a dropped keyword, a broken
format, a forbidden phrase creeping back. For meaning-level judging, pair
this with human review or an LLM judge; do not treat a green run as proof
the prompt is good.

## Contributing

Issues and pull requests are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).
A failing case file that shows a matcher behaving surprisingly is the most
useful bug report.

## License

MIT — see [LICENSE](LICENSE).
