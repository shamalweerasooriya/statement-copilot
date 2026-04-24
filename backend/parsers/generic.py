from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import BinaryIO

import pdfplumber

# ISO date then description then signed amount (e.g. -12.34 or 12.34)
LINE_ISO = re.compile(
    r"^\s*(\d{4}-\d{2}-\d{2})\s+(.+?)\s+(-?\$?[\d,]+\.\d{2})\s*$",
    re.IGNORECASE,
)
# US-style MM/DD/YYYY
LINE_US = re.compile(
    r"^\s*(\d{1,2}/\d{1,2}/\d{4})\s+(.+?)\s+(-?\$?[\d,]+\.\d{2})\s*$",
    re.IGNORECASE,
)


@dataclass
class ParsedTransaction:
    posted_date: dt.date
    amount: Decimal
    raw_description: str
    normalized_merchant: str | None
    category: str | None = None


def _parse_amount(s: str) -> Decimal:
    s = s.strip().replace("$", "").replace(",", "")
    return Decimal(s)


def _parse_date(s: str) -> dt.date:
    s = s.strip()
    if "/" in s:
        parts = s.split("/")
        if len(parts) != 3:
            raise ValueError(s)
        m, d, y = int(parts[0]), int(parts[1]), int(parts[2])
        return dt.date(y, m, d)
    return dt.date.fromisoformat(s)


def _normalize_merchant(desc: str) -> str:
    d = " ".join(desc.split()).strip()
    return d[:200] if d else "UNKNOWN"


def _guess_category(desc: str) -> str | None:
    u = desc.upper()
    rules = [
        ("GROCERY", "groceries"),
        ("SUPERMARKET", "groceries"),
        ("AMAZON", "shopping"),
        ("COFFEE", "dining"),
        ("RESTAURANT", "dining"),
        ("UBER", "transport"),
        ("LYFT", "transport"),
        ("GAS ", "transport"),
        ("NETFLIX", "subscriptions"),
        ("SPOTIFY", "subscriptions"),
        ("RENT", "housing"),
        ("UTILITY", "utilities"),
    ]
    for needle, cat in rules:
        if needle in u:
            return cat
    return None


def parse_statement_pdf(fileobj: BinaryIO | bytes, _filename: str = "statement.pdf") -> list[ParsedTransaction]:
    """
    Generic text-PDF parser: expects one transaction per line in the form:
    YYYY-MM-DD DESCRIPTION -12.34   or   MM/DD/YYYY DESCRIPTION 12.34
    Lines that do not match are skipped (headers/footers).
    For bank-specific layouts, add a new parser_profile module and register in upload pipeline.
    """
    if isinstance(fileobj, bytes):
        bio: BinaryIO = __import__("io").BytesIO(fileobj)
    else:
        fileobj.seek(0)
        bio = fileobj

    rows: list[ParsedTransaction] = []
    with pdfplumber.open(bio) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            for raw_line in text.splitlines():
                line = raw_line.strip()
                if not line:
                    continue
                m = LINE_ISO.match(line) or LINE_US.match(line)
                if not m:
                    continue
                date_s, desc, amt_s = m.group(1), m.group(2).strip(), m.group(3)
                try:
                    posted = _parse_date(date_s)
                    amount = _parse_amount(amt_s)
                except (ValueError, InvalidOperation):
                    continue
                norm = _normalize_merchant(desc)
                rows.append(
                    ParsedTransaction(
                        posted_date=posted,
                        amount=amount,
                        raw_description=desc,
                        normalized_merchant=norm,
                        category=_guess_category(desc),
                    )
                )
    return rows


def infer_period(rows: list[ParsedTransaction]) -> tuple[dt.date | None, dt.date | None]:
    if not rows:
        return None, None
    dates = [r.posted_date for r in rows]
    return min(dates), max(dates)
