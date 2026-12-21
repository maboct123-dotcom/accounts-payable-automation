"""Unit tests for each rule, built from hand-made invoices so every expected number is visible."""
from datetime import date, timedelta

import pytest

import validate as v
from extract import Invoice

SUP = "27AAAFS1111A1Z4"


def inv(**kw):
    base = dict(supplier_name="Sunrise Packaging Industries", supplier_gstin=SUP, buyer_gstin=None, invoice_no="X1",
                invoice_date=date(2026, 12, 1), due_date=date(2026, 12, 31), payment_terms_days=30,
                taxable_value=1000.0, cgst=90.0, sgst=90.0, igst=0.0, total=1180.0)
    base.update(kw)
    return Invoice(**base)


def codes(issues):
    return {i.code for i in issues}


def test_norm_invoice_no():
    assert v.norm_invoice_no("SPI/2026/0312") == v.norm_invoice_no("spi-2026-312")
    assert v.norm_invoice_no("INV0012") == v.norm_invoice_no("INV-12")
    assert v.norm_invoice_no("SPI/2026/0401") != v.norm_invoice_no("SPI/2026/0402")


def test_arithmetic_tolerance(cfg):
    assert not codes(v.check_arithmetic(inv(), cfg))
    assert not codes(v.check_arithmetic(inv(total=1180.9), cfg))            # within Rs 1 (rounding)
    assert "ARITHMETIC" in codes(v.check_arithmetic(inv(total=1181.5), cfg))
    assert "CGST_SGST_UNEQUAL" in codes(v.check_arithmetic(inv(cgst=100, sgst=80, total=1180), cfg))


def test_gst_type(cfg):
    assert not v.check_gst_type(inv(), cfg)                                         # MH supplier, MH buyer: CGST+SGST ok
    assert "GST_TYPE" in codes(v.check_gst_type(inv(cgst=0, sgst=0, igst=180), cfg))  # intra-state with IGST
    ka = inv(supplier_gstin="29AAGCB7383J1Z4")                                      # Karnataka supplier
    assert "GST_TYPE" in codes(v.check_gst_type(ka, cfg))                           # inter-state with CGST/SGST
    assert not v.check_gst_type(inv(supplier_gstin="29AAGCB7383J1Z4", cgst=0, sgst=0, igst=180), cfg)


@pytest.mark.parametrize("d,rate_tax,expect", [
    (date(2026, 12, 1), 180, None),                  # 18%
    (date(2026, 12, 1), 50, None),                   # 5%
    (date(2026, 12, 1), 400, None),                  # 40%
    (date(2026, 12, 1), 120, "GST_RATE_LEGACY"),     # 12% after 22-Sep-2025
    (date(2026, 12, 1), 280, "GST_RATE_LEGACY"),     # 28% after 22-Sep-2025
    (date(2025, 6, 1), 120, None),                   # 12% was valid before GST 2.0
    (date(2025, 6, 1), 280, None),
    (date(2026, 12, 1), 150, "GST_RATE"),            # 15%: not a slab
])
def test_gst_rate_is_date_aware(d, rate_tax, expect):
    r = v.check_gst_rate(inv(invoice_date=d, cgst=0, sgst=0, igst=rate_tax))
    assert (r[0].code if r else None) == expect


def test_dates(cfg):
    assert "DATE_FUTURE" in codes(v.check_dates(inv(invoice_date=cfg.as_of + timedelta(days=1)), cfg))
    assert "DATE_STALE" in codes(v.check_dates(inv(invoice_date=cfg.as_of - timedelta(days=181)), cfg))
    assert not v.check_dates(inv(invoice_date=cfg.as_of - timedelta(days=180)), cfg)
    assert "DUE_BEFORE_INVOICE" in codes(v.check_dates(inv(due_date=date(2026, 11, 1)), cfg))


def test_buyer_gstin(cfg):
    assert "BUYER_GSTIN_MISSING" in codes(v.check_gstins(inv(buyer_gstin=None), cfg))
    assert "BUYER_GSTIN_MISMATCH" in codes(v.check_gstins(inv(buyer_gstin="29AAGCB7383J1Z4"), cfg))
    assert not v.check_gstins(inv(buyer_gstin=cfg.buyer_gstin), cfg)


def test_required_fields():
    assert "MISSING_FIELDS" in codes(v.check_required(inv(invoice_no=None, total=None)))
    assert not v.check_required(inv())


def test_duplicates():
    key = (SUP, v.norm_invoice_no("X1"))
    assert "DUPLICATE" in codes(v.check_duplicate(inv(), set(), {key}))
    assert "DUPLICATE" in codes(v.check_duplicate(inv(), {key}, set()))
    assert not v.check_duplicate(inv(invoice_no="X2"), {key}, {key})


