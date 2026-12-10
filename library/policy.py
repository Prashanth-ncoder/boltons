"""Lending policy: loan length, fine rates and limits, loaded from a JSON file.

Every rule that a library may want to tune lives here instead of being a
constant in the code. ``Policy()`` gives the defaults used since QT-131, so
code that does not pass a policy keeps the old behaviour.
"""

import json
import os
from dataclasses import asdict, dataclass, fields
from typing import Any, Dict, Optional


@dataclass(frozen=True)
class Policy:
    """Tunable lending rules. Money is in whole rupees, durations in days."""

    loan_days: int = 14
    fine_per_day: int = 5
    fine_cap: int = 200
    default_max_loans: int = 3
    block_on_unpaid_fine: bool = True

    def __post_init__(self) -> None:
        for f in fields(self):
            value = getattr(self, f.name)
            if f.type in (bool, "bool"):
                if not isinstance(value, bool):
                    raise ValueError("%s must be true or false, got %r" % (f.name, value))
                continue
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError("%s must be an integer, got %r" % (f.name, value))
        if self.loan_days < 1:
            raise ValueError("loan_days must be >= 1")
        if self.fine_per_day < 0 or self.fine_cap < 0:
            raise ValueError("fine_per_day and fine_cap must be >= 0")
        if self.default_max_loans < 0:
            raise ValueError("default_max_loans must be >= 0")

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


DEFAULT_POLICY = Policy()


def load_policy(path: Optional[str]) -> Policy:
    """Read a policy JSON file. ``None`` or a missing file gives the defaults.

    Unknown keys are rejected so a typo (``loan_day``) is not silently ignored.
    """
    if not path or not os.path.exists(path):
        return DEFAULT_POLICY
    with open(path, "r", encoding="utf-8") as fh:
        try:
            data = json.load(fh)
        except json.JSONDecodeError as exc:
            raise ValueError("invalid policy file %s: %s" % (path, exc))
    if not isinstance(data, dict):
        raise ValueError("policy file %s must hold a JSON object" % path)
    known = {f.name for f in fields(Policy)}
    unknown = sorted(set(data) - known)
    if unknown:
        raise ValueError("unknown policy keys: %s" % ", ".join(unknown))
    return Policy(**data)
