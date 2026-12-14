"""Local statement extraction and conservative recurring-payment heuristics."""

import calendar
import csv
import io
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation


@dataclass(frozen=True, order=True)
class Charge:
    day: date
    merchant: str
    amount: Decimal
    currency: str


def clean(s):
    return " ".join(unicodedata.normalize("NFKC", s).upper().split())


def parse_date(s):
    s = clean(s).replace("年", "-").replace("月", "-").replace("日", "")
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d-%b-%Y", "%d %b %Y", "%Y%m%d"):
        try:
            return datetime.strptime(s.replace("/", "-").replace(".", "-"), fmt).date()
        except ValueError:
            continue
    raise ValueError


def charge(day, merchant, raw, currency, positive):
    merchant, raw, currency = map(clean, (merchant, raw, currency))
    if not merchant or not raw:
        raise ValueError
    if re.search(
        r"REFUND|REVERSAL|CASHBACK|PAYMENT RECEIVED|退款|退回|結餘|余额|BALANCE",
        merchant,
    ) or raw.endswith("CR"):
        return
    debit = raw.endswith("DR") or raw.startswith("(") and raw.endswith(")")
    raw = (
        raw.removesuffix("DR").strip(" ()").replace("HK$", "HKD").replace("US$", "USD")
    )
    code = re.search("[A-Z]{3}", raw)
    if code:
        currency = code[0]
        raw = raw.replace(currency, "")
    if not re.fullmatch("[A-Z]{3}", currency):
        raise ValueError
    number = raw.replace("$", "").strip()
    if not re.fullmatch(r"[+-]?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d{1,2})?", number):
        raise ValueError
    amount = Decimal(number.replace(",", ""))
    if not amount or not debit and (amount > 0) != positive:
        return
    merchant = re.sub(r"\b\d{6,}\b|\*{3,}\d{4}", "", merchant).strip()
    if merchant:
        return Charge(parse_date(day), merchant, abs(amount), currency)


HEADERS = [
    "date|transaction date|trans date|posting date|value date|日期|交易日期|入賬日期|入账日期",
    "description|merchant|transaction description|details|particulars|payee|transaction details|摘要|商戶|商户|交易詳情|交易描述|交易详情",
    "debit|withdrawal|withdrawals|debit amount|paid out|支出|提款|借方|借方金額|支出金额",
    "amount|transaction amount|金額|金额|交易金額|交易金额",
    "currency|ccy|幣種|币种|貨幣|货币",
]


def csv_rows(data, default, positive):
    for enc in ("utf-8-sig", "utf-16", "big5", "gb18030"):
        try:
            if enc == "utf-16" and not data.startswith((b"\xff\xfe", b"\xfe\xff")):
                continue
            body = data.decode(enc)
            break
        except UnicodeError:
            continue
    else:
        raise ValueError("Export your CSV using UTF-8.")
    for sep in (",", "\t", ";"):
        rows = csv.reader(io.StringIO(body), delimiter=sep)
        for i, row in enumerate(rows):
            if i > 30:
                break
            keys = [re.sub(r"\s*\([a-z]{3}\)$", "", clean(x).lower()) for x in row]
            d, m, b, a, c = [
                next((j for j, k in enumerate(keys) if k in group.split("|")), None)
                for group in HEADERS
            ]
            if d is None or m is None or b is None and a is None:
                continue
            col = b if b is not None else a
            unit = re.search(r"\(([A-Z]{3})\)", clean(row[col]))
            for r in rows:
                if not any(r):
                    continue
                try:
                    if b is not None and not r[b].strip():
                        continue
                    curr = r[c] if c is not None else ""
                    yield (
                        r[d],
                        r[m],
                        r[col],
                        curr or (unit[1] if unit else default),
                        b is not None or positive,
                    )
                except IndexError:
                    yield None
            return
    raise ValueError("Missing date, description or amount column. See the sample CSV.")


