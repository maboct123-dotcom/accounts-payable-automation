"""Create the FICTIONAL sample data: vendor master, PO register, history, and 11 invoice PDFs.

All companies, PANs and GSTINs are invented (GSTIN check digits are computed so they
pass validation). Each invoice demonstrates one scenario. Run:  python generate_samples.py
"""
import json
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from gstin import make_gstin

ROOT = Path(__file__).parent
INV_DIR, DATA = ROOT / "sample_invoices", ROOT / "data"
INV_DIR.mkdir(exist_ok=True)
DATA.mkdir(exist_ok=True)

BUYER = dict(name="Demo Buyer Pvt Ltd", gstin=make_gstin("27", "AABCD1234E"))
V = {  # key -> master record (fictional)
    "sun": dict(name="Sunrise Packaging Industries", gstin=make_gstin("27", "AAAFS1111A"), pan="AAAFS1111A",
                msme_category="", msme_credit_days="", tds_category="", entity_type="Other", ytd_paid=0, po_required="Y"),
    "kav": dict(name="Kaveri Precision Tools", gstin=make_gstin("29", "AAAFK2222B"), pan="AAAFK2222B",
                msme_category="Small", msme_credit_days=45, tds_category="", entity_type="Other", ytd_paid=0, po_required="Y"),
    "pat": dict(name="Patel and Co Chartered Accountants", gstin=make_gstin("24", "AAAFP3333C"), pan="AAAFP3333C",
                msme_category="", msme_credit_days="", tds_category="PROFESSIONAL", entity_type="Other", ytd_paid=0, po_required="N"),
    "met": dict(name="Metro Logistics Services", gstin=make_gstin("27", "AAAFM4444D"), pan="AAAFM4444D",
                msme_category="", msme_credit_days="", tds_category="CONTRACTOR", entity_type="Other", ytd_paid=120000, po_required="Y"),
    "bri": dict(name="Bright Office Supplies", gstin=make_gstin("27", "AAAFB5555E"), pan="AAAFB5555E",
                msme_category="Micro", msme_credit_days="", tds_category="", entity_type="Other", ytd_paid=0, po_required="Y"),
}
UNKNOWN = dict(name="Ganga Stationers", gstin=make_gstin("09", "AAAFG6666F"))  # NOT in vendor master

pd.DataFrame([{**v, "gstin": v["gstin"]} for v in V.values()])[
    ["gstin", "name", "pan", "msme_category", "msme_credit_days", "tds_category", "entity_type", "ytd_paid", "po_required"]
].to_csv(DATA / "vendor_master.csv", index=False)
pd.DataFrame([
    ("PO-1001", V["sun"]["gstin"], 300000, 0), ("PO-1002", V["kav"]["gstin"], 300000, 0),
    ("PO-1003", V["bri"]["gstin"], 40000, 0), ("PO-1004", V["met"]["gstin"], 58000, 0),
], columns=["po_number", "vendor_gstin", "po_value", "billed_so_far"]).to_csv(DATA / "po_register.csv", index=False)
pd.DataFrame([(V["sun"]["gstin"], "SPI/2026/0312")], columns=["vendor_gstin", "invoice_no"]).to_csv(
    DATA / "processed_invoices.csv", index=False)
(DATA / "company.json").write_text(json.dumps(BUYER, indent=2))


def d(s):
    return date.fromisoformat(s)


# scenario list: (file, vendor key or UNKNOWN, style, invoice_no, date, terms/due, po, taxable, gst rate, overrides)
INVOICES = [
    ("01_clean_intrastate.pdf", "sun", "A", "SPI/2026/0401", "2026-12-05", ("due", "2027-01-04"), "PO-1001", 100000, 18, {}),
    ("02_duplicate_invoice.pdf", "sun", "A", "SPI-2026-312", "2026-11-20", ("due", "2026-12-20"), "PO-1001", 40000, 18, {}),
    ("03_msme_terms_too_long.pdf", "kav", "B", "KPT/118", "2026-11-15", ("net", 60), "PO-1002", 250000, 18, {"type": "igst"}),
    ("04_professional_fee_tds.pdf", "pat", "B", "PCA/2026/77", "2026-12-10", ("net", 30), None, 80000, 18, {"type": "igst"}),
    ("05_gstin_typo.pdf", "met", "A", "MLS/5561", "2026-12-01", ("due", "2026-12-31"), "PO-1004", 30000, 18, {"gstin_typo": True}),
    ("06_total_wrong.pdf", "sun", "A", "SPI/2026/0402", "2026-12-08", ("due", "2027-01-07"), "PO-1001", 50000, 18, {"total_delta": 500}),
    ("07_wrong_gst_type.pdf", "bri", "B", "BOS/990", "2026-12-12", ("net", 30), "PO-1003", 20000, 18, {"type": "igst"}),
    ("08_po_slightly_exceeded.pdf", "met", "A", "MLS/5570", "2026-12-14", ("due", "2027-01-13"), "PO-1004", 60000, 18, {}),
    ("09_unknown_vendor_old_slab.pdf", UNKNOWN, "B", "GS/2026/45", "2026-12-09", ("net", 30), None, 10000, 12, {"type": "igst"}),
    ("10_micro_compliant.pdf", "bri", "A", "BOS/1001", "2026-12-16", ("due", "2026-12-31"), "PO-1003", 15000, 18, {}),
    ("11_clean_second_billing.pdf", "sun", "B", "SPI/2026/0410", "2026-12-17", ("net", 30), "PO-1001", 75000, 18, {}),
]


