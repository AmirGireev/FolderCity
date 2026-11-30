# Reads a scan from a request body, plain or base64-wrapped so that firewalls do not mistake sample code for an attack.
from __future__ import annotations

import base64
import binascii
import json

from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from .scan.model import ScanResult


async def read_scan(request: Request) -> ScanResult:
    try:
        data = await request.json()
    except (ValueError, UnicodeDecodeError) as err:
        raise HTTPException(status_code=422, detail="The request body is not valid JSON.") from err
    if isinstance(data, dict) and set(data) == {"encoded"} and isinstance(data["encoded"], str):
        try:
            data = json.loads(base64.b64decode(data["encoded"], validate=True).decode("utf-8"))
        except (binascii.Error, ValueError, UnicodeDecodeError) as err:
            raise HTTPException(status_code=422, detail="The encoded scan could not be read.") from err
    try:
        return ScanResult.model_validate(data)
    except ValidationError as err:
        raise RequestValidationError(err.errors(include_url=False)) from err
