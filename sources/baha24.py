"""منبع: baha24.com  (صفحه‌ها سمت سرور رندر می‌شوند)

نماد هر ردیف از کد آیکون آن (/images/icon/USD.svg) و ستون‌ها از روی عنوانشان خوانده می‌شوند.
سایت فقط یک قیمت می‌دهد (خرید و فروش جدا ندارد).
"""
import re

from bs4 import BeautifulSoup

from .common import ascii_digits, cell_text, norm, to_number

ID = "baha24"
NAME = "بها۲۴"
BASE = "https://baha24.com"
PAGES = {                 # دسته -> (عنوان، مسیر صفحه)
    "currency": ("ارز", "/قیمت-ارز"),
    # صفحه‌ی اصلی هر دو جدول طلا و کامودیتی را دارد (فلزات هم جزو دسته‌ی طلا هستند)
    "gold": ("طلا و سکه", "/"),
    "crypto": ("ارز دیجیتال", "/قیمت-رمزارز"),
    "commodity": ("کامودیتی", "/"),
}
MIN_ITEMS = {"currency": 20, "gold": 8, "crypto": 20, "commodity": 1}
REQUIRED = {"currency": ("usd", "eur"), "gold": ("18ayar", "sekkeh"),
            "crypto": ("usdt", "btc"), "commodity": ("usd_brent",)}

# کد سایت -> نماد پروژه (تا tag ها با بقیه‌ی منابع یکی باشند)
GOLD = {"GOL18": "18ayar", "MITHQAL": "abshodeh", "EMAMI1": "sekkeh", "AZADI1": "sekkeh_bahar",
        "AZADI1_2": "nim", "AZADI1_4": "rob", "AZADI1G": "gerami", "OUNCE": "usd_xau",
        "XAGUSD": "usd_xag", "XPTUSD": "usd_xpt", "XPDUSD": "usd_xpd"}
COMMODITY = {"BRENT": "usd_brent"}
CURRENCY = {"MEXUSD": "usd_mex"}   # بقیه‌ی ارزها: همان کد با حروف کوچک
CRYPTO = {"BITCOIN": "BTC"}
UNITS = {"تومان": "toman", "تتر": "usdt", "دلار": "usd"}


def rows(soup):
    """ردیف‌های همه‌ی جدول‌های قیمت -> {code, name, value, unit, change, abs, updated_at}"""
    seen = set()
    for table in soup.find_all("table"):
        trs = table.find_all("tr")
        if not trs:
            continue
        titles = [norm(cell_text(c)) for c in trs[0].find_all(["th", "td"], recursive=False)]
        index = {}
        for key, label in (("price", "قیمت"), ("change", "تغییر"), ("updated", "روزرسانی")):
            i = next((i for i, t in enumerate(titles) if label in t), None)
            if i is not None:
                index[key] = i
        if "price" not in index or "change" not in index:
            continue
        for tr in trs[1:]:
            cells = tr.find_all(["th", "td"], recursive=False)
            if len(cells) <= max(index.values()):
                continue
            img = cells[0].find("img", src=re.compile(r"/images/icon/"))
            # جدول کامودیتی آیکون ندارد؛ کد را از متن کنار اسم می‌خوانیم («انس نقره XAGUSD»)
            code = (re.search(r"/icon/([A-Za-z0-9_]+)\.", img["src"]) if img
                    else re.search(r"\s([A-Z][A-Z0-9_]+)$", cell_text(cells[0])))
            link = cells[0].find("a", href=re.compile(r"/price/"))
            price = cell_text(cells[index["price"]])
            value = to_number(price)
            unit = next((u for word, u in UNITS.items() if word in price), None)
            if not code or not link or not value or not unit or code[1].upper() in seen:
                continue
            seen.add(code[1].upper())
            change = ascii_digits(cell_text(cells[index["change"]]))
            pct = to_number(change)
            when = re.search(r"\d{4}/\d{2}/\d{2}\D{1,3}\d{2}:\d{2}",
                             ascii_digits(cell_text(cells[index["updated"]]))) if "updated" in index else None
            yield {"code": code[1].upper(), "name": cell_text(link), "value": value, "unit": unit,
                   "change": None if pct is None else (-pct if "-" in change else pct), "abs": pct,
                   # قلم‌هایی مثل سکه گرمی ممکن است چند روز به‌روز نشوند
                   "updated_at": when[0].replace("،", "") if when else None}


def per_unit(v):
    return int(v) if float(v).is_integer() else round(v, 8)


def parse_currency(soup):
    items = []
    for r in rows(soup):
        if r["unit"] != "toman":
            continue
        name, qty = r["name"], 1
        m = re.match(r"(\d+)\s+", ascii_digits(name))   # «۱۰ ین ژاپن» -> قیمت یک ین
        if m:
            qty, name = int(m[1]), name[m.end():]
        items.append({"symbol": CURRENCY.get(r["code"], r["code"].lower()), "name": name,
                      "quantity": 1, "price": per_unit(r["value"] / qty),
                      "change_percent": r["change"], "change_percent_abs": r["abs"],
                      "updated_at": r["updated_at"]})
    return items


def fixed_list(soup, symbols):
    """طلا و کامودیتی: فقط کدهای شناخته‌شده."""
    return [{"symbol": symbols[r["code"]], "name": r["name"], "price": r["value"],
             "unit": "toman" if r["unit"] == "toman" else "usd",
             "change_percent": r["change"], "change_percent_abs": r["abs"],
             "updated_at": r["updated_at"]}
            for r in rows(soup) if r["code"] in symbols]


def parse_crypto(soup):
    """سایت تتر را به تومان و بقیه را به تتر می‌دهد؛ قیمت تومانی بقیه = قیمت تتری × تتر."""
    found = list(rows(soup))
    usdt = next((r["value"] for r in found if r["code"] == "USDT" and r["unit"] == "toman"), None)
    items = []
    for r in found:
        symbol = CRYPTO.get(r["code"], r["code"])
        if r["code"] == "USDT" and usdt:
            usd, toman = None, usdt
        elif r["unit"] == "usdt":
            usd = r["value"]
            toman = per_unit(round(usd * usdt, 0 if usd * usdt >= 100 else 4)) if usdt else None
        else:
            continue
        tether = r["code"] == "USDT"
        items.append({"symbol": symbol, "name": r["name"],
                      "price": toman, "price_toman": toman, "price_usd": usd,
                      "change_percent_toman": r["change"] if tether else None,
                      "change_percent_toman_abs": r["abs"] if tether else None,
                      "change_percent_usd": None if tether else r["change"],
                      "change_percent_usd_abs": None if tether else r["abs"],
                      "updated_at": r["updated_at"]})
    return items


def parse_page(category, html):
    """-> (items, site_updated)"""
    soup = BeautifulSoup(html, "lxml")
    if category == "currency":
        return parse_currency(soup), None
    if category == "crypto":
        return parse_crypto(soup), None
    return fixed_list(soup, GOLD if category == "gold" else COMMODITY), None
