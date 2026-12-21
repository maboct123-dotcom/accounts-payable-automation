"""End-to-end: the 11 sample invoices must produce exactly the intended decisions and amounts."""
import io

import pandas as pd
import pytest

import export

EXPECTED = {
    "01_clean_intrastate": "APPROVE", "02_duplicate_invoice": "HOLD", "03_msme_terms_too_long": "REVIEW",
    "04_professional_fee_tds": "APPROVE", "05_gstin_typo": "HOLD", "06_total_wrong": "HOLD",
    "07_wrong_gst_type": "HOLD", "08_po_slightly_exceeded": "REVIEW", "09_unknown_vendor_old_slab": "HOLD",
    "10_micro_compliant": "APPROVE", "11_clean_second_billing": "APPROVE",
}
KEY_CODE = {
    "02_duplicate_invoice": "DUPLICATE", "03_msme_terms_too_long": "MSME_TERMS", "05_gstin_typo": "GSTIN_INVALID",
    "06_total_wrong": "ARITHMETIC", "07_wrong_gst_type": "GST_TYPE", "08_po_slightly_exceeded": "PO_EXCEEDED",
    "09_unknown_vendor_old_slab": "VENDOR_UNKNOWN",
}


def test_all_eleven_extracted(batch):
    assert len(batch) == 11
    for r in batch.values():
        i = r.invoice
        assert i.invoice_no and i.invoice_date and i.taxable_value and i.total and i.supplier_gstin


@pytest.mark.parametrize("name,status", EXPECTED.items())
def test_decision(batch, name, status):
    assert batch[name].status == status


@pytest.mark.parametrize("name,code", KEY_CODE.items())
def test_key_issue_detected(batch, name, code):
    assert code in {i.code for i in batch[name].issues}


def test_clean_invoices_have_no_problem_issues(batch):
    for n in ("01_clean_intrastate", "10_micro_compliant", "11_clean_second_billing"):
        assert [i for i in batch[n].issues if i.severity != "Info"] == []


def test_hand_computed_amounts(batch):
    assert batch["01_clean_intrastate"].invoice.total == 118000.0          # 100,000 + 18%
    r = batch["04_professional_fee_tds"]                                    # 80,000 + 18% = 94,400; TDS 10% of 80,000
    assert (r.invoice.total, r.tds_amount, r.net_payable) == (94400.0, 8000.0, 86400.0)
    r = batch["08_po_slightly_exceeded"]                                    # 60,000 + 18% = 70,800; TDS 2% of 60,000
    assert (r.invoice.total, r.tds_amount, r.net_payable) == (70800.0, 1200.0, 69600.0)


def test_pay_by_dates(batch):
    from datetime import date
    assert batch["03_msme_terms_too_long"].pay_by == date(2026, 12, 30)     # 15-Nov + 45 days beats 60-day terms
    assert batch["07_wrong_gst_type"].msme_deadline == date(2026, 12, 27)   # micro, 12-Dec + 15 days
    assert batch["01_clean_intrastate"].pay_by == date(2027, 1, 4)


def test_held_invoices_do_not_use_po_balance(batch):
    # invoice 05 (held, 30,000 on PO-1004) must not eat the PO: 60,000 vs 58,000 is a 3.4% overrun, not 55%
    msg = [i.message for i in batch["08_po_slightly_exceeded"].issues if i.code == "PO_EXCEEDED"][0]
    assert "2,000.00" in msg


def test_summary_totals(batch):
    s = export.summary_df(list(batch.values())).set_index("Status")
    assert s.loc["APPROVE", "Invoices"] == 4 and s.loc["APPROVE", "Invoice value"] == 318600.0
    assert s.loc["REVIEW", "Invoices"] == 2 and s.loc["REVIEW", "Net payable"] == 364600.0
    assert s.loc["HOLD", "Invoices"] == 5 and s.loc["HOLD", "Invoice value"] == 176900.0


def test_schedule_excludes_hold_and_is_sorted(batch):
    sch = export.schedule_df(list(batch.values()))
    assert set(sch.Status) == {"APPROVE", "REVIEW"} and len(sch) == 6
    assert list(sch["Pay By"]) == sorted(sch["Pay By"])
    assert sch["Net Payable"].sum() == 675200.0


def test_excel_has_five_sheets(batch, company):
    from conftest import AS_OF
    xl = pd.ExcelFile(io.BytesIO(export.to_excel(list(batch.values()), AS_OF, company["gstin"])))
    assert xl.sheet_names == ["Summary", "AP Register", "Exceptions", "Payment Schedule", "TDS Summary"]
    assert len(pd.read_excel(xl, "AP Register")) == 11
