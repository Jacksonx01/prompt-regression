# Contributing

Thanks for helping make prompt changes less of a gamble.

## Develop

```bash
git clone https://github.com/Jacksonx01/prompt-regression.git
cd prompt-regression
pip install -e .
python -m unittest discover -s tests -v
```

No third-party dependencies, and please keep it that way: the standard
library is a feature. Python 3.9+ must keep working.

## Pull requests

- One change per PR, with a test that fails before and passes after.
- New matchers need a documented example in both READMEs.
- Keep the CLI flags and JSONL formats backward compatible.
- Update `CHANGELOG.md` under "Unreleased".

## Scope

In scope: golden-case formats, offline lexical scoring, CI-friendly reports.
Out of scope: calling model APIs directly, LLM-as-judge scoring, and prompt
management/hosting — pipe your own model CLI in via `--cmd` instead.
