# Accounts Payable Automation
# ABINESH MELAPURAM, LEVEL 2, Batch no 130
## Membership No - 221672
**AICA Level-2 capstone project.** Upload supplier invoice PDFs. The tool reads each invoice, runs the checks an AP accountant does by hand, and returns a decision for every invoice:

| Decision | Meaning |
|---|---|
| 🟢 **APPROVE** | All checks passed: ready for payment approval |
| 🟠 **REVIEW** | A medium-risk point needs a person's eye (e.g. MSME terms too long, small PO overrun) |
| 🔴 **HOLD** | Do not pay yet (duplicate, invalid GSTIN, wrong total, wrong GST type, unknown vendor...) |

It also produces a **payment schedule** (earliest pay-by date first), the **TDS to deduct and deposit**, and an **Excel workbook** for the file.

> A decision-support tool: a person still approves every payment. It is not a substitute for professional judgement.

---

## Run it

Needs Python 3.10 or newer (python.org). In a terminal, inside this folder:

**Mac**
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
```
**Windows (PowerShell)**
```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```
The browser opens at http://localhost:8501. Tick **"Use the 11 fictional sample invoices"** (ticked by default), or upload your own PDFs in the sidebar. Run the tests with `python -m pytest -q` (55 tests).

---

## What it checks

| # | Check | Result if it fails |
|---|---|---|
| 1 | **Fields readable**: GSTIN, invoice no., date, taxable value, total | High |
| 2 | **Supplier GSTIN valid**: format, state code and the mod-36 check digit (catches typos) | High |
| 3 | **Billed to our GSTIN** (else input tax credit at risk) | High / Medium |
| 4 | **Vendor master**: known supplier, name matches | High / Medium |
| 5 | **Duplicate invoice**: same supplier + invoice number, in this batch or already processed (`INV/2026/0312` = `inv-2026-312`) | High |
| 6 | **Arithmetic**: taxable + GST = total (±₹1); CGST = SGST | High / Medium |
| 7 | **GST type**: intra-state needs CGST+SGST, inter-state needs IGST (from the two GSTIN state codes) | High |
| 8 | **GST rate**: effective rate must be a valid slab *for the invoice date* (12% / 28% flagged after 22-Sep-2025) | Medium |
| 9 | **Dates**: not in the future, not stale (>180 days), due date after invoice date | High / Medium |
| 10 | **PO match**: PO exists, belongs to this supplier, balance not exceeded (≤5% over = Medium, more = High) | Medium / High |
| 11 | **MSME payment deadline**: Micro/Small suppliers must be paid in 15 days, or up to 45 days if agreed in writing; terms that are too long are flagged and the pay-by date is capped | Medium |
| 12 | **TDS**: professional / technical / contractor payments, with annual thresholds, rate by entity type, on taxable value excluding GST, rounded to the rupee | Info (amount) |

Anything not matching a rule is left alone, and anything the tool cannot read is reported as missing, never guessed.

## How it works

```
 invoice PDFs ─► extract.py ─► validate.py ─► export.py / app.py
 (pdfplumber)    read labels    12 checks     Excel workbook,
                 with regex     + decision     dashboard, schedule
                                   ▲
         data/vendor_master.csv · po_register.csv · processed_invoices.csv
