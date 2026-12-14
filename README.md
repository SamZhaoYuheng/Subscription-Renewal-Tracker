# Renewal

**Find possible subscriptions in bank statements and decide which ones to track.**

Renewal is a local Python app for people who want to check recurring expenses without typing in every payment. It scans CSV files and simple text PDFs, shows the transactions behind each suggestion, and saves only the subscriptions you confirm.

The prototype addresses two questions raised during feedback on the first version. Can users start with a statement instead of a blank form? Can the analysis run on their own computer? The sample below lets you try both without using personal financial data.

## What the sample shows

Choose **Try a sample statement** after launching the app. The [sample CSV](demo.csv) contains nine fictional transactions. Renewal reads seven expenses, excludes the salary and refund, and flags three merchants for review.

| Merchant | Evidence from the statement | Result |
| --- | --- | --- |
| Netflix | HKD 88 on 30 Sep, 31 Oct and 30 Nov 2026 | **Consistent pattern** · Next estimate 31 Dec |
| Study Cloud | USD 5.99 on 9 Nov and USD 6.10 on 10 Dec | **Possible repeat** · Both the date and amount shifted slightly |
| Apple.com/bill | One HKD 28 charge on 11 Dec | **Single charge** · The name matches a billing provider, but there is no evidence of a cycle |
| Campus Cafe | One HKD 45 purchase | No suggestion |

![Sample scan showing seven charges and three possible subscriptions, with the evidence for each](renewal-demo.png)

The Apple example illustrates a limitation. A one-off purchase can look like a subscription, and the sample also includes a refund. Renewal skips refund rows without matching them back to purchases. A user should check the provider before deciding to track this charge.

## Run locally

For macOS with Python 3.12, download and extract the repository, open a terminal in the project folder and run the following command. The first launch downloads dependencies.

```bash
bash Run.command
```

<details>
<summary>Manual setup for macOS, Linux or Windows</summary>

Create a virtual environment with Python 3.12. On macOS or Linux run the following commands.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python start.py
```

On Windows PowerShell, use the environment's Python directly.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe start.py
```

</details>

Open the local address printed in the terminal, usually [127.0.0.1:8501](http://127.0.0.1:8501). Press Ctrl+C in the terminal to stop the app.

1. Click **Try a sample statement** and expand **Review matching charges**. The built-in demo disables saving.
2. To test saving, import [demo.csv](demo.csv) through the file picker. Review the cycle, amount and date, then select **Confirm and track**.
3. Open **My subscriptions** to see costs by currency and upcoming renewals. Reminders appear inside the app. Update dates manually after payment. Removing a record does not cancel a subscription.

## How detection works

[detector.py](detector.py) uses rules that can be checked against the original transactions. No external model or bank connection is required.

1. **Read expenses.** Check the spending sign and default currency in **Statement settings**. Duplicate rows with the same date, cleaned description, amount and currency count once.
2. **Find recurring patterns.** Group by cleaned merchant description and currency. Work backwards from the latest charge, accepting amounts within 5% of it. Monthly, quarterly and annual matches require at least two charges within three days of the expected dates. Weekly matches require three charges with a one-day tolerance.
3. **Show the evidence.** Display the longest qualifying sequence per group. A known merchant or subscription keyword can also trigger a single-charge suggestion. Its monthly estimate is provisional.

Upload consecutive statements from one account together. Three months are useful for monthly patterns. Annual payments require a longer history. Instalments may look recurring, while price increases, skipped months and changing descriptions can hide real subscriptions.

## Input and privacy

- **CSV** works best. Use Date, Description, Debit and Currency, or a signed Amount column. Use YYYY-MM-DD or DD/MM/YYYY. The default currency is HKD.
- **PDF** support is experimental. Each transaction needs a full date, description and one amount on one line. Scans, password-protected PDFs and running balances are unsupported. Review imported charges for missing rows.
- **Local processing.** [start.py](start.py) binds the server to the loopback address and disables Streamlit usage statistics. The app processes statements in memory and does not deliberately save original uploads.
- **Stored data.** [db.py](db.py) stores confirmed fields in an unencrypted SQLite database. Merchant descriptions can appear in saved fields. CSV exports are also unencrypted. Use a private folder outside cloud sync and keep real statements, exports and databases out of Git.

## Validation and next steps

Run the [five automated tests](test_local.py) from the project directory with the virtual environment active.

```bash
python -m unittest -v
```

The tests cover sample results, duplicate imports, spending signs, currency separation, calendar boundaries, weekly matching and the save/delete workflow. They do not measure accuracy on real bank statements.

Planned work includes matching refunds to charges, testing more Hong Kong statement layouts with anonymised fixtures, and measuring false positives and missed subscriptions against manually labelled examples.

Developed by Yuheng Zhao · FinTech, The University of Hong Kong