DATE = r"(?:\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/. ](?:\d{1,2}|[A-Z]{3})[-/. ]\d{4})"
LINE = re.compile(
    rf"^({DATE})\s+(?:{DATE}\s+)?(.+?)\s+((?:(?:HKD|USD|CNY|GBP|EUR|HK\$|US\$)\s*)?[-+($]?[\d,]+\.\d\d\)?(?:\s*(?:CR|DR))?)$"
)


def pdf_rows(data, default, positive):
    import pdfplumber

    with pdfplumber.open(io.BytesIO(data)) as pdf:
        if len(pdf.pages) > 60:
            raise ValueError("Split the PDF into files of up to 60 pages each.")
        for page in pdf.pages:
            for line in page.extract_text().splitlines():
                line = clean(line)
                match = LINE.fullmatch(line)
                if match and not re.search(r"\d\.\d\d(?:\s|$)", match[2]):
                    yield (*match.groups(), default, positive)
                elif re.match(r"^\d{1,4}[-/. ]", line):
                    yield None
            page.close()


def parse(data, pdf=False, default="HKD", positive=False):
    rows = (pdf_rows if pdf else csv_rows)(data, default, positive)
    result, skipped = [], 0
    for row in rows:
        try:
            if not row:
                raise ValueError
            tx = charge(*row)
            if tx:
                result.append(tx)
        except (ValueError, InvalidOperation):
            skipped += 1
    return result, skipped


BRANDS = {
    "NETFLIX": "Netflix",
    "SPOTIFY": "Spotify",
    "CHATGPT": "ChatGPT Plus",
    "YOUTUBE PREMIUM": "YouTube",
    "DISNEY+": "Disney+",
    "ICLOUD": "iCloud",
    "APPLE.COM/BILL": "Apple.com/bill",
    "ADOBE": "Adobe",
    "MICROSOFT 365": "Microsoft 365",
}
CYCLES = {"Monthly": 1, "Quarterly": 3, "Yearly": 12, "Weekly": 0}


def advance(day, cycle, anchor):
    if cycle == "Weekly":
        return day + timedelta(days=7)
    y, m = divmod(day.month - 1 + CYCLES[cycle], 12)
    return day.replace(
        year=day.year + y,
        month=m + 1,
        day=min(anchor, calendar.monthrange(day.year + y, m + 1)[1]),
    )


def detect(transactions):
    groups = defaultdict(list)
    for tx in sorted(set(transactions)):
        key = re.sub(
            r"^(?:POS |VISA |PURCHASE )+|\s+#?\d{4,}$", "", tx.merchant
        ).strip()
        groups[key, tx.currency].append(tx)
    for (key, curr), items in groups.items():
        brand = next((v for k, v in BRANDS.items() if k in key), None)
        explicit = re.search(
            r"RECURRING|SUBSCRIPTION|AUTO.?RENEW|自動續|自动续|訂閱|订阅", key
        )
        last = items[-1]
        best, cycle = [last], "Monthly"
        for period in CYCLES:
            chain = [last]
            for prev in reversed(items[:-1]):
                if abs(prev.amount - last.amount) > last.amount * Decimal("0.05"):
                    continue
                expected = advance(prev.day, period, prev.day.day)
                delta = (chain[-1].day - expected).days
                if delta > 3:
                    break
                if abs(delta) <= (1 if period == "Weekly" else 3):
                    chain.append(prev)
            if len(chain) > len(best) and (period != "Weekly" or len(chain) >= 3):
                best, cycle = chain, period
        n = len(best)
        if n == 1 and not (brand or explicit):
            continue
        reason = (
            f"{n} charges follow a billing cycle with amounts within 5% of the latest charge" if n > 1 else "Monthly estimate only. Billing cycle unverified"
        )
        if explicit:
            reason += " · The description mentions a subscription or renewal"
        elif brand and n == 1:
            reason += " · Merchant match. This may be a one-off purchase"
        yield dict(
            name=brand or key,
            amount=float(last.amount),
            currency=curr,
            cycle=cycle,
            due=advance(last.day, cycle, max(t.day.day for t in best)),
            evidence=best,
            reason=reason,
            level="Consistent pattern" if n >= 3 else "Possible repeat" if n == 2 else "Single charge",
        )
