"""منبع: alanchand.com  (صفحه‌ها سمت سرور رندر می‌شوند)

دو قاعده‌ای که جلوی ذخیره‌ی بی‌صدای داده‌ی غلط را می‌گیرد:
- نماد هر ردیف از لینک خودش خوانده می‌شود (مثلاً /currencies-price/usd)، نه از متن خانه‌ها.
- ستون‌های جدول از روی عنوانشان پیدا می‌شوند، نه از روی شماره؛ پس جابه‌جا شدنشان مشکلی ندارد.
"""
import re
import sys

from bs4 import BeautifulSoup

from .common import FA_RE, ascii_digits, cell_text, direction, norm, signed, to_number

ID = "alanchand"          # نام فایل خروجی: data/alanchand.json
NAME = "الان چند"
BASE = "https://alanchand.com"
PAGES = {                 # دسته -> (عنوان، مسیر صفحه)
    "currency": ("ارز", "/currencies-price"),
    "gold": ("طلا و سکه", "/gold-price"),
    "crypto": ("ارز دیجیتال", "/crypto-price"),
}
# حداقل تعداد ردیف و نمادهایی که حتماً باید باشند؛ وگرنه دسته «ناموفق» حساب می‌شود
MIN_ITEMS = {"currency": 30, "gold": 8, "crypto": 25}
REQUIRED = {"currency": ("usd", "eur"), "gold": ("18ayar", "sekkeh"), "crypto": ("usdt", "btc")}

# فقط slugهایی که با نماد پروژه فرق دارند
CURRENCY_SLUGS = {"usd-hav": "usd_hawala", "eur-hav": "eur_hawala",
                  "usd-ist": "usd_istanbul", "eur-ist": "eur_istanbul"}
GOLD_SLUGS = {"bahar": "sekkeh_bahar", "sek": "gerami", "xag": "usd_xag",
              "xpt": "usd_xpt", "xpd": "usd_xpd", "xrh": "usd_xrh"}

VALUE_TOKEN = re.compile(r"[\d.,%+\-$()▲▼—–]+")
UPDATED_RE = re.compile(r"(?:به\u200c?روزرسانی قیمت\u200c?ها|آخرین\s*بروز\s*رسانی)\s*:?\s*"
                        r"(\d{1,2}:\d{2}\D{3,25}\d{1,2}\D{3,15}\d{4})")


def slug_of(el, section):
    """slug از لینک /<section>/<slug> (خود el یا داخل آن)؛ لینک آرشیو و مشابه حساب نمی‌شود."""
    for a in ([el] if el.name == "a" else el.find_all("a", href=True)):
        m = re.search(rf"/{section}/([A-Za-z0-9_-]+)/?(?:[?#].*)?$", a.get("href", ""))
        if m:
            return m.group(1).lower()
    return None


def table_rows(soup, section, required, optional):
    """ردیف‌های همه‌ی جدول‌هایی که ستون‌های required را دارند -> (slug، {کلید: خانه})

    required/optional: {کلید: بخشی از عنوان ستون}. خانه‌ی نام معمولاً <th> است.
    """
    seen = set()
    for table in soup.find_all("table"):
        rows = table.find_all("tr")
        if not rows:
            continue
        titles = [norm(cell_text(c)) for c in rows[0].find_all(["th", "td"], recursive=False)]
        index = {"name": 0}
        for key, label in {**required, **optional}.items():
            i = next((i for i, t in enumerate(titles) if norm(label) in t), None)
            if i is not None:
                index[key] = i
        if not set(required) <= set(index):
            continue
        for row in rows[1:]:
            cells = row.find_all(["th", "td"], recursive=False)
            if len(cells) <= max(index.values()):   # ردیف تبلیغ
                continue
            slug = slug_of(row, section)
            if slug and slug not in seen:
                seen.add(slug)
                yield slug, {key: cells[i] for key, i in index.items()}


def change(el, text):
    """متن تغییر -> (قدر مطلق درصد، درصد علامت‌دار)"""
    pct = to_number(text)
    return pct, signed(pct, direction(el, text, pct))


def per_unit(v, qty):
    """قیمت یک واحد؛ عدد صحیح اگر ممکن باشد."""
    v = v / qty
    return int(v) if float(v).is_integer() else round(v, 6)


