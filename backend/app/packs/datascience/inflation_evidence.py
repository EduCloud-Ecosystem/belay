# SPDX-License-Identifier: AGPL-3.0-only
"""Synthetic formative CSV observation adapted from Classroom 6116ec3."""

import csv
import hashlib
import io
import math
import re
from pathlib import Path

from ...diagnostic_evidence import Outcome
from .tidy_check import check_tidy

SOURCE = Path(__file__).parent / "specs/data/info511-inflation-synthetic.csv"
SOURCE_SHA256 = "c638d29069c47efbd4589e80fcf959088809f0b0275942f13a1866fc2703ea7b"


def observe(content: bytes) -> Outcome:
    """Require a nonempty, parseable attempt before counting a failed check."""
    if not content or len(content) > 65536:
        return Outcome.INCOMPLETE
    try:
        rows = csv.reader(io.StringIO(content.decode("utf-8")), strict=True)
        if next(rows, None) != ["country", "year", "annual_inflation"]:
            return Outcome.INCOMPLETE
        values = []
        for country, year, value in rows:
            if not country.strip() or not re.fullmatch(r"[1-9][0-9]{3}", year):
                return Outcome.INCOMPLETE
            missing = value in {"", "NA"}
            number = float("nan") if missing else float(value)
            if not missing and not math.isfinite(number):
                return Outcome.INCOMPLETE
            values.append((country, int(year), number))
    except (ValueError, csv.Error):
        return Outcome.INCOMPLETE
    if not values:
        return Outcome.INCOMPLETE

    try:
        import pandas as pd

        raw = SOURCE.read_bytes()
        if hashlib.sha256(raw).hexdigest() != SOURCE_SHA256:
            return Outcome.UNAVAILABLE
        source = pd.read_csv(io.BytesIO(raw))
        result = pd.DataFrame(values, columns=["country", "year", "annual_inflation"])
        passed, _ = check_tidy(source, source.copy(), result)
    except Exception:
        # Do not log checker details, submitted values or exception text.
        return Outcome.UNAVAILABLE
    if type(passed) is not bool:
        return Outcome.UNAVAILABLE
    return Outcome.CHECK_PASSED if passed else Outcome.CHECK_FAILED
