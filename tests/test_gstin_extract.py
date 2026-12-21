from datetime import date

import pytest

import extract as ex
import gstin as g


@pytest.mark.parametrize("val", ["27AAPFU0939F1ZV", "29AAGCB7383J1Z4"])
def test_known_valid_gstins(val):
    assert g.validate_gstin(val) == (True, "")


def test_gstin_failures():
    assert g.validate_gstin("27AAPFU0939F1ZX")[0] is False          # wrong check digit
    assert "check digit" in g.validate_gstin("27AAPFU0939F1ZX")[1].lower()
    assert g.validate_gstin("27AAPFU0939F1Z")[1].startswith("GSTIN has 14")
    assert g.validate_gstin("")[1] == "GSTIN missing"
    assert g.validate_gstin("99XXXXX0000X1Z1")[0] is False          # bad structure
    assert g.validate_gstin("  27aapfu0939f1zv ")[0] is True        # spaces / case tolerated


def test_make_gstin_roundtrip_and_state():
    gs = g.make_gstin("29", "ABCDE1234F")
    assert g.validate_gstin(gs)[0] and g.state_code(gs) == "29"


def test_parse_style_a():
    t = ("Supplier: Test Co\nSupplier GSTIN: 27AAPFU0939F1ZV\nBuyer GSTIN: 29AAGCB7383J1Z4\nInvoice No: SPI/2026/0312\n"
         "Invoice Date: 05-12-2026\nDue Date: 04-01-2027\nPO No: PO-1001\nTaxable Value 1,00,000.00\n"
         "CGST @ 9% 9,000.00\nSGST @ 9% 9,000.00\nGrand Total 1,18,000.00")
    i = ex.parse_invoice(t)
    assert (i.supplier_name, i.invoice_no, i.po_number) == ("Test Co", "SPI/2026/0312", "PO-1001")
    assert i.invoice_date == date(2026, 12, 5) and i.due_date == date(2027, 1, 4)
    assert (i.taxable_value, i.cgst, i.sgst, i.igst, i.total) == (100000.0, 9000.0, 9000.0, 0.0, 118000.0)
    assert i.payment_terms_days == 30


def test_parse_style_b_terms_and_rs_prefix():
    t = ("Supplier Name: X Ltd\nSupplier GSTIN: 27AAPFU0939F1ZV\nInvoice Number: A-9\nInvoice Date: 15 Nov 2026\n"
         "Payment Terms: Net 45 days\nTaxable Amount Rs. 2,500.00\nIGST 18% Rs. 450.00\nTotal Invoice Value Rs. 2,950.00")
    i = ex.parse_invoice(t)
    assert i.due_date == date(2026, 12, 30) and i.igst == 450.0 and i.total == 2950.0 and i.po_number is None


def test_missing_fields_stay_none_not_guessed():
    i = ex.parse_invoice("Some random text with no invoice fields")
    assert i.invoice_no is None and i.taxable_value is None and i.total is None and i.invoice_date is None


def test_dates_formats():
    for s in ["05-12-2026", "05/12/2026", "5 Dec 2026", "5 December 2026", "2026-12-05", "Dec 5, 2026", "5th Dec 2026"]:
        assert ex.parse_date(s) == date(2026, 12, 5), s
