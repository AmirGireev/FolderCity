# Tests the fix evaluation: every test case holds its finding and good, bad and refused answers are told apart.
import json
import subprocess
import sys

import pytest

from app.fix_eval import judge, load_cases, find_target


def ruff_available() -> bool:
    try:
        return subprocess.run([sys.executable, "-m", "ruff", "--version"], capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


needs_ruff = pytest.mark.skipif(not ruff_available(), reason="ruff is not installed")


class FakeLLM:
    def __init__(self, reply):
        self.reply = reply

    def complete(self, system, user, max_tokens):
        return self.reply


def case_named(text):
    return next(case for case in load_cases() if text in case["name"])


@needs_ruff
def test_every_case_contains_its_finding():
    assert [case["name"] for case in load_cases() if find_target(case) is None] == []


def test_a_good_javascript_fix_is_recognised():
    case = case_named("javascript eval")
    reply = json.dumps({"startLine": 2, "endLine": 2, "replacement": "  return JSON.parse(code);", "explanation": "Parses data only."})
    assert judge(case, FakeLLM(reply)).status == "good fix"


def test_a_fix_that_keeps_the_problem_is_called_bad_or_rejected():
    case = case_named("javascript sql")
    reply = json.dumps({"startLine": 2, "endLine": 2, "replacement": "  return db.query(\"SELECT * FROM users WHERE id = \" + Number(id));", "explanation": "x"})
    assert judge(case, FakeLLM(reply)).status in ("bad fix", "no fix")


def test_a_refusal_counts_only_where_it_is_acceptable():
    refusal = json.dumps({"cannotFix": "The string callback is the feature."})
    assert judge(case_named("javascript Function"), FakeLLM(refusal)).status == "fine refusal"
    assert judge(case_named("javascript eval"), FakeLLM(refusal)).status == "no fix"