def build(row):
    fn, vk, style, no, dt, terms, po, taxable, rate, ov = row
    v = UNKNOWN if vk == "UNKNOWN" else (vk if isinstance(vk, dict) else V[vk])
    gst = v["gstin"]
    if ov.get("gstin_typo"):  # swap two characters so the check digit fails
        gst = gst[:5] + gst[6] + gst[5] + gst[7:]
    tax = round(taxable * rate / 100, 2)
    igst = tax if ov.get("type") == "igst" else 0.0
    half = 0.0 if igst else round(tax / 2, 2)
    total = round(taxable + tax + ov.get("total_delta", 0), 2)
    f = lambda x: f"{x:,.2f}"
    ss = getSampleStyleSheet()
    s = [Paragraph("TAX INVOICE", ss["Title"]), Paragraph("FICTIONAL SAMPLE: invented data for software demonstration", ss["Italic"]),
         Spacer(1, 0.3 * cm)]
    if style == "A":
        lines = [f"Supplier: {v['name']}", f"Supplier GSTIN: {gst}", f"Buyer GSTIN: {BUYER['gstin']}",
                 f"Invoice No: {no}", f"Invoice Date: {d(dt):%d-%m-%Y}"]
        lines.append(f"Due Date: {d(terms[1]):%d-%m-%Y}" if terms[0] == "due" else f"Payment Terms: Net {terms[1]} days")
        if po:
            lines.append(f"PO No: {po}")
        lines += ["Description: Goods and services supplied as per order"]
        rows = [["Taxable Value", f(taxable)]]
        if igst:
            rows.append([f"IGST @ {rate}%", f(igst)])
        else:
            rows += [[f"CGST @ {rate / 2:g}%", f(half)], [f"SGST @ {rate / 2:g}%", f(half)]]
        rows.append(["Grand Total", f(total)])
    else:  # style B: different labels and Rs. prefix
        lines = [f"Supplier Name: {v['name']}", f"Supplier GSTIN: {gst}", f"Bill To GSTIN: {BUYER['gstin']}",
                 f"Invoice Number: {no}", f"Invoice Date: {d(dt):%d %b %Y}"]
        lines.append(f"Due Date: {d(terms[1]):%d %b %Y}" if terms[0] == "due" else f"Payment Terms: Net {terms[1]} days")
        if po:
            lines.append(f"Purchase Order No: {po}")
        lines += ["Description: Services and supplies as per agreement"]
        rows = [["Taxable Amount", "Rs. " + f(taxable)]]
        if igst:
            rows.append([f"IGST {rate}%", "Rs. " + f(igst)])
        else:
            rows += [[f"CGST {rate / 2:g}%", "Rs. " + f(half)], [f"SGST {rate / 2:g}%", "Rs. " + f(half)]]
        rows.append(["Total Invoice Value", "Rs. " + f(total)])
    for l in lines:
        s.append(Paragraph(l, ss["BodyText"]))
    s.append(Spacer(1, 0.4 * cm))
    t = Table(rows, colWidths=[8 * cm, 5 * cm], hAlign="LEFT")
    t.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), "Helvetica", 10), ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                           ("FONT", (0, -1), (-1, -1), "Helvetica-Bold", 10), ("LINEABOVE", (0, -1), (-1, -1), 0.5, "black")]))
    s.append(t)
    SimpleDocTemplate(str(INV_DIR / fn), pagesize=A4, title=f"Invoice {no}").build(s)


for row in INVOICES:
    build(row)
print(f"Wrote {len(INVOICES)} invoices to {INV_DIR} and data files to {DATA}")
print("Buyer GSTIN:", BUYER["gstin"])
