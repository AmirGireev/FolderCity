# Stores the chat index (embeddings) of the demo repos in the configured database; run once with DATABASE_URL set: py scripts/index_demos.py
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ai import get_service  # noqa: E402
from app.models import CityModel  # noqa: E402
from app.scan.model import ScanResult  # noqa: E402

DEMOS = Path(__file__).resolve().parents[2] / "frontend" / "public" / "demos"


def main() -> int:
    service = get_service()
    print("embeddings:", "on" if service.embedder is not None else "off (keyword search only)")
    for entry in json.loads((DEMOS / "index.json").read_text(encoding="utf-8")):
        scan = ScanResult.model_validate_json((DEMOS / f"{entry['id']}.scan.json").read_text(encoding="utf-8"))
        city = CityModel.model_validate_json((DEMOS / f"{entry['id']}.city.json").read_text(encoding="utf-8"))
        result = service.index(scan.rootName, scan.files, city.symbols, city.architecture, city.findings)
        state = "already stored" if result.cached else "stored"
        print(f"{entry['id']}: {result.chunks} chunks, {state}, search mode {result.search_mode}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
