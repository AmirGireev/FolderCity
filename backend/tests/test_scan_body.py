# Tests that reading an encoded scan drops the encoded text from the request data while decoding.
import base64
import json

from app.scan_body import _parse_scan

SCAN = {
    "schemaVersion": "1.0", "rootName": "p", "directories": [], "emptyDirectories": [], "truncated": False,
    "files": [{"path": "a.py", "size": 4, "content": "x=1\n", "omitted": None, "isEmpty": False}],
}  # fmt: skip


def test_encoded_scan_is_decoded_and_the_encoded_text_is_dropped():
    data = {"encoded": base64.b64encode(json.dumps(SCAN).encode()).decode()}
    scan = _parse_scan(data)
    assert scan.rootName == "p" and scan.files[0].path == "a.py"
    assert "encoded" not in data


def test_plain_scan_still_works():
    assert _parse_scan(dict(SCAN)).files[0].content == "x=1\n"
