# Checks the finding detection on vulnerable and safe code, easy and hard; known gaps show up as xfail.
import subprocess
import sys

import pytest

from app.analysis.findings import find_findings


def ruff_available() -> bool:
    try:
        return subprocess.run([sys.executable, "-m", "ruff", "--version"], capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


pytestmark = pytest.mark.skipif(not ruff_available(), reason="ruff is not installed")

GAP = "known gap"

VULNERABLE = [
    ("sql with percent formatting", "a.py", "def f(cur, name):\n    cur.execute(\"SELECT * FROM t WHERE n = '%s'\" % name)  # VULN\n", {"S608"}, None),
    ("sql with format()", "a.py", "def f(cur, name):\n    cur.execute(\"SELECT * FROM t WHERE n = '{}'\".format(name))  # VULN\n", {"S608"}, None),
    ("sql built in a variable first", "a.py", "def f(cur, name):\n    q = \"SELECT * FROM t WHERE n = '\" + name + \"'\"  # VULN\n    cur.execute(q)\n", {"S608"}, None),
    ("sql in a multiline f-string", "a.py", "def f(cur, uid):\n    q = f\"\"\"\n        SELECT * FROM t\n        WHERE id = {uid}\n    \"\"\"  # VULN\n    cur.execute(q)\n", {"S608"}, None),
    ("javascript sql with a template string", "a.js", "function f(db, id) {\n  return db.query(`SELECT * FROM users WHERE id = ${id}`); // VULN\n}\n", {"FC003"}, None),
    ("javascript sql built in a variable", "a.js", "function f(db, id) {\n  const q = \"SELECT * FROM users WHERE id = \" + id; // VULN\n  return db.query(q);\n}\n", {"FC003"}, GAP),
    ("eval of request data", "a.py", "from flask import request\n\n\ndef f():\n    return eval(request.args['x'])  # VULN\n", {"S307"}, None),
    ("exec of text", "a.py", "def f(code):\n    exec(code)  # VULN\n", {"S102"}, None),
    ("unsafe yaml", "a.py", "import yaml\n\n\ndef f(text):\n    return yaml.load(text, Loader=yaml.Loader)  # VULN\n", {"S506"}, None),
    ("pickle from the network", "a.py", "import pickle\n\n\ndef f(data):\n    return pickle.loads(data)  # VULN\n", {"S301"}, None),
    ("shell command with shell=True", "a.py", "import subprocess\n\n\ndef f(path):\n    subprocess.run(f'ls {path}', shell=True)  # VULN\n", {"S602"}, None),
    ("os.system with request data", "a.py", "import os\nfrom flask import request\n\n\ndef f():\n    os.system('ping ' + request.args['host'])  # VULN\n", {"FC009", "S605"}, None),
    ("ssrf with a direct request value", "a.py", "import requests\nfrom flask import request\n\n\ndef f():\n    return requests.get(request.args['u'])  # VULN\n", {"FC005"}, None),
    ("ssrf through two variables", "a.py", "import requests\nfrom flask import request\n\n\ndef f():\n    raw = request.form.get('url')\n    target = raw.strip()\n    return requests.get(target)  # VULN\n", {"FC005"}, None),
    ("ssrf with an f-string address", "a.py", "import requests\nfrom flask import request\n\n\ndef f():\n    host = request.args['host']\n    return requests.get(f'http://{host}/status')  # VULN\n", {"FC005"}, None),
    ("path traversal with open()", "a.py", "import os\nfrom flask import request\n\n\ndef f():\n    name = request.args['file']\n    with open(os.path.join('/data', name)) as h:  # VULN\n        return h.read()\n", {"FC006"}, None),
    ("path traversal with Path.read_text()", "a.py", "from pathlib import Path\nfrom flask import request\n\n\ndef f():\n    return Path('/data', request.args['f']).read_text()  # VULN\n", {"FC006"}, None),
    ("open redirect", "a.py", "from flask import request, redirect\n\n\ndef f():\n    return redirect(request.args.get('next'))  # VULN\n", {"FC007"}, None),
    ("template injection with request data", "a.py", "from flask import request, render_template_string\n\n\ndef f():\n    return render_template_string(request.args['t'])  # VULN\n", {"FC008"}, None),
    ("reflected html in a return", "a.py", "from flask import request\n\n\ndef f():\n    return f\"<h1>{request.args['q']}</h1>\"  # VULN\n", {"FC010"}, None),
    ("hard-coded password in a dict", "a.py", "USERS = {\n    'admin': {'password': 'hunter2hunter2'},  # VULN\n}\n", {"FC001", "S105"}, None),
    ("hard-coded aws key", "a.py", "KEY = 'AKIAIOSFODNN7EXAMPLQ'  # VULN\n", {"FC001"}, None),
    ("secret in a config key", "a.py", "def f(app):\n    app.config['API_KEY'] = 'sk-1234567890abcdef'  # VULN\n", {"FC001"}, None),
    ("database url with a password", "a.py", "URL = 'postgresql://admin:s3cretpw@db:5432/app'  # VULN\n", {"FC001"}, None),
    ("md5 for passwords", "a.py", "import hashlib\n\n\ndef f(password):\n    return hashlib.md5(password.encode()).hexdigest()  # VULN\n", {"S324"}, None),
    ("certificate check turned off", "a.py", "import requests\n\n\ndef f(u):\n    return requests.get(u, verify=False, timeout=5)  # VULN\n", {"S501"}, None),
    ("flask debug mode", "a.py", "from flask import Flask\n\napp = Flask(__name__)\napp.run(debug=True)  # VULN\n", {"S201"}, None),
    ("django debug mode", "settings.py", "DEBUG = True  # VULN\n", {"FC011"}, None),
    ("jinja escaping turned off", "a.py", "import aiohttp_jinja2\n\n\ndef f(app):\n    aiohttp_jinja2.setup(app, autoescape=False)  # VULN\n", {"FC004"}, None),
    ("safe filter in a template", "t.html", "<p>{{ query|safe }}</p> <!-- VULN -->\n", {"FC012"}, None),
    ("weak random number for a token", "a.py", "import random\n\n\ndef f():\n    token = random.randint(100000, 999999)  # VULN\n    return token\n", {"S311"}, None),
    ("insecure temp file", "a.py", "import tempfile\n\n\ndef f():\n    return tempfile.mktemp()  # VULN\n", {"S306"}, None),
    ("javascript eval", "a.js", "function f(x) {\n  return eval(x); // VULN\n}\n", {"FC002"}, None),
    ("javascript Function constructor", "a.js", "function f(x) {\n  return new Function(x)(); // VULN\n}\n", {"FC002"}, None),
    ("javascript setTimeout with a string", "a.js", "function f(x) {\n  setTimeout(\"run(\" + x + \")\", 10); // VULN\n}\n", {"FC002"}, None),
    ("javascript hard-coded secret", "a.js", "const apiKey = 'sk_live_51Habcdefghijklmnop'; // VULN\n", {"FC001"}, None),
    ("jwt signature check turned off", "a.py", "import jwt\n\n\ndef f(token):\n    return jwt.decode(token, options={'verify_signature': False})  # VULN\n", {"FC013"}, None),
    ("javascript innerHTML from the url", "a.js", "function f(el) {\n  el.innerHTML = location.hash; // VULN\n}\n", {"FC014"}, None),
    ("javascript command from a request", "a.js", "const { exec } = require('child_process');\nfunction f(req) {\n  exec('ls ' + req.query.dir); // VULN\n}\n", {"FC009"}, None),
]

SAFE = [
    ("parameterized sql", "a.py", "def f(cur, name):\n    cur.execute('SELECT * FROM t WHERE n = %s', (name,))\n"),
    ("yaml safe_load", "a.py", "import yaml\n\n\ndef f(text):\n    return yaml.safe_load(text)\n"),
    ("subprocess with a list", "a.py", "import subprocess\nfrom flask import request\n\n\ndef f():\n    subprocess.run(['ls', request.args['d']], check=True)\n"),
    ("request with a fixed address", "a.py", "import requests\n\n\ndef f():\n    return requests.get('https://example.com/status', timeout=5)\n"),
    ("password from the environment", "a.py", "import os\n\nPASSWORD = os.environ['DB_PASSWORD']\n"),
    ("request value turned into a number", "a.py", "import requests\nfrom flask import request\n\n\ndef f():\n    n = int(request.args['n'])\n    return requests.get('https://x.org/' + str(n), timeout=5)\n"),
    ("only the file name of a request value", "a.py", "import os\nfrom flask import request\n\n\ndef f():\n    name = os.path.basename(request.args['f'])\n    return open(name).read()\n"),
    ("secure random token", "a.py", "import secrets\n\n\ndef f():\n    token = secrets.token_hex(16)\n    return token\n"),
    ("sha256 for a password", "a.py", "import hashlib\n\n\ndef f(password):\n    return hashlib.sha256(password.encode()).hexdigest()\n"),
    ("template without the safe filter", "t.html", "<p>{{ query }}</p>\n<p>{{ csrf_token|safe }}</p>\n"),
    ("debug mode off", "settings.py", "DEBUG = False\n"),
    ("javascript parameterized sql", "a.js", "function f(db, id) {\n  return db.query('SELECT * FROM users WHERE id = $1', [id]);\n}\n"),
    ("javascript json parse", "a.js", "function f(x) {\n  return JSON.parse(x);\n}\n"),
    ("placeholder values in yaml", "c.yaml", "password: ${DB_PASSWORD}\ntoken: changeme\n"),
    ("jinja escaping on", "a.py", "import aiohttp_jinja2\n\n\ndef f(app):\n    aiohttp_jinja2.setup(app, autoescape=True)\n"),
    ("test file with a fixture password", "tests/test_user.py", "def make(create_user):\n    create_user('a', password='pw')\n"),
    ("javascript regex exec is not a command", "a.js", "function f(re, text) {\n  return re.exec(text);\n}\n"),
    ("javascript innerHTML with a constant", "a.js", "function f(el) {\n  el.innerHTML = '<b>ok</b>';\n}\n"),
    ("javascript innerHTML with cleaned input", "a.js", "function f(el) {\n  const t = encodeURIComponent(location.hash);\n  el.innerHTML = t;\n}\n"),
    ("javascript file read with a fixed path", "a.js", "const fs = require('fs');\nfunction f() {\n  return fs.readFileSync('/etc/app.conf', 'utf8');\n}\n"),
    ("jwt with signature check", "a.py", "import jwt\n\n\ndef f(token, key):\n    return jwt.decode(token, key, algorithms=['HS256'])\n"),
    ("path from a constant", "a.py", "from pathlib import Path\n\n\ndef f():\n    return Path('/etc/app.conf').read_text()\n"),
    ("constant eval", "a.py", "def f():\n    return eval('1 + 1')\n"),
    ("masked password argument", "a.py", "def f(url):\n    return url.replace(password='********')\n"),
    ("dictionary with token names", "a.py", "TOKEN_BEGIN = 1\nNAMES = {\n    TOKEN_BEGIN: 'begin of block',\n}\n"),
    ("docstring with an example url", "a.py", "def f():\n    \"\"\"Example: https://user:pass@host/path\"\"\"\n"),
    ("javascript redirect to a fixed path", "a.js", "function f(req, res) {\n  const id = req.params.id;\n  res.redirect('/user/' + id);\n}\n"),
    ("javascript redirect with a word from a name", "a.js", "function f(req, res) {\n  const user = req.body.user;\n  res.redirect('/user/0');\n}\n"),
    ("javascript download with a root folder", "a.js", "function f(req, res) {\n  res.download(req.params.file, { root: '/files' });\n}\n"),
    ("python redirect to a fixed path", "a.py", "from flask import request, redirect\n\n\ndef f():\n    return redirect('/user/' + request.args['id'])\n"),
    ("github workflow permissions", ".github/workflows/ci.yml", "permissions:\n  id-token: write\n"),
    ("field name that contains the word password", "a.py", "PASSWORD_FIELD = 'password'\nUNUSABLE_PASSWORD_PREFIX = '!'\nRESET_SESSION_TOKEN = '_password_reset_token'\n"),
    ("token compared with a word", "a.py", "def f(token):\n    if token == 'keyword':\n        return 1\n    return 0\n"),
    ("sql with a quoted table name", "a.py", "def f(cursor, ops, table):\n    cursor.execute(f'SELECT * FROM {ops.quote_name(table)}')\n"),
    ("mark_safe on trusted html", "a.py", "from django.utils.safestring import mark_safe\n\n\ndef f(label):\n    return mark_safe('<b>x</b>')\n"),
    ("safe filter on a field of the framework", "t.html", "<td>{{ field.contents|safe }}</td>\n"),
    ("subprocess with a fixed command", "a.py", "import subprocess\n\n\ndef f():\n    return subprocess.run('git log -1', shell=True, capture_output=True)\n"),
    ("demo password in an examples folder", "examples/app.py", "def f(hash):\n    return hash(password='foobar123')\n"),
]


def vulnerable_lines(code: str) -> list[int]:
    return [number for number, text in enumerate(code.split("\n"), start=1) if "VULN" in text]


def vulnerable_params():
    return list(_vulnerable_params())


def _vulnerable_params():
    for name, path, code, rules, gap in VULNERABLE:
        marks = [pytest.mark.xfail(reason="left out on purpose: too many false alarms", strict=False)] if gap else []
        yield pytest.param(path, code, rules, id=name, marks=marks)


def reported(finding) -> bool:
    return finding.severity in ("medium", "high")


@pytest.mark.parametrize(("path", "code", "rules"), vulnerable_params())
def test_vulnerable_code_is_found(path, code, rules):
    lines = vulnerable_lines(code)
    found = find_findings({path: code})
    for line in lines:
        hits = [f for f in found if f.line in range(line - 6, line + 6) and f.rule in rules]
        assert hits, f"nothing of {sorted(rules)} near line {line}; found {[(f.rule, f.line) for f in found]}"


@pytest.mark.parametrize(("path", "code"), [pytest.param(path, code, id=name) for name, path, code in SAFE])
def test_safe_code_is_not_reported_as_a_problem(path, code):
    found = [f for f in find_findings({path: code}) if reported(f)]
    assert found == [], f"false alarm: {[(f.rule, f.line, f.severity) for f in found]}"
