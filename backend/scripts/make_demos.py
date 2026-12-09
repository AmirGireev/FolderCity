# Builds the static demo files (city and scan JSON plus an index) from local checkouts of public repos; run: py scripts/make_demos.py
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.pipeline import build_full_city  # noqa: E402
from app.scan.model import ScanResult  # noqa: E402
from app.scan.walker import scan_directory  # noqa: E402

OUTPUT = Path(__file__).resolve().parents[2] / "frontend" / "public" / "demos"
MAX_CONTENT_CHARS = 1_000_000

DEMOS = [
    {
        "id": "dvpwa",
        "title": "dvpwa",
        "description": "A small web shop for students with a database. It is built to be insecure, so the findings layer has real problems to show.",
        "languages": "Python, SQL",
        "source": "https://github.com/anxolerd/dvpwa",
        "license": "MIT",
    },
    {
        "id": "microblog",
        "title": "microblog",
        "description": "A Flask blog with users, posts, search and a REST API. A good example for the API and database layers.",
        "languages": "Python",
        "source": "https://github.com/miguelgrinberg/microblog",
        "license": "MIT",
    },
]


def shorten(scan: ScanResult) -> ScanResult:
    files = []
    for file in scan.files:
        if file.content is not None and len(file.content) > MAX_CONTENT_CHARS:
            file = file.model_copy(update={"content": None, "omitted": "too_large"})
        files.append(file)
    return scan.model_copy(update={"files": files})


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print("Usage: py scripts/make_demos.py <folder with one checkout per demo id>")
        return 1
    checkouts = Path(argv[1])
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for demo in DEMOS:
        folder = checkouts / demo["id"]
        scan = shorten(scan_directory(folder, root_name=demo["id"]))
        city = build_full_city(scan).to_json_dict()
        (OUTPUT / f"{demo['id']}.city.json").write_text(json.dumps(city, separators=(",", ":")), encoding="utf-8")
        (OUTPUT / f"{demo['id']}.scan.json").write_text(scan.model_dump_json(), encoding="utf-8")
        print(f"{demo['id']}: {len(scan.files)} files, {len(city['findings'])} findings, {len(city['architecture'])} architecture items")
    index = [{**demo, "files": f"/demos/{demo['id']}.scan.json", "city": f"/demos/{demo['id']}.city.json"} for demo in DEMOS]
    (OUTPUT / "index.json").write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
