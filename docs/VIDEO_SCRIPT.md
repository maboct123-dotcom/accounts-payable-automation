# Video Script: Accounts Payable Automation (about 7 minutes)

**The form requires the video to show both your face and the technical content.** Record with your camera visible in a corner while sharing your screen.

Replace the **[bracketed]** parts with your own details. *Italics* are on-screen actions; plain text is what you say. Talk naturally, don't read word for word. The pace is about 130 words a minute.

---

## Before you record (10 minutes)

1. **Recording:** Zoom, Meet or Teams (alone in a meeting, share your screen, camera on, click Record), or OBS Studio. Check that the recording shows **your camera and the screen**.
2. **Start the app:** `streamlit run app.py`. In the sidebar, keep **"Use the 11 fictional sample invoices"** ticked and leave **As-of date at 20-Dec-2026** so the numbers match this script.
3. **Windows ready:** browser on the app at 100% zoom; VS Code open on the project with `validate.py`, `gstin.py`, `extract.py`, `tests/` visible; a terminal in the folder with `python -m pytest -q` typed but not run.
4. **Confidentiality:** use only the fictional sample invoices (or fully anonymised ones). ICAI may publish the video.
5. Close notifications, check light on your face and the microphone, and do one dry run.

---

## SCENE 1: Introduction (0:00–0:35)  🎥 *face on camera*

> Hello, I'm **[your name]**, a Chartered Accountant, membership number **[number]**, from **[city]**. This is my capstone project for the **AICA Level 2** course, batch **[number]**.
>
> My project is an **Accounts Payable Automation tool**. You give it supplier invoices as PDFs. It reads each one, runs the checks an AP accountant does by hand, and marks every invoice **Approve, Review or Hold**, with the reason. It also gives a payment schedule, the TDS to deduct, and an Excel report.

---

## SCENE 2: The problem (0:35–1:20)  🎥 *face large*

> In accounts payable, small mistakes are expensive. A duplicate invoice means paying twice. A wrong GSTIN or the wrong GST type can cost us input tax credit. Missing a TDS deduction creates a default. And since the MSME rule, **paying a micro or small supplier late can make the expense non-deductible**.
>
> Teams catch these by checking invoices one at a time, from memory. I wanted a tool that applies the same rules to every invoice, shows why it made each decision, and leaves the final approval to a person. So I kept it deliberately **simple and rule-based**: no black box, and every check is a short function you can read.

---

## SCENE 3: How it's built (1:20–2:30)  💻 *VS Code, face thumbnail on*

> The pipeline has three steps.
>
> *(open `extract.py`)* **Step one, reading the invoice.** It pulls out the supplier, both GSTINs, invoice number, dates, payment terms, PO number, taxable value, CGST, SGST, IGST and the total. It copes with different label styles and date formats. If a field is missing, it stays empty and gets flagged. **It never guesses.**
>
> *(open `gstin.py`)* A GSTIN isn't random. The last character is a check digit calculated from the other fourteen. So I implemented that formula, which means a **mistyped GSTIN is caught instantly**, without calling any portal.
>
> *(open `validate.py`, scroll through the function names)* **Step two, the checks.** One small function per rule: duplicates, arithmetic, GST type, GST rate, dates, PO match, MSME deadline and TDS. All the arithmetic is plain Python. The result is **Approve, Review or Hold**: any high-severity issue means Hold, a medium one means Review.
>
> *(open `data/vendor_master.csv`)* **Step three** uses three small master files: vendors, purchase orders and invoices already processed. These are normal CSVs, so any accountant can maintain them in Excel.

---

## SCENE 4: Live demo (2:30–5:20)  💻 *browser with the app*

> I've loaded eleven **fictional** invoices, each built to show one scenario.

*Dashboard tab.*

> Eleven invoices: **four to approve**, with ₹310,600 net payable; **two to review**, ₹364,600 net; and **five on hold**, ₹176,900 blocked. The chart shows which problems were most common.

*Invoices tab. Open the expanders one by one.*

