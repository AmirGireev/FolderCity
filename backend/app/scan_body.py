# Reads a scan (and optionally the findings the website already has) from a request body, plain or base64-wrapped so that firewalls do not mistake sample code for an attack.
from __future__ import annotations

import base64
import binascii
import json
from typing import Any

from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from .models import Finding
from .scan.model import ScanResult

MAX_CLIENT_FINDINGS = 5000


async def _read_json(request: Request) -> Any:
    try:
        return await request.json()
    except (ValueError, UnicodeDecodeError) as err:
        raise HTTPException(status_code=422, detail="The request body is not valid JSON.") from err


def _parse_scan(data: Any) -> ScanResult:
    if isinstance(data, dict) and set(data) == {"encoded"} and isinstance(data["encoded"], str):
        try:
            decoded = base64.b64decode(data.pop("encoded"), validate=True)
            text = decoded.decode("utf-8")
            del decoded
            data = json.loads(text)
            del text
        except (binascii.Error, ValueError, UnicodeDecodeError) as err:
            raise HTTPException(status_code=422, detail="The encoded scan could not be read.") from err
    try:
        return ScanResult.model_validate(data)
    except ValidationError as err:
        raise RequestValidationError(err.errors(include_url=False)) from err


async def read_scan(request: Request) -> ScanResult:
    return _parse_scan(await _read_json(request))


async def read_scan_with_findings(request: Request) -> tuple[ScanResult, list[Finding]]:
    data = await _read_json(request)
    raw = data.pop("findings", []) if isinstance(data, dict) else []
    scan = _parse_scan(data)
    try:
        findings = [Finding.model_validate(item) for item in raw[:MAX_CLIENT_FINDINGS]] if isinstance(raw, list) else []
    except ValidationError:
        findings = []
    return scan, findings
