from collections import defaultdict
from datetime import date
from hashlib import sha256
from pathlib import Path
import pandas as pd
import streamlit as st
from db import init_db, get_all_sub, add_sub, delete_sub
from detector import parse, detect, CYCLES
from guide_library import get_cancel_guide

st.set_page_config(page_title="Renewal · Subscription tracker", layout="centered")
if st.get_option("server.address") != "127.0.0.1" or st.get_option(
    "browser.gatherUsageStats"
):
    st.error("Run python start.py from the project folder to enable local mode.")
    st.stop()
init_db()
records = get_all_sub()
today = date.today()
ss = st.session_state
ss.setdefault("version", 0)
ss.setdefault("demo", False)


def reset(demo=False):
    ss.version += 1
    ss.demo = demo


def save(name, platform, due, cycle, amount, currency, link="", note=""):
    name = name.strip()
    currency = currency.strip().upper()
    if (
        not name
        or amount <= 0
        or not (currency.isascii() and currency.isalpha() and len(currency) == 3)
    ):
        st.error("Enter a name, a positive amount and a three-letter currency code.")
        return
    if any(
        (r["name"].strip().casefold(), r["currency"].upper(), r["cycle"], r["amount"])
        == (name.casefold(), currency, cycle, amount)
        for r in records
    ):
        st.warning("You already track a subscription with this name, amount, currency and billing cycle.")
        return
    add_sub(name, platform or name, due, cycle, amount, currency, link, note)
    ss.flash = "Saved on this device."
    st.rerun()


st.caption("RENEWAL    /    Local mode   ·   127.0.0.1")
st.title("Find recurring payments")
st.write("Start with one statement, or select three consecutive months from the same account to check for recurring charges.")
if "flash" in ss:
    st.success(ss.pop("flash"))
scan, tracker = st.tabs(["Scan statements", f"My subscriptions · {len(records)}"])
with scan:
    st.caption("Your statements stay on this device. Only confirmed subscription details are saved.")
    files = st.file_uploader(
        "Select CSV or text-based PDF files (up to 10 MB each)",
        type=["csv", "pdf"],
        accept_multiple_files=True,
        key=f"files{ss.version}",
    )
    a, b = st.columns(2)
    a.button("Try a sample statement", on_click=reset, args=(True,), width="stretch")
    b.button("Clear analysis", on_click=reset, width="stretch")
    demo = ss.demo and not files
    with st.expander("Statement settings · Negative amounts count as spending by default"):
        positive = st.radio(
            "If your statement has a single Amount column, how does it show spending?",
            ["Negative amounts", "Positive amounts"],
            horizontal=True,
            index=0,
            key=f"sign{ss.version}",
        ).startswith("Positive")
        default = st.selectbox(
            "Default currency for unmarked amounts",
            ["HKD", "USD", "CNY", "GBP", "EUR", "JPY", "SGD", "AUD", "CAD"],
            key=f"curr{ss.version}",
        )
        st.caption(
            "Use positive values in the Debit column. Dates should be YYYY/MM/DD or DD/MM/YYYY. Each PDF transaction needs a full date, description and one amount on a single line. For scans, encrypted PDFs or multiple amounts per line, use CSV."
        )
        st.download_button(
            "Download sample CSV", Path("demo.csv").read_bytes(), "demo.csv", "text/csv"
        )
    if demo or files:
        data = (
            [("demo.csv", Path("demo.csv").read_bytes())]
            if demo
            else [(f.name, f.getvalue()) for f in files]
        )
        if demo:
            st.info("Demo mode · Nothing will be saved. Select your own statement to exit the demo.")
        txs = set()
        skipped = 0
        for i, (filename, blob) in enumerate(data, 1):
            pdf = filename.lower().endswith(".pdf")
            try:
                tx, n = parse(blob, pdf, default, positive)
                txs.update(tx)
                skipped += n
                if not tx:
                    st.warning(f"No spending found in file {i}. Check the amount signs, dates and file format.")
            except Exception as e:
                msg = (
                    "Use an unencrypted text-based PDF or a CSV file."
                    if pdf
                    else "Check the CSV encoding, headers and delimiter."
                )
                if type(e) is ValueError and str(e).startswith(
                    ("Missing", "Export", "Split")
                ):
                    msg = str(e)
                st.error(f"Could not read file {i}. " + msg)
        if skipped:
            st.warning(f"Skipped {skipped} unreadable rows. Results may be incomplete.")
        if txs:
            results = sorted(detect(txs), key=lambda x: -len(x["evidence"]))
            x, y, z = st.columns(3)
            x.metric("Unique charges", len(txs))
            y.metric("Possible subscriptions", len(results))
            z.metric("Repeat charges", sum(len(r["evidence"]) > 1 for r in results))
            st.caption(
                "Check that these are expenses. Repeated charges may be instalments or everyday purchases. Statements cannot confirm whether auto-renewal is still enabled."
            )
            if not results:
                st.info("No matches yet. Add more months or enter a subscription in My subscriptions.")
            for r in results:
                token = sha256(repr(r).encode()).hexdigest()[:18]
                with st.container(border=True):
                    st.caption(r["level"] + "  ·  " + r["reason"])
                    st.text(r["name"])
                    st.write(
                        f"{r['currency']} {r['amount']:,.2f}  ·  {r['cycle']}  ·  Next estimate {r['due']}"
                    )
                    if r["due"] < today:
                        st.warning("This estimate is in the past. Check the latest charge before saving.")
                    with st.expander("Review matching charges"):
                        for t in r["evidence"]:
                            st.text(
                                f"{t.day}   {t.merchant}   {t.currency} {t.amount:,.2f}"
                            )
                        if not demo:
                            with st.form(f"{ss.version}-{token}"):
                                name = st.text_input("Subscription name", r["name"])
                                left, right = st.columns(2)
                                cycle = left.selectbox(
                                    "Billing cycle",
                                    list(CYCLES),
                                    list(CYCLES).index(r["cycle"]),
                                )
                                due = right.date_input(
                                    "Next payment date (check after changing the cycle)", r["due"]
                                )
                                amount = left.number_input(
                                    "Amount", 0.0, value=r["amount"], step=0.01
                                )
                                curr = right.text_input("Currency", r["currency"])
                                if st.form_submit_button(
                                    "Confirm and track", type="primary"
                                ):
                                    save(name, r["name"], due, cycle, amount, curr)
            with st.expander("Review all imported charges"):
                st.dataframe(
                    pd.DataFrame(
                        [
                            (t.day, t.merchant, float(t.amount), t.currency)
                            for t in sorted(txs)
                        ],
                        columns=["Date", "Description", "Amount", "Currency"],
                    ),
                    hide_index=True,
                )
