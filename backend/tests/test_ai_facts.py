# Tests the file facts the assistant reads: sizes, rankings, named files and folders, problems and the references they allow.
import json

from app.ai.assistant import Assistant, verify_references
from app.ai.facts import build_facts, human_size
from app.ai.store import MemoryStore, RepoInfo
from app.models import ArchitectureNode, Finding

FILES = {"a.py": 10, "sqli/dao/student.py": 47, "sqli/db.py": 5, "web/app.js": 200}
SIZES = {"a.py": 300, "sqli/dao/student.py": 1434, "sqli/db.py": 90, "web/app.js": 90_000, "logo.png": 500_000}
ARCH = [
    ArchitectureNode(id="api:GET /x@a.py", kind="api", label="GET /x", fileId="a.py", line=3),
    ArchitectureNode(id="db:SQL@sqli/db.py", kind="database", label="SQL: SELECT", fileId="sqli/db.py", line=2),
]
FINDINGS = [
    Finding(id="f1", fileId="sqli/dao/student.py", line=42, rule="S608", message="Possible SQL injection", severity="high", source="rules"),
    Finding(id="f2", fileId="a.py", line=1, rule="F401", message="Unused import", severity="low", source="ruff"),
]
INFO = RepoInfo("demo", FILES, ARCH, FINDINGS, SIZES)


def test_overview_ranks_the_biggest_file_including_files_without_text():
    facts = build_facts("which file is the biggest?", INFO)
    assert "Largest files by size:\n- logo.png: 488.3 KB" in facts.text
    assert "no text lines" in facts.text
    assert "web/app.js" in facts.files and "logo.png" not in facts.files


def test_overview_lists_files_with_api_gates_and_databases():
    text = build_facts("where is the database?", INFO).text
    assert "Files with API gates: a.py" in text
    assert "Files with database access: sqli/db.py" in text


def test_a_named_file_gets_its_full_facts():
    text = build_facts('what is "student.py"?', INFO).text
    assert "named in the question:\n- sqli/dao/student.py: 1.4 KB (1434 bytes) | 47 lines | depth 3 | type py" in text
    assert "1 possible problems (worst high)" in text


def test_a_named_folder_gets_totals():
    text = build_facts("how big is the sqli folder", INFO).text
    assert "sqli/ (folder): 2 files below, 1.5 KB, 52 lines, depth 1" in text


def test_problem_questions_list_the_problems_of_the_named_file_only():
    text = build_facts("what is the lint finding in student.py", INFO).text
    assert "sqli/dao/student.py:42 [high] S608: Possible SQL injection" in text
    assert "Unused import" not in text


def test_problem_questions_without_a_file_list_the_worst_first():
    text = build_facts("are there security problems?", INFO).text
    assert text.index("S608") < text.index("F401")


def test_other_questions_do_not_list_problem_details():
    assert "Unused import" not in build_facts("how big is a.py", INFO).text


def test_empty_repo_has_no_facts():
    assert build_facts("anything", RepoInfo("e", {}, [])).text == ""


def test_human_size():
    assert [human_size(n) for n in (5, 2048, 3 * 1024 * 1024)] == ["5 B", "2.0 KB", "3.0 MB"]


def test_references_to_files_in_the_facts_are_allowed_without_a_chunk():
    raw = [{"file": "web/app.js", "startLine": 1, "endLine": 1}, {"file": "a.py", "startLine": 1, "endLine": 1}]
    assert [r.file for r in verify_references(raw, INFO, [], frozenset({"web/app.js"}))] == ["web/app.js"]


class FakeLLM:
    def __init__(self):
        self.prompts = []

    def complete(self, system, user, max_tokens):
        self.prompts.append(user)
        return json.dumps({"answer": "web/app.js", "references": [{"file": "web/app.js", "startLine": 1, "endLine": 1}]})


def test_assistant_sends_the_facts_and_returns_the_file_reference():
    store = MemoryStore()
    store.save_repo("h", INFO, [], None)
    llm = FakeLLM()
    answer = Assistant(store, None, llm).ask("h", "bring me to the biggest file")
    assert "<facts>" in llm.prompts[-1] and "Largest files by size" in llm.prompts[-1]
    assert [(r.file, r.startLine) for r in answer.references] == [("web/app.js", 1)]
