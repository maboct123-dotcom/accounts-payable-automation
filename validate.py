"""Accounts Payable checks: the rules that decide Approve / Review / Hold.

Each check is a small function returning a list of Issues, so every rule can be
read, tested and explained on its own. All amounts are plain Python arithmetic.

Rule sources (verified Dec 2026, see README "Rules used"):
  * GST rates after GST 2.0 (from 22-Sep-2025): 0 / 5 / 18 / 40 (+0.25, 3 special rates).
  * TDS on non-salary payments is now under s.393 of the Income-tax Act 2025
    (from 1-Apr-2026); rates and thresholds below carried over from old 194C/194J.
  * MSME dues: s.43B(h) of the 1961 Act (= s.37(2)(g) of the 2025 Act) with
    s.15 MSMED Act: 15 days, or up to 45 days if agreed in writing.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from difflib import SequenceMatcher
from typing import Dict, List, Optional

import pandas as pd

from extract import Invoice
from gstin import STATE_CODES, normalise, state_code, validate_gstin

GST2_DATE = date(2025, 9, 22)
RATES_AFTER_GST2 = {0.0, 0.25, 3.0, 5.0, 18.0, 40.0}
RATES_BEFORE_GST2 = {0.0, 0.25, 3.0, 5.0, 12.0, 18.0, 28.0}

# Indicative TDS table (verify against current law before relying on it).
TDS_RULES = {
    "PROFESSIONAL": dict(label="Professional fees", ref="s.393 (old 194J(b))", rate_individual=10.0,
                         rate_other=10.0, single=None, aggregate=50_000.0),
    "TECHNICAL": dict(label="Technical services", ref="s.393 (old 194J(a))", rate_individual=2.0,
                      rate_other=2.0, single=None, aggregate=50_000.0),
    "CONTRACTOR": dict(label="Contractor / works / transport", ref="s.393 (old 194C)", rate_individual=1.0,
                       rate_other=2.0, single=30_000.0, aggregate=100_000.0),
}

SEV_RANK = {"High": 0, "Medium": 1, "Info": 2}


@dataclass
class Config:
    buyer_gstin: str
    as_of: date
    stale_days: int = 180
    po_tolerance_pct: float = 5.0
    amount_tolerance: float = 1.0
    default_credit_days: int = 30


@dataclass
class Issue:
    severity: str          # High / Medium / Info
    code: str
    message: str


@dataclass
class Result:
    invoice: Invoice
    issues: List[Issue] = field(default_factory=list)
    status: str = "APPROVE"
    vendor: Optional[dict] = None
    tds_label: str = ""
    tds_rate: float = 0.0
    tds_amount: float = 0.0
    net_payable: Optional[float] = None
    pay_by: Optional[date] = None
    msme_deadline: Optional[date] = None


# ----------------------------------------------------------------- helpers

def norm_invoice_no(s: Optional[str]) -> str:
    """Normalise so 'INV/2026/0312' and 'inv-2026-312' compare equal."""
    parts = [p for p in re.split(r"[^A-Za-z0-9]+", (s or "").upper()) if p]
    # drop leading zeros inside each segment ('0312' -> '312', 'INV0012' -> 'INV12'), then join
    return "".join(re.sub(r"(?:(?<=^)|(?<=[A-Z]))0+(?=\d)", "", p) for p in parts)


def load_vendors(df: pd.DataFrame) -> Dict[str, dict]:
    out = {}
    for _, r in df.fillna("").iterrows():
        d = {k: str(v).strip() for k, v in r.to_dict().items()}
        out[normalise(d["gstin"])] = d
    return out


def load_pos(df: pd.DataFrame) -> Dict[str, dict]:
    out = {}
    for _, r in df.fillna("").iterrows():
        out[str(r["po_number"]).strip().upper()] = dict(
            vendor_gstin=normalise(r["vendor_gstin"]), po_value=float(r["po_value"] or 0),
            billed_so_far=float(r["billed_so_far"] or 0))
    return out


def load_history(df: pd.DataFrame) -> set:
    return {(normalise(r["vendor_gstin"]), norm_invoice_no(r["invoice_no"])) for _, r in df.iterrows()}


# ------------------------------------------------------------------ checks

def check_required(inv: Invoice) -> List[Issue]:
    missing = [n for n, v in [("supplier GSTIN", inv.supplier_gstin), ("invoice number", inv.invoice_no),
                              ("invoice date", inv.invoice_date), ("taxable value", inv.taxable_value),
                              ("total", inv.total)] if v in (None, "")]
    if missing:
        return [Issue("High", "MISSING_FIELDS", "Could not read: " + ", ".join(missing)
                      + ". Check the PDF layout or enter the data manually.")]
    return []


def check_gstins(inv: Invoice, cfg: Config) -> List[Issue]:
    out = []
    if inv.supplier_gstin:
        ok, why = validate_gstin(inv.supplier_gstin)
        if not ok:
            out.append(Issue("High", "GSTIN_INVALID", f"Supplier GSTIN {normalise(inv.supplier_gstin)}: {why}."))
    if not inv.buyer_gstin:
        out.append(Issue("Medium", "BUYER_GSTIN_MISSING",
                         "Our GSTIN is not on the invoice; input tax credit may be denied."))
    elif normalise(inv.buyer_gstin) != normalise(cfg.buyer_gstin):
        out.append(Issue("High", "BUYER_GSTIN_MISMATCH",
                         f"Invoice is addressed to {normalise(inv.buyer_gstin)}, not our GSTIN "
                         f"{normalise(cfg.buyer_gstin)}; ITC at risk."))
    return out


def check_vendor(inv: Invoice, vendors: Dict[str, dict]) -> List[Issue]:
    g = normalise(inv.supplier_gstin)
    if g not in vendors:
        return [Issue("High", "VENDOR_UNKNOWN",
                      "Supplier is not in the vendor master. Complete KYC (PAN, GSTIN status, bank "
                      "details) and add them before paying.")]
    master = vendors[g]["name"]
    if inv.supplier_name:
        sim = SequenceMatcher(None, inv.supplier_name.lower(), master.lower()).ratio()
        if sim < 0.6:
            return [Issue("Medium", "VENDOR_NAME_MISMATCH",
                          f"Invoice name '{inv.supplier_name}' differs from master '{master}'.")]
    return []


def check_duplicate(inv: Invoice, seen: set, history: set) -> List[Issue]:
    key = (normalise(inv.supplier_gstin), norm_invoice_no(inv.invoice_no))
    if not key[1]:
        return []
    if key in history:
        return [Issue("High", "DUPLICATE", "Same supplier and invoice number was already processed earlier.")]
    if key in seen:
        return [Issue("High", "DUPLICATE", "Same supplier and invoice number appears twice in this batch.")]
    return []


def check_arithmetic(inv: Invoice, cfg: Config) -> List[Issue]:
    out = []
    if inv.taxable_value is not None and inv.total is not None:
        expected = round(inv.taxable_value + inv.cgst + inv.sgst + inv.igst, 2)
        diff = round(inv.total - expected, 2)
        if abs(diff) > cfg.amount_tolerance:
            out.append(Issue("High", "ARITHMETIC",
                             f"Total {inv.total:,.2f} does not equal taxable {inv.taxable_value:,.2f} + GST "
                             f"{inv.cgst + inv.sgst + inv.igst:,.2f} = {expected:,.2f} (difference {diff:+,.2f})."))
    if abs(inv.cgst - inv.sgst) > 0.01:
        out.append(Issue("Medium", "CGST_SGST_UNEQUAL", f"CGST {inv.cgst:,.2f} and SGST {inv.sgst:,.2f} should be equal."))
    return out


def check_gst_type(inv: Invoice, cfg: Config) -> List[Issue]:
    s_sup, s_buy = state_code(inv.supplier_gstin), state_code(cfg.buyer_gstin)
    if not s_sup or not s_buy:
        return []
    intra = s_sup == s_buy
    has_igst, has_split = inv.igst > 0, (inv.cgst > 0 or inv.sgst > 0)
    if intra and has_igst:
        return [Issue("High", "GST_TYPE", f"Both parties are in {STATE_CODES.get(s_buy, s_buy)} (intra-state): "
                      "CGST + SGST expected, but IGST is charged.")]
    if (not intra) and has_split:
        return [Issue("High", "GST_TYPE", f"Supplier is in {STATE_CODES.get(s_sup, s_sup)}, we are in "
                      f"{STATE_CODES.get(s_buy, s_buy)} (inter-state): IGST expected, but CGST/SGST is charged.")]
    return []


def check_gst_rate(inv: Invoice) -> List[Issue]:
    if not inv.taxable_value or not inv.invoice_date:
        return []
    tax = inv.cgst + inv.sgst + inv.igst
    rate = round(tax / inv.taxable_value * 100, 2)
    allowed = RATES_AFTER_GST2 if inv.invoice_date >= GST2_DATE else RATES_BEFORE_GST2
    if any(abs(rate - a) <= 0.15 for a in allowed):
        return []
    if any(abs(rate - a) <= 0.15 for a in (12.0, 28.0)) and inv.invoice_date >= GST2_DATE:
        return [Issue("Medium", "GST_RATE_LEGACY", f"Effective GST rate is {rate:g}%. The 12% and 28% slabs were "
                      "removed from 22-Sep-2025 for most supplies: confirm the HSN/SAC and the rate.")]
    return [Issue("Medium", "GST_RATE", f"Effective GST rate {rate:g}% is not a standard slab; "
                  "check for mixed items or a calculation error.")]


def check_dates(inv: Invoice, cfg: Config) -> List[Issue]:
    out = []
    if inv.invoice_date:
        if inv.invoice_date > cfg.as_of:
            out.append(Issue("High", "DATE_FUTURE", f"Invoice date {inv.invoice_date:%d-%b-%Y} is in the future."))
        elif (cfg.as_of - inv.invoice_date).days > cfg.stale_days:
            out.append(Issue("Medium", "DATE_STALE", f"Invoice is {(cfg.as_of - inv.invoice_date).days} days old: "
                             "check ITC timing and any MSME dues."))
        if inv.due_date and inv.due_date < inv.invoice_date:
            out.append(Issue("Medium", "DUE_BEFORE_INVOICE", "Due date is earlier than the invoice date."))
    return out


def check_po(inv: Invoice, vendor: Optional[dict], pos: Dict[str, dict], billed_in_batch: Dict[str, float]) -> List[Issue]:
    required = (vendor or {}).get("po_required", "Y").upper() != "N"
    if not inv.po_number:
        return [Issue("Medium", "PO_MISSING", "No PO number on the invoice.")] if required else []
    key = inv.po_number.strip().upper()
    po = pos.get(key)
    if not po:
        return [Issue("High", "PO_NOT_FOUND", f"PO {inv.po_number} is not in the PO register.")]
    out = []
    if po["vendor_gstin"] != normalise(inv.supplier_gstin):
        out.append(Issue("High", "PO_VENDOR_MISMATCH", f"PO {inv.po_number} was issued to a different supplier."))
    remaining = po["po_value"] - po["billed_so_far"] - billed_in_batch.get(key, 0.0)
    if inv.taxable_value is not None and inv.taxable_value > remaining + 0.01:
        over = inv.taxable_value - remaining
        pct = over / po["po_value"] * 100 if po["po_value"] else 100
        sev = "Medium" if pct <= 5.0 else "High"
        out.append(Issue(sev, "PO_EXCEEDED", f"Invoice taxable value {inv.taxable_value:,.2f} exceeds the PO balance "
                         f"{remaining:,.2f} by {over:,.2f} ({pct:.1f}% of PO value)."))
    return out


def compute_msme(inv: Invoice, vendor: Optional[dict], cfg: Config):
    """Return (issues, statutory deadline). Applies to Micro and Small suppliers only."""
    cat = (vendor or {}).get("msme_category", "").strip().title()
    if cat not in ("Micro", "Small", "Medium") or not inv.invoice_date:
        return [], None
    if cat == "Medium":
        return [Issue("Info", "MSME_MEDIUM", "Medium enterprise: the 15/45-day limit and s.43B(h) do not apply.")], None
    agreed = int((vendor or {}).get("msme_credit_days") or 0)
    limit = min(45, agreed) if agreed > 0 else 15
    deadline = inv.invoice_date + timedelta(days=limit)
    out = []
    terms = inv.payment_terms_days
    if terms is not None and terms > limit:
        out.append(Issue("Medium", "MSME_TERMS", f"{cat} enterprise: invoice allows {terms} days but the limit for "
                         f"this vendor is {limit} days. Pay by {deadline:%d-%b-%Y}."))
    elif terms is None:
        out.append(Issue("Info", "MSME_NO_TERMS", f"{cat} enterprise, no terms on invoice: pay by "
                         f"{deadline:%d-%b-%Y} ({limit} days)."))
    if cfg.as_of > deadline:
        out.append(Issue("Medium", "MSME_OVERDUE", f"Past the MSME limit ({deadline:%d-%b-%Y}). If still unpaid at "
                         "year-end the expense is disallowed under s.43B(h) (s.37(2)(g), 2025 Act); MSMED Act "
                         "interest may also apply."))
    return out, deadline


def compute_tds(inv: Invoice, vendor: Optional[dict]):
    """Return (issues, label, rate %, amount). Base = taxable value (GST shown separately)."""
    if not vendor or inv.taxable_value is None:
        return [], "", 0.0, 0.0
    cat = vendor.get("tds_category", "").strip().upper()
    rule = TDS_RULES.get(cat)
    if not rule:
        return [], "", 0.0, 0.0
    out: List[Issue] = []
    ytd = float(vendor.get("ytd_paid") or 0)
    base = inv.taxable_value
    single_hit = rule["single"] is not None and base > rule["single"]
    cumulative = ytd + base
    agg_hit = rule["aggregate"] is not None and cumulative > rule["aggregate"]
    if not (single_hit or agg_hit):
        out.append(Issue("Info", "TDS_BELOW_THRESHOLD", f"{rule['label']}: below the TDS threshold this year "
                         f"(paid so far {ytd:,.0f} + this invoice {base:,.0f})."))
        return out, rule["label"], 0.0, 0.0
    individual = vendor.get("entity_type", "").lower().startswith(("ind", "huf"))
    rate = rule["rate_individual"] if individual else rule["rate_other"]
    pan = vendor.get("pan", "").strip()
    if not pan:
        out.append(Issue("Medium", "PAN_MISSING", "PAN not in vendor master: a higher TDS rate (typically 20%) "
                         "may apply. Obtain the PAN before payment."))
    amount = float(round(base * rate / 100))  # TDS rounded to the nearest rupee
    out.append(Issue("Info", "TDS", f"{rule['label']} {rule['ref']}: deduct {rate:g}% on {base:,.2f} = {amount:,.0f}."))
    if rule["aggregate"] is not None and 0 < ytd <= rule["aggregate"] < cumulative and not single_hit:
        out.append(Issue("Info", "TDS_THRESHOLD_CROSSED", "This invoice takes the vendor past the annual threshold. "
                         "Tax is generally deductible on the whole amount including earlier payments; this tool "
                         "deducts on this invoice only, so adjust manually."))
    return out, rule["label"], rate, amount


# ------------------------------------------------------------------ batch

def decide(issues: List[Issue]) -> str:
    if any(i.severity == "High" for i in issues):
        return "HOLD"
    if any(i.severity == "Medium" for i in issues):
        return "REVIEW"
    return "APPROVE"


def process_batch(invoices: List[Invoice], vendors: Dict[str, dict], pos: Dict[str, dict],
                  history: set, cfg: Config) -> List[Result]:
    """Run every check on every invoice. Invoices are processed in date order so PO balances
    and duplicate detection are consistent."""
    ordered = sorted(invoices, key=lambda i: (i.invoice_date or date.max, i.invoice_no or ""))
    seen: set = set()
    billed: Dict[str, float] = {}
    results: List[Result] = []
    for inv in ordered:
        vendor = vendors.get(normalise(inv.supplier_gstin))
        issues: List[Issue] = []
        issues += check_required(inv)
        issues += check_gstins(inv, cfg)
        issues += check_vendor(inv, vendors)
        issues += check_duplicate(inv, seen, history)
        issues += check_arithmetic(inv, cfg)
        issues += check_gst_type(inv, cfg)
        issues += check_gst_rate(inv)
        issues += check_dates(inv, cfg)
        issues += check_po(inv, vendor, pos, billed)
        m_issues, deadline = compute_msme(inv, vendor, cfg)
        issues += m_issues
        t_issues, t_label, t_rate, t_amt = compute_tds(inv, vendor)
        issues += t_issues

        key = (normalise(inv.supplier_gstin), norm_invoice_no(inv.invoice_no))
        if key[1]:
            seen.add(key)
        status = decide(issues)
        if inv.po_number and inv.taxable_value is not None and status != "HOLD":
            k = inv.po_number.strip().upper()          # only invoices we might pay use up PO balance
            billed[k] = billed.get(k, 0.0) + inv.taxable_value

        due = inv.due_date or (inv.invoice_date + timedelta(days=cfg.default_credit_days) if inv.invoice_date else None)
        pay_by = min(due, deadline) if (due and deadline) else (deadline or due)
        net = round(inv.total - t_amt, 2) if inv.total is not None else None
        issues.sort(key=lambda i: SEV_RANK[i.severity])
        results.append(Result(inv, issues, status, vendor, t_label, t_rate, t_amt, net, pay_by, deadline))
    return results
