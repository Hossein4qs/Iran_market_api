"""ابزارهای مشترک بین پارسرهای منابع مختلف."""
import re

DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٫٬،−٪", "01234567890123456789.,,-%")
NUM = r"\d[\d,]*(?:\.\d+)?"
NUM_RE = re.compile(NUM)
FA_RE = re.compile(r"[\u0600-\u06FF]")
BIDI_RE = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069]")  # نویسه‌های نامرئی جهت متن


def ascii_digits(s):
    return s.translate(DIGITS)


def to_number(s):
    """'۲۶۷,۱۰۰' -> 267100 ، '۰.۸۹۰' -> 0.89 ، '-' -> None"""
    m = NUM_RE.search(ascii_digits(s or ""))
    if not m:
        return None
    v = float(m.group().replace(",", ""))
    return int(v) if v.is_integer() else v


def norm(name):
    """نرمال‌سازی نام برای جستجو در دیکشنری‌ها"""
    s = ascii_digits(name).replace("ي", "ی").replace("ك", "ک")
    return re.sub(r"[\s\u200c()]+", "", s)


def cell_text(el):
    t = re.sub(r"\s+", " ", BIDI_RE.sub("", el.get_text(" ", strip=True))).strip()
    return t.replace("ي", "ی").replace("ك", "ک")   # یکدست‌سازی حروف عربی/فارسی


def direction(el, text, pct):
    """جهت تغییر را از علامت منفی، فلش یا کلاس CSS حدس می‌زند؛ اگر نشد None."""
    if pct == 0:
        return "flat"
    if "-" in ascii_digits(text) or "▼" in text or "↓" in text:
        return "down"
    if "▲" in text or "↑" in text or "+" in text:
        return "up"
    classes = []
    for node in [el, *el.find_all(True)]:
        classes += node.get("class", [])
    joined = " ".join(classes).lower()
    if re.search(r"(?:^|[\s_-])(down|red|negative|fall|danger|bearish|decrease)(?:$|[\s_-])", joined):
        return "down"
    if re.search(r"(?:^|[\s_-])(up|green|positive|rise|success|bullish|increase)(?:$|[\s_-])", joined):
        return "up"
    return None


def signed(pct, d):
    """درصد با علامت؛ اگر جهت معلوم نباشد None (مقدار خام در *_abs می‌ماند)."""
    if pct is None or d is None:
        return None
    return -abs(pct) if d == "down" else abs(pct)
