import json
import sys
import tempfile
import unittest
from pathlib import Path

from prompt_regression.cli import main
from prompt_regression.core import (
    Case,
    check_output,
    load_cases,
    load_outputs,
    run_with_command,
    run_with_outputs,
    similarity,
)


def write_tmp(testcase, name, text):
    tmp = tempfile.TemporaryDirectory()
    testcase.addCleanup(tmp.cleanup)
    path = Path(tmp.name) / name
    path.write_text(text, encoding="utf-8")
    return str(path)


class MatcherTests(unittest.TestCase):
    def test_contains_pass_and_fail(self):
        self.assertEqual(check_output({"contains": ["hello"]}, "say hello there"), [])
        reasons = check_output({"contains": ["hello", "world"]}, "say hello")
        self.assertEqual(len(reasons), 1)
        self.assertIn("world", reasons[0])

    def test_not_contains(self):
        self.assertEqual(check_output({"not_contains": ["sorry"]}, "all good"), [])
        reasons = check_output({"not_contains": ["sorry"]}, "sorry about that")
        self.assertEqual(len(reasons), 1)

    def test_regex(self):
        self.assertEqual(check_output({"regex": r"\d+ days"}, "within 30 days"), [])
        self.assertTrue(check_output({"regex": r"\d+ days"}, "within a month"))

    def test_invalid_regex_is_a_failure_not_a_crash(self):
        reasons = check_output({"regex": "([unclosed"}, "anything")
        self.assertEqual(len(reasons), 1)
        self.assertIn("invalid regex", reasons[0])

    def test_exact_ignores_surrounding_whitespace(self):
        self.assertEqual(check_output({"exact": "billing"}, "  billing\n"), [])
        self.assertTrue(check_output({"exact": "billing"}, "category: billing"))

    def test_similarity_threshold(self):
        expect = {"reference": "the deploy failed", "min_similarity": 0.8}
        self.assertEqual(check_output(expect, "the deploy failed today"), [])
        self.assertTrue(check_output(expect, "completely unrelated text here"))

    def test_similarity_without_reference_fails(self):
        reasons = check_output({"min_similarity": 0.5}, "anything")
        self.assertEqual(len(reasons), 1)
        self.assertIn("reference", reasons[0])

    def test_similarity_bounds(self):
        self.assertEqual(similarity("same", "same"), 1.0)
        self.assertLess(similarity("aaaa", "zzzz"), 0.5)

    def test_empty_expect_always_passes(self):
        self.assertEqual(check_output({}, "whatever"), [])


class LoadingTests(unittest.TestCase):
    def test_load_cases_and_outputs(self):
        cases_path = write_tmp(
            self, "cases.jsonl",
            '{"id": "a", "input": "hi", "expect": {"contains": ["hi"]}}\n'
            "\n"
            '{"id": "b", "input": "yo", "expect": {}}\n',
        )
        outputs_path = write_tmp(
            self, "outputs.jsonl",
            '{"id": "a", "output": "hi there"}\n{"id": "b", "output": "yo"}\n',
        )
        cases = load_cases(cases_path)
        self.assertEqual([c.id for c in cases], ["a", "b"])
        self.assertEqual(load_outputs(outputs_path)["a"], "hi there")

    def test_duplicate_case_id_rejected(self):
        path = write_tmp(
            self, "cases.jsonl",
            '{"id": "a", "input": "x"}\n{"id": "a", "input": "y"}\n',
        )
        with self.assertRaises(ValueError):
            load_cases(path)

    def test_invalid_json_reports_line(self):
        path = write_tmp(self, "cases.jsonl", '{"id": "a"}\nnot json\n')
        with self.assertRaises(ValueError) as ctx:
            load_cases(path)
        self.assertIn(":2:", str(ctx.exception))


class RunTests(unittest.TestCase):
    def setUp(self):
        self.cases = [
            Case("a", "hi", {"contains": ["hi"]}),
            Case("b", "yo", {"contains": ["yo"]}),
        ]

    def test_missing_output_id_fails(self):
        report = run_with_outputs(self.cases, {"a": "hi there"})
        self.assertEqual(report.passed, 1)
        self.assertEqual(report.failed, 1)
        self.assertIn("no output", report.results[1].reasons[0])

    def test_pass_rate(self):
        report = run_with_outputs(self.cases, {"a": "hi", "b": "nope"})
        self.assertEqual(report.pass_rate, 0.5)
        self.assertEqual(report.to_dict()["pass_rate"], 0.5)

    def test_cmd_mode_echoes_input(self):
        template = f'"{sys.executable}" -c "import sys; print(sys.argv[1])" {{input}}'
        report = run_with_command([Case("a", "hello world", {"exact": "hello world"})],
                                  template, timeout=10)
        self.assertTrue(report.results[0].passed, report.results[0].reasons)

    def test_cmd_mode_input_is_shell_quoted(self):
        # Input containing shell metacharacters must arrive as one argument,
        # not be executed.
        template = f'"{sys.executable}" -c "import sys; print(sys.argv[1])" {{input}}'
        payload = "x; echo PWNED"
        report = run_with_command([Case("a", payload, {"exact": payload})],
                                  template, timeout=10)
        self.assertTrue(report.results[0].passed, report.results[0].reasons)

    def test_cmd_mode_nonzero_exit_fails(self):
        template = f'"{sys.executable}" -c "import sys; sys.exit(3)" {{input}}'
        report = run_with_command([Case("a", "hi", {})], template, timeout=10)
        self.assertFalse(report.results[0].passed)
        self.assertIn("code 3", report.results[0].reasons[0])

    def test_cmd_template_needs_placeholder(self):
        with self.assertRaises(ValueError):
            run_with_command(self.cases, "echo hi")


class CliTests(unittest.TestCase):
    def _files(self, outputs_text):
        cases = write_tmp(
            self, "cases.jsonl",
            '{"id": "a", "input": "hi", "expect": {"contains": ["hi"]}}\n'
            '{"id": "b", "input": "yo", "expect": {"contains": ["yo"]}}\n',
        )
        outputs = write_tmp(self, "outputs.jsonl", outputs_text)
        return cases, outputs

    def test_cli_all_pass_exit_0(self):
        cases, outputs = self._files(
            '{"id": "a", "output": "hi"}\n{"id": "b", "output": "yo"}\n'
        )
        self.assertEqual(main(["run", cases, "--outputs", outputs]), 0)

    def test_cli_failure_exit_1_and_min_pass_rate(self):
        cases, outputs = self._files(
            '{"id": "a", "output": "hi"}\n{"id": "b", "output": "nope"}\n'
        )
        self.assertEqual(main(["run", cases, "--outputs", outputs]), 1)
        self.assertEqual(
            main(["run", cases, "--outputs", outputs, "--min-pass-rate", "0.5"]), 0
        )
        self.assertEqual(
            main(["run", cases, "--outputs", outputs, "--min-pass-rate", "0.9"]), 1
        )

    def test_cli_json_report(self):
        cases, outputs = self._files(
            '{"id": "a", "output": "hi"}\n{"id": "b", "output": "yo"}\n'
        )
        import io
        from contextlib import redirect_stdout

        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["run", cases, "--outputs", outputs, "--json"])
        self.assertEqual(code, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["passed"], 2)
        self.assertEqual(data["pass_rate"], 1.0)


if __name__ == "__main__":
    unittest.main()
