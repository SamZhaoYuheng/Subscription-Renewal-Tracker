# Renewal · Local subscription tracker

## Update an existing installation

Stop the app with Control+C. Copy app.py, detector.py and guide_library.py into your existing Renewal folder, replacing those three files only. Run .venv/bin/python start.py from that folder. Your database and environment are unchanged.

## First run

Use Python 3.12 and a private folder outside cloud sync. On macOS run bash Run.command. The first run downloads dependencies. On other systems create and activate a virtual environment, then run python -m pip install -r requirements.txt and python start.py. Open the local URL printed in the terminal. Press Control+C to stop. Run python -m unittest -v for tests.

## Scan and review

Try a sample statement to see seven unique charges and three candidates. Demo mode disables saving. Import demo.csv manually to test saving. Select three or more consecutive months from one account together. Use CSV with Date, Description, Debit and Currency or a signed Amount column. Check the spending sign in Statement settings. Unmarked amounts default to HKD. Use YYYY-MM-DD or DD/MM/YYYY. Text PDFs require a full date, description and one amount per line, for example 2026-11-05 NETFLIX HKD 88.00 DR. Scans, encrypted PDFs, multiple balances and missing years are unsupported. Review imported charges for omissions.

Exact duplicates are counted once. Matching looks for similar charges within 5% of the latest amount by merchant and currency. Monthly, quarterly and yearly matches allow three days of drift. Weekly matches require three charges within one day of the expected dates. Single merchant or keyword matches use a tentative monthly estimate. Instalments can look like renewals. Changes in price or merchant names can hide them. Only the longest matching sequence per group is shown. Refunds do not reverse previous purchases.

Confirm the amount and next date before saving. Reminders appear only in the app. Update dates manually after renewal. Annual estimates count 52 weekly payments and include overdue records. Deleting records does not cancel billing.

## Privacy

The launcher binds to 127.0.0.1 and disables Streamlit usage reporting. Processing runs locally. Original statements are not deliberately written to disk. Clearing analysis resets the view but cannot guarantee immediate memory erasure. Confirmed fields, including possible merchant descriptions, are stored in unencrypted SQLite. Exports are plain CSV. Use trusted files on a private computer and avoid port forwarding or public hosting.
