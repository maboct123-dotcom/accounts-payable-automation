# 7-Day Plan: status and your checklist

**Legend:** ✅ built and tested before you received this folder (55 passing tests; app run headlessly with no errors) · 👤 you do this yourself (needs your computer, face, accounts or judgement).

## Day 1: Setup and invoice reading
- ✅ Folder structure, `requirements.txt`, `.gitignore`
- ✅ `extract.py`: reads supplier, GSTINs, invoice number, dates, payment terms, PO, taxable value, CGST/SGST/IGST, total
- ✅ `generate_samples.py`: 11 fictional invoices plus vendor master, PO register and processed-invoice history
- 👤 Install and run: Python 3.10+, then the commands in `README.md` ("Run it"). Use `python -m pip`, not plain `pip`.
- 👤 Run `python -m pytest -q`. Expect `55 passed`.

## Day 2: GSTIN and master-data checks
- ✅ `gstin.py`: format, state code and check-digit validation (verified against two known-valid GSTINs)
- ✅ Vendor-master match, buyer-GSTIN check, duplicate detection
- 👤 Open `data/vendor_master.csv` in Excel and read each column. Change one value (e.g. set Sunrise `msme_category` to `Micro`), rerun the app and watch the decisions change. You will explain this in the video.

## Day 3: Invoice checks
- ✅ Arithmetic, GST type (CGST+SGST vs IGST), date-aware GST rate, dates, PO match
- 👤 For each check, open `validate.py` and find the function. Be ready to explain, in one sentence each, *why* an accountant cares (duplicate payment, lost ITC, GST demand).

## Day 4: MSME deadlines and TDS
- ✅ MSME 15/45-day deadline and pay-by cap (s.43B(h) / s.37(2)(g)); TDS for professional, technical and contractor payments with thresholds
- 👤 Verify the rates and thresholds in `TDS_RULES` against the current law (the README lists the sources I used). If your firm uses different treatment, change the table. This is the part where your CA knowledge matters most.

## Day 5: Dashboard, schedule and Excel
- ✅ `app.py` (Dashboard, Invoices, Exceptions, Payment schedule, TDS) and `export.py` (5-sheet workbook)
- 👤 Run the app, click through every tab and download the Excel file. Open it and check that the numbers match the screen.
- 👤 Take 3–4 screenshots (Dashboard, an expanded HOLD invoice, Payment schedule, TDS) and save them in `docs/screenshots/`. Add them to the README.

## Day 6: Real-world testing, docs and GitHub
- ✅ `README.md`, `docs/SUBMISSION_ANSWERS.md`
- 👤 **Test 3–5 real or realistic invoices** (anonymise names and GSTINs, never put confidential client invoices on GitHub; ICAI may publish your project). Put them in `real_invoices/` (git-ignored). Note which fields the reader missed in `docs/QA_LOG.md`. That honest list is a strength, and it goes into the video.
- 👤 Add your name and batch number to the README.
- 👤 Create the GitHub repository and push:
  ```bash
  git init && git add . && git commit -m "Accounts Payable Automation: AICA Level-2 capstone"
  git branch -M main && git remote add origin <your-repo-url> && git push -u origin main
  ```
  Check the upload manual linked on the form for the required folder or naming rules.

## Day 7: Video and submission
- 👤 Rehearse once with `docs/VIDEO_SCRIPT.md`, then record with your **face and screen both visible**.
- 👤 Upload to YouTube (Unlisted) or Google Drive (Anyone with the link). Test the link in a private window.
- 👤 Fill in the Google Form using `docs/SUBMISSION_ANSWERS.md`. Submit within 10 days of batch completion.
