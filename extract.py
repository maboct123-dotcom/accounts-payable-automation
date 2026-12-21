"""Read supplier invoice PDFs and pull out the fields Accounts Payable needs.

Rule-based (regex on standard invoice labels): free, offline and predictable.
Anything it cannot find is left as None and flagged later, never guessed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import List, Optional

import pdfplumber

AMT = r"[\d,]+(?:\.\d{1,2})?"
CUR = r"(?:Rs\.?|INR|₹)?\s*"
DATE_FORMATS = ["%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%d %b %Y", "%d %B %Y", "%d-%b-%Y",
                "%d-%b-%y", "%d/%m/%y", "%Y-%m-%d", "%b %d, %Y", "%B %d, %Y"]
DATE_TOKEN = (r"(\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}|\d{4}-\d{2}-\d{2}|\d{1,2}[ \-][A-Za-z]{3,9}[ ,\-]+\d{2,4}"
              r"|[A-Za-z]{3,9} \d{1,2}, \d{4})")


@dataclass
class Invoice:
    source_file: str = ""
    supplier_name: Optional[str] = None
    supplier_gstin: Optional[str] = None
    buyer_gstin: Optional[str] = None
    invoice_no: Optional[str] = None
    invoice_date: Optional[date] = None
    due_date: Optional[date] = None
    payment_terms_days: Optional[int] = None
    po_number: Optional[str] = None
    description: Optional[str] = None
    taxable_value: Optional[float] = None
    cgst: float = 0.0
    sgst: float = 0.0
    igst: float = 0.0
    total: Optional[float] = None
    notes: List[str] = field(default_factory=list)


def to_float(s: Optional[str]) -> Optional[float]:
    if s is None:
        return None
    try:
        return float(s.replace(",", ""))
    except ValueError:
        return None


def parse_date(s: Optional[str]) -> Optional[date]:
    if not s:
        return None
    s = re.sub(r"\s+", " ", s.strip().rstrip(".,")).replace(" ,", ",")
    s = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", s)
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def _first(rx: str, text: str, flags=re.I, group: int = 1) -> Optional[str]:
    m = re.search(rx, text, flags)
    return m.group(group).strip() if m else None


def _amount(label: str, text: str) -> Optional[float]:
    """Amount after a label; skips an optional '@ 9%' rate between label and amount."""
    m = re.search(rf"{label}\s*(?:@?\s*\d+(?:\.\d+)?\s*%)?\s*[:\-]?\s*{CUR}({AMT})", text, re.I)
    return to_float(m.group(1)) if m else None


def read_pdf_text(source) -> str:
    with pdfplumber.open(source) as pdf:
        return "\n".join((p.extract_text() or "") for p in pdf.pages)


def parse_invoice(text: str, source_file: str = "") -> Invoice:
    inv = Invoice(source_file=source_file)
    lines = [l.strip() for l in text.splitlines() if l.strip()]

    inv.supplier_name = _first(r"^Supplier(?:\s*Name)?\s*[:\-]\s*(.+)$", text, re.I | re.M) \
        or (lines[0] if lines else None)
    inv.supplier_gstin = _first(r"Supplier\s*GSTIN(?:/UIN)?\s*[:\-]?\s*([0-9A-Za-z]{10,17})", text)
    inv.buyer_gstin = _first(r"(?:Buyer|Bill\s*To|Customer)\s*GSTIN(?:/UIN)?\s*[:\-]?\s*([0-9A-Za-z]{10,17})", text)
    if inv.supplier_gstin is None:  # fall back to any GSTIN-looking token
        tokens = re.findall(r"\b\d{2}[A-Z]{5}\d{4}[A-Z][0-9A-Z]Z[0-9A-Z]\b", text)
        if tokens:
            inv.supplier_gstin = tokens[0]
            if len(tokens) > 1 and inv.buyer_gstin is None:
                inv.buyer_gstin = tokens[1]
            inv.notes.append("GSTIN read without a 'Supplier GSTIN' label: check which is which")

    inv.invoice_no = _first(r"Inv(?:oice)?\.?\s*(?:No\.?|Number|#)\s*[:\-]?\s*([A-Za-z0-9][A-Za-z0-9/\-_.]*)", text)
    inv.invoice_date = parse_date(_first(rf"Inv(?:oice)?\.?\s*Date\s*[:\-]?\s*{DATE_TOKEN}", text)
                                  or _first(rf"^Date\s*[:\-]\s*{DATE_TOKEN}", text, re.I | re.M))
    inv.due_date = parse_date(_first(rf"Due\s*Date\s*[:\-]?\s*{DATE_TOKEN}", text))
    days = _first(r"(?:Payment\s*Terms?|Credit\s*Period|Terms)\s*[:\-]?\s*(?:Net\s*)?(\d{1,3})\s*days?", text)
    inv.payment_terms_days = int(days) if days else None
    if inv.due_date is None and inv.invoice_date and inv.payment_terms_days is not None:
        inv.due_date = inv.invoice_date + timedelta(days=inv.payment_terms_days)
    if inv.payment_terms_days is None and inv.invoice_date and inv.due_date:
        inv.payment_terms_days = (inv.due_date - inv.invoice_date).days

    inv.po_number = _first(r"(?<![A-Za-z])(?:PO|P\.O\.|Purchase\s*Order)\s*(?:No\.?|Number|#)?\s*[:\-]\s*([A-Za-z0-9][A-Za-z0-9/\-_]*)", text)
    inv.description = _first(r"^Description\s*[:\-]\s*(.+)$", text, re.I | re.M)

    inv.taxable_value = _amount(r"(?:Taxable\s*(?:Value|Amount)|Sub\s*-?\s*Total)", text)
    inv.cgst = _amount(r"CGST", text) or 0.0
    inv.sgst = _amount(r"(?:SGST|UTGST)", text) or 0.0
    inv.igst = _amount(r"IGST", text) or 0.0
    inv.total = _amount(r"(?:Grand\s*Total|Total\s*Invoice\s*(?:Value|Amount)|Invoice\s*(?:Total|Value)"
                        r"|Total\s*Amount\s*Payable|Net\s*Payable)", text)
    return inv


def extract_invoice(source, filename: str = "") -> Invoice:
    return parse_invoice(read_pdf_text(source), filename)
