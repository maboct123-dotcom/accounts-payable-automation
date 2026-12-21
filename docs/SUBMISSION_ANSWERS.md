# Google Form: what to enter

Form: *AICA Level-2 Capstone Project Submission on Github*. Deadline: within 10 days of batch completion; late submissions are not accepted.

| Field | What to enter |
|---|---|
| Name, Batch number (numbers only), Membership number, Phone, Registered email | Yours |
| **Project title** | **Accounts Payable Automation: invoice checks, TDS, MSME deadlines and payment scheduling** |
| **Project description** | See below |
| **Video link** | YouTube (unlisted) or Google Drive link, access = Anyone with the link; must show your face and the technical content |
| **GitHub project URL** | Link to your repository |

## Project description (paste this; about 130 words)

> Accounts Payable Automation is a Python/Streamlit tool that reads supplier invoice PDFs and decides, for each one, whether to approve, review or hold it. It extracts the supplier, GSTINs, invoice number, dates, PO number, taxable value, GST and total, then runs twelve checks: GSTIN check-digit validation, duplicate invoices, arithmetic, CGST/SGST vs IGST by state, date-aware GST rate slabs, PO matching, buyer GSTIN, vendor master, date sanity, MSME 15/45-day payment deadlines (s.43B(h)), and TDS on professional, technical and contractor payments. Output is a dashboard, a payment schedule sorted by pay-by date, a TDS summary and a five-sheet Excel workbook. All arithmetic is plain code covered by 55 automated tests. It supports, and does not replace, the accountant's approval.

## Before you submit
- [ ] The repository opens without a login and the README renders
- [ ] No real invoices, API keys or personal data in the repo (`real_invoices/` is git-ignored)
- [ ] The README states what you tested yourself and what you found
- [ ] The video link plays in a private window and shows your face and the screen
- [ ] You accept the declaration: original work, and ICAI / AI in ICAI may publish it
- [ ] You checked the upload manual on the form for folder or naming rules (I could not open it)