# ---------- ارز ----------
def parse_currency(soup):
    items = []
    for slug, c in table_rows(soup, "currencies-price",
                              {"sell": "فروش", "buy": "خرید"},
                              {"change": "تغییر", "per_usd": "یک دلار"}):
        name = re.sub(r"\s*[A-Z][A-Z0-9-]*$", "", cell_text(c["name"]))  # حذف کد «USD»
        qty = 100 if re.match(r"صد\s", name) else 1      # «صد ین» -> قیمت یک ین
        buy, sell = to_number(cell_text(c["buy"])), to_number(cell_text(c["sell"]))
        # خرید و فروش نزدیک هم‌اند؛ اختلاف زیاد یعنی ستون اشتباه خوانده شده
        if not name or not buy or not sell or not 0.75 <= buy / sell <= 1.01:
            print(f"  ! ردیف ارز {slug} نامعتبر (خرید={buy}، فروش={sell})", file=sys.stderr)
            continue
        buy, sell = per_unit(buy, qty), per_unit(sell, qty)
        pct, chg = change(c["change"], cell_text(c["change"])) if "change" in c else (None, None)
        items.append({
            "symbol": CURRENCY_SLUGS.get(slug, slug.replace("-", "_")),
            "name": name, "quantity": 1,
            "buy": buy, "sell": sell,
            "price": per_unit((buy + sell) / 2, 1),     # price = میانگین خرید و فروش
            "per_usd": to_number(cell_text(c["per_usd"])) if "per_usd" in c else None,
            "change_percent": chg, "change_percent_abs": pct})
    return items


# ---------- طلا و سکه ----------
def split_row(text):
    """«سکه بهار آزادی ۲۴۹,۰۰۰,۰۰۰ ۰.۰۰% …» -> (نام، [مقدارها])

    مقدارها از انتهای متن جدا می‌شوند، چون خود نام هم عدد دارد («طلای ۱۸ عیار»).
    """
    tokens = text.split()
    i = len(tokens)
    while i and VALUE_TOKEN.fullmatch(ascii_digits(tokens[i - 1])):
        i -= 1
    values, arrow = [], ""
    for t in tokens[i:]:
        if t in ("▲", "▼", "+"):
            arrow += t
        elif not t.startswith("("):      # «(۴۶,۱۷۰)» مبلغ تغییر است
            values.append(arrow + t)
            arrow = ""
    return " ".join(tokens[:i]), values


def signed_number(text):
    v = to_number(text)
    if v is None:
        return None
    return -v if "-" in ascii_digits(text) or "▼" in text else v


def parse_gold(soup):
    """هر قلم یک لینک /gold-price/<slug> است (ردیف جدول یا ردیف‌ِ ساخته‌شده با div)."""
    items, seen = [], set()
    for a in soup.find_all("a", href=True):
        slug = slug_of(a, "gold-price")
        if not slug:
            continue
        symbol = GOLD_SLUGS.get(slug, slug.replace("-", "_"))
        if symbol in seen:
            continue
        name, values = split_row(cell_text(a.find_parent("tr") or a))
        ounce = symbol.startswith("usd_")
        # بازار ایران: قیمت، تغییر، قیمت واقعی، حباب، حباب٪  |  انس جهانی: قیمت، تغییر
        # منوها و کارت‌های بالای صفحه این شکل را ندارند و رد می‌شوند
        if not name or len(values) != (2 if ounce else 5):
            continue
        price = to_number(values[0])
        if not price or not ("%" in ascii_digits(values[1]) or values[1] in ("-", "—", "–")):
            continue
        seen.add(symbol)
        pct, chg = change(a, values[1])
        items.append({
            "symbol": symbol, "name": name, "price": price,
            "unit": "usd" if ounce else "toman",
            "change_percent": chg, "change_percent_abs": pct,
            "real_price": None if ounce else to_number(values[2]),
            "bubble": None if ounce else signed_number(values[3]),
            "bubble_percent": None if ounce else signed_number(values[4])})
    return items


# ---------- رمزارز ----------
def parse_crypto(soup):
    items = []
    for slug, c in table_rows(soup, "crypto-price",
                              {"toman": "تومان", "usd": "دلار"}, {"change": "تغییر"}):
        symbol = slug.upper()
        fa, en = [], []
        for t in cell_text(c["name"]).replace("·", " ").split():
            (en if (en or not FA_RE.search(t)) else fa).append(t)
        if en and en[-1].upper() == symbol:
            en = en[:-1]
        # قیمت تومانی ۰ یعنی بازار داخلی آن را پوشش نمی‌دهد
        toman = to_number(cell_text(c["toman"])) or None
        usd = to_number(cell_text(c["usd"]))
        if toman is None and usd is None:
            continue
        pct, chg = change(c["change"], cell_text(c["change"])) if "change" in c else (None, None)
        items.append({
            "symbol": symbol, "name": " ".join(fa) or None, "name_en": " ".join(en) or None,
            "price": toman, "price_toman": toman,
            # سایت فعلاً فقط یک «تغییر ۲۴ ساعته» می‌دهد (تغییر قیمت تومانی)
            "change_percent_toman": chg, "change_percent_toman_abs": pct,
            "price_usd": usd,
            "change_percent_usd": None, "change_percent_usd_abs": None})
    return items


PARSERS = {"currency": parse_currency, "gold": parse_gold, "crypto": parse_crypto}


def parse_page(category, html):
    """-> (items, site_updated)"""
    soup = BeautifulSoup(html, "lxml")
    items = PARSERS[category](soup)
    m = UPDATED_RE.search(ascii_digits(cell_text(soup)))
    return items, m.group(1).strip() if m else None
