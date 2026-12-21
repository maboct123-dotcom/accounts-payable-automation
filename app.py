"""Accounts Payable Automation: Streamlit app.   Run:  streamlit run app.py"""
from __future__ import annotations

import glob
import io
import json
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

import export
import extract
import validate as v

ROOT = Path(__file__).parent
DATA = ROOT / "data"
SAMPLE_DIR = ROOT / "sample_invoices"
ICON = {"APPROVE": "🟢", "REVIEW": "🟠", "HOLD": "🔴"}
SEV_ICON = {"High": "🔴", "Medium": "🟠", "Info": "🔵"}

st.set_page_config(page_title="AP Automation", page_icon="🧾", layout="wide")


@st.cache_data(show_spinner=False)
def read_invoice(data: bytes, name: str):
    return extract.extract_invoice(io.BytesIO(data), name)


def load_table(upload, default_path, **kw):
    return pd.read_csv(upload if upload else default_path, **kw)


# ----------------------------------------------------------------- sidebar
company = json.loads((DATA / "company.json").read_text())
st.sidebar.title("🧾 AP Automation")
st.sidebar.caption("Upload supplier invoice PDFs. The tool reads them, runs the checks and tells you what to pay, review or hold.")
uploads = st.sidebar.file_uploader("1. Invoice PDFs", type="pdf", accept_multiple_files=True)
use_sample = st.sidebar.checkbox("Use the 11 fictional sample invoices", value=not uploads)
st.sidebar.markdown("**Company settings**")
buyer_gstin = st.sidebar.text_input("Our GSTIN", company["gstin"])
as_of = st.sidebar.date_input("As-of date (today)", date(2026, 12, 20) if (use_sample and not uploads) else date.today())
st.sidebar.markdown("**Master data** (optional: defaults to the sample files)")
vm_up = st.sidebar.file_uploader("Vendor master CSV", type="csv")
po_up = st.sidebar.file_uploader("PO register CSV", type="csv")
hist_up = st.sidebar.file_uploader("Already-processed invoices CSV", type="csv")

files = [(u.name, u.getvalue()) for u in uploads]
if use_sample and not files:
    files = [(Path(p).name, Path(p).read_bytes()) for p in sorted(glob.glob(str(SAMPLE_DIR / "*.pdf")))]

st.title("Accounts Payable Automation")
st.caption("Reads supplier invoices, checks GST, duplicates, PO match, MSME deadlines and TDS, then gives an "
           "approve / review / hold decision and a payment schedule. A decision-support tool: a person approves the payment.")

if not files:
    st.info("Upload invoice PDFs in the sidebar, or tick the sample invoices to try it.")
    st.stop()

vendors = v.load_vendors(load_table(vm_up, DATA / "vendor_master.csv", dtype=str))
pos = v.load_pos(load_table(po_up, DATA / "po_register.csv"))
history = v.load_history(load_table(hist_up, DATA / "processed_invoices.csv", dtype=str))
invoices = [read_invoice(data, name) for name, data in files]
cfg = v.Config(buyer_gstin=buyer_gstin, as_of=as_of)
results = v.process_batch(invoices, vendors, pos, history, cfg)

summary = export.summary_df(results).set_index("Status")
tab_dash, tab_inv, tab_exc, tab_pay, tab_tds = st.tabs(
    ["Dashboard", "Invoices", "Exceptions", "Payment schedule", "TDS"])

with tab_dash:
    c = st.columns(4)
    c[0].metric("Invoices", len(results))
    c[1].metric("🟢 Approve", int(summary.loc["APPROVE", "Invoices"]), f"₹{summary.loc['APPROVE', 'Net payable']:,.0f} net")
    c[2].metric("🟠 Review", int(summary.loc["REVIEW", "Invoices"]), f"₹{summary.loc['REVIEW', 'Net payable']:,.0f} net", delta_color="off")
    c[3].metric("🔴 Hold", int(summary.loc["HOLD", "Invoices"]), f"₹{summary.loc['HOLD', 'Invoice value']:,.0f} blocked", delta_color="inverse")
    st.markdown("#### Value by decision")
    st.dataframe(summary.style.format({"Invoice value": "{:,.2f}", "TDS": "{:,.2f}", "Net payable": "{:,.2f}"}),
                 width="stretch")
    st.markdown("#### Most common problems")
    exc = export.exceptions_df(results)
    probs = exc[exc.Severity != "Info"]
    if probs.empty:
        st.success("No problems found.")
    else:
        st.bar_chart(probs.groupby("Check").size().sort_values(ascending=False))
    st.download_button("⬇️ Download Excel workbook", export.to_excel(results, as_of, buyer_gstin),
                       file_name="ap_batch_report.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

with tab_inv:
    reg = export.register_df(results)
    st.dataframe(reg.drop(columns=["File"]), width="stretch", hide_index=True)
    st.markdown("#### Invoice detail")
    for r in results:
        i = r.invoice
        label = f"{ICON[r.status]} {r.status} · {i.invoice_no or '(no number)'} · {i.supplier_name} · ₹{(i.total or 0):,.2f}"
        with st.expander(label):
            st.caption(f"File: {i.source_file}   ·   Pay by: {r.pay_by:%d-%b-%Y}" if r.pay_by else f"File: {i.source_file}")
            if not r.issues:
                st.success("All checks passed.")
            for x in r.issues:
                st.markdown(f"{SEV_ICON[x.severity]} **{x.code}**: {x.message}")
            if r.tds_amount:
                st.info(f"TDS {r.tds_amount:,.0f} → net payable ₹{r.net_payable:,.2f}")

with tab_exc:
    sev = st.multiselect("Severity", ["High", "Medium", "Info"], default=["High", "Medium"])
    ex_df = export.exceptions_df(results)
    st.dataframe(ex_df[ex_df.Severity.isin(sev)] if not ex_df.empty else ex_df, width="stretch", hide_index=True)

with tab_pay:
    st.caption("Approved and review invoices, earliest pay-by date first. Held invoices are excluded. "
               "For MSME suppliers the pay-by date is the earlier of the invoice due date and the statutory deadline.")
    sched = export.schedule_df(results)
    st.dataframe(sched, width="stretch", hide_index=True)
    if not sched.empty:
        st.metric("Total to release", f"₹{sched['Net Payable'].sum():,.2f}")

with tab_tds:
    st.caption("Indicative TDS on non-salary payments (s.393, Income-tax Act 2025), on the taxable value excluding GST. "
               "Rounded to the nearest rupee. Always verify before depositing.")
    tds = export.tds_df(results)
    if tds.empty:
        st.write("No TDS applicable in this batch.")
    else:
        st.dataframe(tds, width="stretch", hide_index=True)
        st.metric("TDS to deposit (excluding held invoices)", f"₹{tds[tds.Status != 'HOLD'].TDS.sum():,.0f}")
