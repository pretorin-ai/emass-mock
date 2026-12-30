"""The control and assessment-procedure ids eMASS uses.

Every control id in the v3.22 document has one shape: family, dash, number,
and an enhancement in parentheses, with no zero padding (``AC-3``,
``SI-4(11)``, ``AC-2(4)``). OSCAL-style ids (``ac-02.01``, ``AC-02``) are not
eMASS ids, and accepting them here would hide a client that a real eMASS
rejects. An assessment procedure is the control's id plus ``.<n>``
(``AC-1.1``).

The spec gives the shape by example only; see ``docs/live-api-observations.md``.
"""

from __future__ import annotations

import re

# The spec's examples include the one-letter family ``S-23``.
_CONTROL = r"[A-Z]{1,2}-[1-9]\d{0,2}(?:\([1-9]\d{0,2}\))?"
_CONTROL_RE = re.compile(_CONTROL)
_PROCEDURE_RE = re.compile(rf"{_CONTROL}\.[1-9]\d{{0,2}}")


def control_problem(field: str, value: str) -> str | None:
    """An eMASS ``key: value`` error when ``value`` is not a control acronym."""
    if _CONTROL_RE.fullmatch(value):
        return None
    return f"{field}: {value} is not a control acronym (eMASS uses the form AC-2 or AC-2(1))"


def procedure_problem(field: str, value: str) -> str | None:
    """An eMASS ``key: value`` error when ``value`` is not an assessment procedure id."""
    if _PROCEDURE_RE.fullmatch(value):
        return None
    return f"{field}: {value} is not an assessment procedure (eMASS uses the form AC-2.1)"
