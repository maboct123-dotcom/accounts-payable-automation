"""GSTIN validation: format, state code and the check-digit (mod-36) algorithm."""
from __future__ import annotations

import re
from typing import Optional, Tuple

CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
GSTIN_RX = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")

STATE_CODES = {
    "01": "Jammu & Kashmir", "02": "Himachal Pradesh", "03": "Punjab", "04": "Chandigarh",
    "05": "Uttarakhand", "06": "Haryana", "07": "Delhi", "08": "Rajasthan", "09": "Uttar Pradesh",
    "10": "Bihar", "11": "Sikkim", "12": "Arunachal Pradesh", "13": "Nagaland", "14": "Manipur",
    "15": "Mizoram", "16": "Tripura", "17": "Meghalaya", "18": "Assam", "19": "West Bengal",
    "20": "Jharkhand", "21": "Odisha", "22": "Chhattisgarh", "23": "Madhya Pradesh", "24": "Gujarat",
    "26": "Dadra & Nagar Haveli and Daman & Diu", "27": "Maharashtra", "28": "Andhra Pradesh (old)",
    "29": "Karnataka", "30": "Goa", "31": "Lakshadweep", "32": "Kerala", "33": "Tamil Nadu",
    "34": "Puducherry", "35": "Andaman & Nicobar", "36": "Telangana", "37": "Andhra Pradesh",
    "38": "Ladakh", "97": "Other Territory", "99": "Centre Jurisdiction",
}


def check_char(first14: str) -> str:
    """Compute the 15th (check) character for the first 14 characters."""
    total = 0
    for i, ch in enumerate(first14):
        p = CHARS.index(ch) * (1 if i % 2 == 0 else 2)
        total += p // 36 + p % 36
    return CHARS[(36 - total % 36) % 36]


def normalise(g: Optional[str]) -> str:
    return re.sub(r"\s+", "", (g or "")).upper()


def validate_gstin(g: Optional[str]) -> Tuple[bool, str]:
    """Return (is_valid, reason). Reason is '' when valid."""
    g = normalise(g)
    if not g:
        return False, "GSTIN missing"
    if len(g) != 15:
        return False, f"GSTIN has {len(g)} characters (needs 15)"
    if not GSTIN_RX.match(g):
        return False, "GSTIN format is invalid"
    if g[:2] not in STATE_CODES:
        return False, f"Unknown state code {g[:2]}"
    if check_char(g[:14]) != g[14]:
        return False, f"Check digit fails (expected {check_char(g[:14])}, found {g[14]}): likely a typo"
    return True, ""


def state_code(g: Optional[str]) -> Optional[str]:
    g = normalise(g)
    return g[:2] if len(g) >= 2 and g[:2].isdigit() else None


def make_gstin(state: str, pan: str, entity: str = "1") -> str:
    """Build a GSTIN with a correct check digit (used only to create fictional sample data)."""
    first14 = f"{state}{pan}{entity}Z"
    return first14 + check_char(first14)
