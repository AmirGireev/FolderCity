# Measures how often "Suggest fix" gives a good fix for known security findings; run it with: py -m app.fix_eval
from __future__ import annotations

import json
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .ai.llm import LLM, default_llm
from .analysis.findings import find_findings
from .autofix import apply_patch, propose_fix

EVAL_DIR = Path(__file__).resolve().parents[1] / "eval"
PAUSE_SECONDS = 7.0
REFUSAL_MARKERS = ("sees no safe fix", "instead of fixing")


@dataclass(frozen=True)
class CaseResult:
    name: str
    status: str
    detail: str = ""

    @property
    def good(self) -> bool:
        return self.status in ("good fix", "fine refusal")


def load_cases(eval_dir: Path = EVAL_DIR) -> list[dict]:
    return json.loads((eval_dir / "fix_cases.json").read_text(encoding="utf-8"))


def find_target(case: dict) -> Optional[int]:
    found = [f for f in find_findings({case["path"]: case["code"]}) if f.rule == case["rule"]]
    return found[0].line if found else None


def patched_text(case: dict, result) -> str:
    lines = case["code"].split("\n")
    return "\n".join(lines[: result.start_line - 1] + result.after.split("\n") + lines[result.end_line :])


def judge(case: dict, llm: Optional[LLM]) -> CaseResult:
    name = case["name"]
    line = find_target(case)
    if line is None:
        return CaseResult(name, "no finding", f"{case['rule']} was not found in the test code")
    try:
        result = propose_fix(llm, case["path"], case["code"], case["rule"], line)
    except Exception as err:  # noqa: BLE001
        return CaseResult(name, "error", str(err))
    if not result.ok:
        if case.get("acceptRefusal") and any(marker in result.reason for marker in REFUSAL_MARKERS):
            return CaseResult(name, "fine refusal", result.reason)
        return CaseResult(name, "no fix", result.reason)
    text = patched_text(case, result)
    missing = [p for p in case.get("mustMatch", []) if not re.search(p, text)]
    forbidden = [p for p in case.get("mustNotMatch", []) if re.search(p, text)]
    if missing or forbidden:
        return CaseResult(name, "bad fix", "missing " + str(missing) + ", still has " + str(forbidden) + "\n" + result.diff)
    return CaseResult(name, "good fix", result.explanation)


def main(argv: list[str]) -> int:
    cases = load_cases()
    if "--check" in argv:
        bad = [case["name"] for case in cases if find_target(case) is None]
        print(f"{len(cases) - len(bad)}/{len(cases)} test cases contain their finding")
        for name in bad:
            print("  missing finding:", name)
        return 1 if bad else 0
    llm = default_llm()
    if llm is None:
        print("No AI model is set up (LLM_API_KEY is missing).")
        return 1
    results = []
    for index, case in enumerate(cases):
        if index:
            time.sleep(PAUSE_SECONDS)
        result = judge(case, llm)
        results.append(result)
        print(f"{result.status.upper():13} {result.name}")
        if result.detail and not result.good:
            print("              " + result.detail.replace("\n", "\n              "))
    good = sum(r.good for r in results)
    print(f"\nGood result: {good}/{len(results)}")
    for status in ("good fix", "fine refusal", "bad fix", "no fix", "no finding", "error"):
        count = sum(r.status == status for r in results)
        if count:
            print(f"  {status}: {count}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