```

| File | Role |
|---|---|
| `extract.py` | Reads supplier, GSTINs, invoice no., dates, payment terms, PO, taxable value, CGST/SGST/IGST and total. Handles different label styles and date formats. |
| `gstin.py` | GSTIN format and check-digit validation, state names. |
| `validate.py` | One small function per check, all arithmetic in plain Python; `process_batch` runs them and decides APPROVE / REVIEW / HOLD. |
| `export.py` | Five-sheet Excel workbook: Summary, AP Register, Exceptions, Payment Schedule, TDS Summary. |
| `app.py` | Streamlit interface. |
| `generate_samples.py` | Recreates the fictional master data and 11 sample invoices. |
| `tests/` | 55 automated tests. |

## Master data (CSV, editable)

- `vendor_master.csv`: gstin, name, pan, `msme_category` (Micro/Small/Medium/blank), `msme_credit_days` (days agreed in writing), `tds_category` (PROFESSIONAL / TECHNICAL / CONTRACTOR / blank), `entity_type` (Individual_HUF / Other), `ytd_paid` (amount paid or credited this year, for TDS thresholds), `po_required` (Y/N)
- `po_register.csv`: po_number, vendor_gstin, po_value (excluding GST), billed_so_far
- `processed_invoices.csv`: vendor_gstin, invoice_no (already booked, for duplicate detection)

You can upload your own versions in the sidebar.

## The 11 sample invoices (fictional)

| File | Scenario | Decision |
|---|---|---|
| 01 | Clean intra-state invoice | 🟢 |
| 02 | Same invoice already processed (number written differently) | 🔴 duplicate |
| 03 | Small-enterprise supplier, 60-day terms (limit 45) | 🟠 MSME |
| 04 | Professional fees ₹80,000: TDS ₹8,000 | 🟢 net ₹86,400 |
| 05 | GSTIN typed wrongly (check digit fails) | 🔴 |
| 06 | Invoice total is ₹500 more than the parts | 🔴 |
| 07 | Same-state supplier charges IGST | 🔴 |
| 08 | Contractor, ₹60,000 vs ₹58,000 PO: TDS ₹1,200 | 🟠 PO |
| 09 | Unknown vendor, 12% GST after the slab was removed | 🔴 |
| 10 | Micro supplier paid within 15 days | 🟢 |
| 11 | Second clean billing against a PO | 🟢 |

With the as-of date 20-Dec-2026: 4 approve (₹310,600 net), 2 review (₹364,600 net), 5 hold (₹176,900). Total to release ₹675,200; TDS to deposit ₹9,200.

## Rules used (verified December 2026)

- **GST rates:** from 22-Sep-2025 the 12% and 28% slabs were removed; main rates are 5% and 18%, plus 40% on sin/luxury goods ([ClearTax](https://cleartax.in/s/next-generation-gst-reforms), [Business Standard](https://www.business-standard.com/economy/news/gst-reforms-new-rates-slab-reduction-tax-cuts-exemptions-september-22-125092200171_1.html)). The checker also accepts 0%, 0.25% and 3%.
- **TDS:** the Income-tax Act, 2025 replaced the 1961 Act from 1-Apr-2026; non-salary TDS now sits in s.393, with rates and thresholds largely unchanged ([Zoho Books guide](https://www.zoho.com/books/academy/in/taxes-and-compliance/income-tax-act-tds-tcs-updates-india.html), [TaxGuru rate chart](https://taxguru.in/Income-tax/Income-tax-act-2025-tds-rates-thresholds-compliance-ty-2026-27.html)). Used here: professional fees 10% and technical services 2% (threshold ₹50,000 a year); contractors 1% (individual/HUF) or 2% (others), threshold ₹30,000 single / ₹1,00,000 aggregate.
- **MSME:** s.43B(h) of the 1961 Act, now s.37(2)(g) of the 2025 Act, disallows the expense if a Micro or Small supplier is not paid within the s.15 MSMED Act limit (15 days, or up to 45 days if agreed in writing) ([TaxGuru: Finance Ministry reply](https://taxguru.in/income-tax/finance-ministry-clarifies-section-43bh-45-day-msme-payment-rule.html)).
- TDS is computed on the taxable value when GST is shown separately on the invoice (my understanding of CBDT Circular 23/2017; please confirm).

**Rates, thresholds and sections change. Check them against the current law before relying on the output; they are in `TDS_RULES` and the rate sets at the top of `validate.py`.**

## Limitations (please read)

- Tested end-to-end on the **fictional sample invoices only**. Real invoices differ in layout. The reader expects **text-based PDFs** (not scans or photos) with standard labels such as *Invoice No*, *Invoice Date*, *Supplier GSTIN*, *Taxable Value*, *CGST/SGST/IGST*, *Grand Total*. Anything unreadable is flagged as missing.
- One-tax-rate invoices only: invoices with several line items at different rates can trigger the "unusual GST rate" flag.
- **MSME:** the deadline is counted from the invoice date (the law counts from acceptance or deemed acceptance). Confirm the supplier's Udyam classification: medium enterprises and some registered traders are treated differently.
- **TDS:** the section is chosen by the vendor master's category, not read from the invoice. Real cases (lower-deduction certificates, 206AB-type rules, rent, multiple contracts) need judgement. When a payment crosses the annual threshold the tool deducts on that invoice only and says so.
- PO balance counts only earlier non-held invoices in the same batch, in date order.
- Does not verify GSTINs against the GST portal, check GSTR-2B, or post to Tally/ERP.
- Not tax or legal advice.

## Roadmap

OCR for scanned invoices · e-invoice (IRN/QR) check · GSTR-2B matching · Tally voucher export · bank payment file · approval workflow.

## Declaration

Original work of the participant for the AICA Level-2 capstone. All companies, GSTINs and figures in the sample data are fictional.