> Let me open a few. *(open **HOLD · SPI-2026-312**)* This invoice number is written differently from one we already booked: slash versus hyphen, and a leading zero. The tool normalises the number and catches the **duplicate**. Paying it would have meant paying twice.
>
> *(open **HOLD · MLS/5561**)* **GSTIN check digit fails**: expected E, found M. Somebody mistyped it. It also found the supplier isn't in the master and the PO belongs to a different supplier, one typo and three consequences.
>
> *(open **HOLD · SPI/2026/0402**)* The **total is wrong**: 50,000 plus 9,000 GST is 59,000, but the invoice says 59,500. A ₹500 error that's easy to miss by eye.
>
> *(open **HOLD · BOS/990**)* Both companies are in Maharashtra, so this should have **CGST and SGST**, but the supplier charged **IGST**. The tool compares the state codes in the two GSTINs.
>
> *(open **REVIEW · KPT/118**)* This supplier is a **small enterprise** under MSME. The invoice allows 60 days, but the limit is 45. Under section 43B(h), now section 37(2)(g) of the 2025 Act, late payment can disallow the expense. So it's marked Review, and the **pay-by date is capped at 30 December**.
>
> *(open **REVIEW · MLS/5570**)* The invoice is **₹2,000 over the PO**, 3.4%. Small overrun: a person decides. Notice the held invoice from the same supplier did *not* use up this PO's balance.
>
> *(open **APPROVE · PCA/2026/77**)* A professional fee of ₹80,000. The tool calculates **TDS at 10%, ₹8,000**, on the amount before GST, so the net payable is **₹86,400**.

*Payment schedule tab.*

> The payment schedule lists only the invoices we can release, **earliest pay-by date first**. Total to release: **₹675,200**.

*TDS tab.*

> And the **TDS to deposit**: ₹9,200, excluding held invoices.

*Dashboard tab, click **Download Excel workbook**, open the file.*

> Everything exports to a five-sheet Excel workbook: summary, register, exceptions, payment schedule and TDS. This goes straight into the working papers.

---

## SCENE 5: Testing and trust (5:20–6:10)  💻 *terminal, then a test file*

> Because this deals with money and tax, I tested it. *(press Enter on `python -m pytest -q`)* **55 automated tests**, all passing.
>
> *(open `tests/test_checks.py`, scroll to the MSME test)* The tests use hand-made invoices with expected answers I worked out myself. For example, an invoice dated 1 December from a small enterprise with a 45-day agreement must have a deadline of 15 January, and the test checks that.
>
> I also ran a **mutation check**: I deliberately broke the MSME rule, from 15 days to 16, and two tests failed. That tells me the tests really catch mistakes.
>
> And while building, running the full batch showed two bugs in my own code: the duplicate check missed an invoice number written with a leading zero, and held invoices were wrongly using up PO balance. Both are fixed and covered by tests.

---

## SCENE 6: Limitations and next steps (6:10–6:50)  🎥 *face large*

> I want to be honest about limits. It works on **text-based PDFs** with standard labels; scanned invoices need OCR. **[If you tested real invoices: "I tested it on [n] anonymised invoices and it missed [what you found]."]** The TDS category comes from the vendor master, not from reading the invoice, and real cases like lower-deduction certificates need professional judgement. Tax rates and thresholds change, so they sit in one table that's easy to update. And it doesn't check the GST portal or GSTR-2B yet.
>
> Next steps: OCR, e-invoice QR checks, GSTR-2B matching and a Tally export.

---

## SCENE 7: Close (6:50–7:10)  🎥 *face on camera, GitHub repo on screen*

> To summarise: the tool reads supplier invoices, applies twelve checks, and gives a clear Approve, Review or Hold with the reason, plus a payment schedule, TDS and an Excel report. Every rule is readable, and every calculation is tested. The code is on GitHub at **[repo URL]**.
>
> Thank you. I'm **[your name]**, and this was my AICA Level 2 capstone.

---

## Optional segment (only if you really did it): upload your own invoice (about 40 seconds, after the Payment schedule)

*Untick the sample box, upload one anonymised, text-based invoice PDF.*

> Now a different invoice, uploaded live. It read the supplier, the GSTIN, the dates and the amounts, and flagged **[what it flagged]**. *[If something was missed:]* It couldn't read the PO number because of the layout, so it showed the PO as missing instead of guessing.

If the upload shows an error or odd values, **cut this segment** and don't claim it worked.

---

## If something goes wrong

| Problem | Fix |
|---|---|
| App won't start | `python -m pip install -r requirements.txt`, then `streamlit run app.py` |
| Numbers differ from the script | Check the sidebar: sample box ticked, As-of date = 20-Dec-2026 |
| Sample PDFs missing | `python generate_samples.py` |
| Test count isn't 55 | Say the number you actually see |
| You stumble | Pause two seconds, repeat the sentence, and trim it out later |

## Upload checklist
- [ ] Your **face and the screen** are visible throughout
- [ ] Audio is clear
- [ ] YouTube **Unlisted** or Google Drive **Anyone with the link**
- [ ] Open the link in a private window to check it plays
- [ ] Paste the link into the Google Form
