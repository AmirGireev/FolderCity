# The shared result type of the own security rules.
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RuleHit:
    rule: str
    line: int
    message: str
    severity: str