with tracker:
    with st.expander("Add a subscription manually"):
        with st.form("manual", clear_on_submit=False):
            name = st.text_input("Name")
            platform = st.text_input("Platform (optional)")
            due = st.date_input("Next renewal date")
            cycle = st.selectbox("Billing cycle", list(CYCLES))
            amount = st.number_input("Charge amount", 0.0, step=0.01)
            curr = st.text_input("Currency code", "HKD")
            link = st.text_input("Website (optional)")
            note = st.text_input("Note (optional)")
            if st.form_submit_button("Save subscription"):
                save(name, platform, due, cycle, amount, curr, link, note)
    st.subheader("Upcoming and overdue renewals")
    totals = defaultdict(float)
    count = 0
    for r in sorted(records, key=lambda r: r["renew_date"]):
        totals[r["currency"].upper()] += (
            r["amount"] * dict(Monthly=12, Weekly=52, Quarterly=4, Yearly=1)[r["cycle"]]
        )
        delta = (date.fromisoformat(r["renew_date"]) - today).days
        if delta <= 7:
            if delta >= 0:
                count += 1
            st.text(
                f"{r['renew_date']}   {r['name']}   {r['currency']} {r['amount']:.2f}"
                + ("  ·  Past due — check the latest charge" if delta < 0 else "")
            )
    if not count:
        st.caption("No renewals due in the next 7 days.")
    if records:
        st.subheader("Estimated subscription costs")
        for unit, total in totals.items():
            st.text(f"{unit}   ·   Monthly {total/12:,.2f}   /   Annual {total:,.2f}")
        df = pd.DataFrame(records)
        st.dataframe(df, hide_index=True)
        selected = st.selectbox(
            "Manage subscription", records, format_func=lambda r: f"{r['id']} · {r['name']}"
        )
        st.info(get_cancel_guide(selected["platform"]) + "  Check the billing provider for current instructions.")
        new = st.date_input(
            "Next confirmed payment date",
            date.fromisoformat(selected["renew_date"]),
            key=f"date{selected['id']}",
        )
        if st.button("Update date"):
            from db import update_date

            update_date(selected["id"], new)
            st.rerun()
        if st.checkbox("I understand that deleting this record will not cancel the subscription.", key=f"del{selected['id']}"):
            if st.button("Delete record"):
                delete_sub(selected["id"])
                st.rerun()
        safe = df.map(
            lambda x: (
                "'" + x
                if isinstance(x, str) and x.lstrip().startswith(("=", "+", "-", "@"))
                else x
            )
        )
        st.download_button(
            "Export subscriptions as CSV",
            safe.to_csv(index=False).encode("utf-8-sig"),
            "subscriptions.csv",
            "text/csv",
        )