def test_po_rules(vendors):
    vend = vendors[SUP]
    pos = {"PO-9": dict(vendor_gstin=SUP, po_value=1000.0, billed_so_far=0.0)}
    assert not v.check_po(inv(po_number="PO-9"), vend, pos, {})
    assert codes(v.check_po(inv(po_number="PO-9", taxable_value=1040), vend, pos, {})) == {"PO_EXCEEDED"}
    assert v.check_po(inv(po_number="PO-9", taxable_value=1040), vend, pos, {})[0].severity == "Medium"   # 4% over
    assert v.check_po(inv(po_number="PO-9", taxable_value=1100), vend, pos, {})[0].severity == "High"     # 10% over
    assert "PO_NOT_FOUND" in codes(v.check_po(inv(po_number="PO-X"), vend, pos, {}))
    assert "PO_MISSING" in codes(v.check_po(inv(po_number=None), vend, pos, {}))
    assert "PO_EXCEEDED" in codes(v.check_po(inv(po_number="PO-9", taxable_value=600), vend, pos, {"PO-9": 500.0}))
    other = {"PO-9": dict(vendor_gstin="29AAGCB7383J1Z4", po_value=1000.0, billed_so_far=0.0)}
    assert "PO_VENDOR_MISMATCH" in codes(v.check_po(inv(po_number="PO-9"), vend, other, {}))


def test_msme_limits(cfg):
    small = dict(msme_category="Small", msme_credit_days="45")
    micro = dict(msme_category="Micro", msme_credit_days="")
    medium = dict(msme_category="Medium", msme_credit_days="")
    i = inv(invoice_date=date(2026, 12, 1), payment_terms_days=60)
    issues, dl = v.compute_msme(i, small, cfg)
    assert dl == date(2027, 1, 15) and "MSME_TERMS" in codes(issues)          # 1-Dec + 45 days
    issues, dl = v.compute_msme(inv(payment_terms_days=15), micro, cfg)
    assert dl == date(2026, 12, 16) and "MSME_TERMS" not in codes(issues)     # no written agreement: 15 days
    issues, dl = v.compute_msme(inv(invoice_date=date(2026, 10, 1)), micro, cfg)
    assert "MSME_OVERDUE" in codes(issues)                                    # as-of 20-Dec is past 16-Oct
    issues, dl = v.compute_msme(i, medium, cfg)
    assert dl is None and codes(issues) == {"MSME_MEDIUM"}
    assert v.compute_msme(i, None, cfg) == ([], None)
    big_agreement = dict(msme_category="Small", msme_credit_days="90")        # agreement cannot exceed 45
    assert v.compute_msme(i, big_agreement, cfg)[1] == date(2027, 1, 15)


def test_tds_professional_threshold_and_rate():
    vend = dict(tds_category="PROFESSIONAL", entity_type="Other", ytd_paid="0", pan="AAAFP3333C")
    _, label, rate, amt = v.compute_tds(inv(taxable_value=80000), vend)
    assert (rate, amt) == (10.0, 8000.0)
    _, _, rate, amt = v.compute_tds(inv(taxable_value=40000), vend)            # below 50,000
    assert (rate, amt) == (0.0, 0.0)
    vend["ytd_paid"] = "30000"                                                 # cumulative 70,000 > 50,000
    issues, _, rate, amt = v.compute_tds(inv(taxable_value=40000), vend)
    assert amt == 4000.0 and "TDS_THRESHOLD_CROSSED" in codes(issues)


def test_tds_contractor_rates_single_and_aggregate():
    base = dict(tds_category="CONTRACTOR", ytd_paid="0", pan="AAAFM4444D")
    assert v.compute_tds(inv(taxable_value=40000), dict(base, entity_type="Other"))[3] == 800.0         # 2%, single > 30k
    assert v.compute_tds(inv(taxable_value=40000), dict(base, entity_type="Individual_HUF"))[3] == 400.0  # 1%
    assert v.compute_tds(inv(taxable_value=20000), dict(base, entity_type="Other"))[3] == 0.0           # below both
    assert v.compute_tds(inv(taxable_value=20000), dict(base, entity_type="Other", ytd_paid="90000"))[3] == 400.0  # 110k > 1L


def test_tds_pan_missing_and_rounding():
    vend = dict(tds_category="PROFESSIONAL", entity_type="Other", ytd_paid="0", pan="")
    issues, _, _, amt = v.compute_tds(inv(taxable_value=50001.5), vend)
    assert "PAN_MISSING" in codes(issues) and amt == 5000.0                    # 5000.15 rounded to nearest rupee


def test_decide():
    assert v.decide([]) == "APPROVE"
    assert v.decide([v.Issue("Info", "x", "")]) == "APPROVE"
    assert v.decide([v.Issue("Medium", "x", "")]) == "REVIEW"
    assert v.decide([v.Issue("Medium", "x", ""), v.Issue("High", "y", "")]) == "HOLD"
