"""Turn results into tables and an Excel workbook (Summary, AP Register, Exceptions,
Payment Schedule, TDS Summary)."""
from __future__ import annotations

import io
from typing import List

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from validate import Result

FILL = {"APPROVE": "C6EFCE", "REVIEW": "FFEB9C", "HOLD": "FFC7CE"}


def register_df(results: List[Result]) -> pd.DataFrame:
    rows = []
    for r in results:
        i = r.invoice
        top = [x for x in r.issues if x.severity != "Info"]
        rows.append({
            "Status": r.status, "File": i.source_file, "Supplier": (r.vendor or {}).get("name") or i.supplier_name,
            "Supplier GSTIN": i.supplier_gstin, "Invoice No": i.invoice_no, "Invoice Date": i.invoice_date,
            "PO No": i.po_number, "Taxable Value": i.taxable_value, "CGST": i.cgst, "SGST": i.sgst, "IGST": i.igst,
            "Invoice Total": i.total, "TDS Nature": r.tds_label or None, "TDS Rate %": r.tds_rate or None,
            "TDS Amount": r.tds_amount or None, "Net Payable": r.net_payable, "Pay By": r.pay_by,
            "Issues": len(top), "Key Issues": "; ".join(f"{x.code}" for x in top),
        })
    return pd.DataFrame(rows)


def exceptions_df(results: List[Result]) -> pd.DataFrame:
    rows = [{"Status": r.status, "Invoice No": r.invoice.invoice_no, "Supplier": r.invoice.supplier_name,
             "Severity": x.severity, "Check": x.code, "Detail": x.message, "File": r.invoice.source_file}
            for r in results for x in r.issues]
    return pd.DataFrame(rows)


def schedule_df(results: List[Result]) -> pd.DataFrame:
    """Payments we can release: APPROVE and REVIEW (flagged) invoices, earliest pay-by first."""
    rows = [{"Pay By": r.pay_by, "Supplier": (r.vendor or {}).get("name") or r.invoice.supplier_name,
             "Invoice No": r.invoice.invoice_no, "Net Payable": r.net_payable, "TDS to Deposit": r.tds_amount or 0.0,
             "Status": r.status, "MSME Deadline": r.msme_deadline} for r in results if r.status != "HOLD"]
    df = pd.DataFrame(rows)
    return df.sort_values(["Pay By", "Supplier"]).reset_index(drop=True) if not df.empty else df


def tds_df(results: List[Result]) -> pd.DataFrame:
    rows = [{"Supplier": (r.vendor or {}).get("name") or r.invoice.supplier_name, "Invoice No": r.invoice.invoice_no,
             "Nature": r.tds_label, "Base (taxable value)": r.invoice.taxable_value, "Rate %": r.tds_rate,
             "TDS": r.tds_amount, "Status": r.status} for r in results if r.tds_amount]
    return pd.DataFrame(rows)


def summary_df(results: List[Result]) -> pd.DataFrame:
    def tot(status, col):
        return sum((getattr(r, col) if col != "total" else r.invoice.total) or 0 for r in results if r.status == status)
    rows = []
    for s in ("APPROVE", "REVIEW", "HOLD"):
        rows.append({"Status": s, "Invoices": sum(r.status == s for r in results),
                     "Invoice value": round(tot(s, "total"), 2), "TDS": round(tot(s, "tds_amount"), 2),
                     "Net payable": round(tot(s, "net_payable"), 2)})
    return pd.DataFrame(rows)


def to_excel(results: List[Result], as_of, buyer_gstin: str) -> bytes:
    buf = io.BytesIO()
    sheets = {"Summary": summary_df(results), "AP Register": register_df(results),
              "Exceptions": exceptions_df(results), "Payment Schedule": schedule_df(results),
              "TDS Summary": tds_df(results)}
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        for name, df in sheets.items():
            df.to_excel(xw, sheet_name=name, index=False, startrow=2 if name == "Summary" else 0)
        ws = xw.sheets["Summary"]
        ws["A1"] = f"AP batch summary, as of {as_of:%d-%b-%Y}, company GSTIN {buyer_gstin}"
        ws["A1"].font = Font(bold=True)
        for name, ws in xw.sheets.items():
            hdr_row = 3 if name == "Summary" else 1
            for c in ws[hdr_row]:
                c.font = Font(bold=True, color="FFFFFF")
                c.fill = PatternFill("solid", fgColor="305496")
                c.alignment = Alignment(wrap_text=True, vertical="center")
            for col in ws.columns:
                letter = get_column_letter(col[0].column)
                width = max((len(str(c.value)) for c in col if c.value is not None and c.row >= hdr_row), default=8)
                ws.column_dimensions[letter].width = min(max(width + 2, 10), 60)
            ws.freeze_panes = ws.cell(row=hdr_row + 1, column=1)
            for row in ws.iter_rows(min_row=hdr_row + 1):
                for c in row:
                    if isinstance(c.value, float):
                        c.number_format = "#,##0.00"
                    if hasattr(c.value, "year"):
                        c.number_format = "DD-MMM-YYYY"
                    if c.value in FILL:
                        c.fill = PatternFill("solid", fgColor=FILL[c.value])
    return buf.getvalue()
