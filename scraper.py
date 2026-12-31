#!/usr/bin/env python3
"""اجرای همه‌ی منابع قیمت (پوشه‌ی sources/) -> برای هر منبع یک فایل data/<id>.json

تگ هر قیمت <دسته>:<نماد> است (مثل currency:usd) و بین همه‌ی منابع یکسان است.
علاوه بر آن، قیمت هر تگ در history/<id>/<دسته>_<نماد>.csv هم ذخیره می‌شود
(برای ساخت نمودار قیمت).
"""
import json
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

from sources import SOURCES
from sources.common import ascii_digits
from sources.tags import make_tag

OUT = Path("data")
DEBUG = Path("debug")
HISTORY = Path("history")
HISTORY_EVERY_MIN = 60  # هر چند دقیقه یک نقطه در تاریخچه ذخیره شود
TEHRAN = timezone(timedelta(hours=3, minutes=30))
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"),
    "Accept-Language": "fa-IR,fa;q=0.9,en;q=0.5",
}


def fetch(session, url, attempts=3):
    last = None
    for i in range(attempts):
        try:
            r = session.get(url, headers=HEADERS, timeout=30)
            r.raise_for_status()
            r.encoding = "utf-8"
            return r.text
        except requests.RequestException as e:
            last = e
            print(f"  ! تلاش {i + 1}/{attempts} ناموفق: {e}", file=sys.stderr)
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"دریافت {url} ممکن نشد: {last}")


def load_previous(src_id):
    try:
        return json.loads((OUT / f"{src_id}.json").read_text(encoding="utf-8"))["categories"]
    except Exception:
        return {}


def is_junk(symbol):
    """نمادِ تماماً عددی یعنی پارسر به‌جای نام، یک قیمت خوانده است."""
    return bool(re.fullmatch(r"[\d.,_%+-]*", ascii_digits(str(symbol))))


def validate(src, category, items):
    """اگر خروجی پارسر قابل‌اعتماد نباشد RuntimeError می‌دهد."""
    min_items = src.MIN_ITEMS.get(category, 1)
    if len(items) < min_items:
        raise RuntimeError(f"فقط {len(items)} ردیف پیدا شد (حداقل {min_items})؛ "
                           "ساختار صفحه احتمالاً عوض شده")
    junk = [it["symbol"] for it in items if is_junk(it["symbol"])]
    if junk:
        raise RuntimeError(f"نماد عددی ({junk[0]})؛ ستون‌ها اشتباه خوانده شده‌اند")
    required = set(getattr(src, "REQUIRED", {}).get(category, ()))
    missing = required - {str(it["symbol"]).lower() for it in items}
    if missing:
        raise RuntimeError(f"نمادهای ضروری پیدا نشدند: {', '.join(sorted(missing))}")


def scrape_source(session, src):
    """-> (دیکشنری فایل منبع، تعداد دسته‌های ناموفق)"""
    prev_cats = load_previous(src.ID)
    categories, failed = {}, 0
    pages = {}  # چند دسته می‌توانند یک URL مشترک داشته باشند؛ هر URL یک بار دریافت می‌شود
    for category, (title, path) in src.PAGES.items():
        url = src.BASE + path
        fetched = url not in pages
        try:
            if fetched:
                print(f"→ [{src.ID}] {url}", file=sys.stderr)
                pages[url] = fetch(session, url)
            html = pages[url]
            items, site_updated = src.parse_page(category, html)
            try:
                validate(src, category, items)
            except RuntimeError:
                DEBUG.mkdir(exist_ok=True)
                (DEBUG / f"{src.ID}_{category}.html").write_text(html, encoding="utf-8")
                raise
            # tag همیشه اولین کلید آیتم است
            items = [{"tag": make_tag(category, it["symbol"]), **it} for it in items]
            categories[category] = {"title": title, "url": url,
                                    "site_updated": site_updated, "items": items}
            print(f"  {len(items)} مورد", file=sys.stderr)
        except Exception as e:
            print(f"::warning::{src.ID}/{category}: {e}", file=sys.stderr)
            failed += 1
            old = prev_cats.get(category, {"title": title, "items": []})
            kept = [it for it in old["items"] if not is_junk(it.get("symbol", ""))]
            categories[category] = {**old, "items": kept, "stale": True, "error": str(e)[:300]}
        if fetched:
            time.sleep(1.5)
    return categories, failed


def check_unique_tags(src_id, categories):
    seen = set()
    for cat, c in categories.items():
        for it in c["items"]:
            if it["tag"] in seen:
                print(f"::warning::[{src_id}] tag تکراری: {it['tag']}", file=sys.stderr)
            seen.add(it["tag"])
    return len(seen)


def _last_ts(path):
    """timestamp آخرین ردیف فایل CSV (بدون خواندن کل فایل)؛ اگر نبود 0"""
    try:
        with path.open("rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 64))
            last = f.read().decode("utf-8", errors="ignore").strip().splitlines()[-1]
        return int(last.split(",")[0])
    except Exception:
        return 0


def append_history(src_id, categories, now):
    """قیمت هر آیتم را به history/<src_id>/<tag>.csv اضافه می‌کند (ستون‌ها: ts,price)"""
    ts = int(now.timestamp())
    gap = HISTORY_EVERY_MIN * 60 - 300  # ۵ دقیقه تلورانس برای تأخیر GitHub Actions
    added = 0
    for cat in categories.values():
        if cat.get("stale"):  # داده‌ی کهنه را وارد تاریخچه نکن
            continue
        for it in cat["items"]:
            price = it.get("price")
            if price is None:
                continue
            path = HISTORY / src_id / (it["tag"].replace(":", "_") + ".csv")
            path.parent.mkdir(parents=True, exist_ok=True)
            if ts - _last_ts(path) < gap:
                continue
            is_new = not path.exists()
            with path.open("a", encoding="utf-8", newline="") as f:
                if is_new:
                    f.write("ts,price\n")
                f.write(f"{ts},{price}\n")
            added += 1
    return added


def main():
    OUT.mkdir(exist_ok=True)
    HISTORY.mkdir(exist_ok=True)
    total_failed = 0  # تعداد دسته‌های ناموفق در همه‌ی منابع
    with requests.Session() as session:
        for src in SOURCES:
            categories, failed = scrape_source(session, src)
            total_failed += failed
            if failed == len(src.PAGES):
                print(f"::error::[{src.ID}] هیچ دسته‌ای خوانده نشد؛ data/{src.ID}.json تغییر نکرد.",
                      file=sys.stderr)
                continue
            total = check_unique_tags(src.ID, categories)
            now = datetime.now(timezone.utc)
            (OUT / f"{src.ID}.json").write_text(json.dumps({
                "source": {"id": src.ID, "name": src.NAME, "url": src.BASE},
                "unit": "تومان (مگر آنکه در آیتم unit=usd باشد)",
                "updated_at_utc": now.isoformat(timespec="seconds"),
                "updated_at_tehran": now.astimezone(TEHRAN).isoformat(timespec="seconds"),
                "categories": categories,
            }, ensure_ascii=False, indent=2), encoding="utf-8")
            hist = append_history(src.ID, categories, now)
            print(f"✓ [{src.ID}] {total} قیمت ذخیره شد، {hist} نقطه به تاریخچه اضافه شد"
                  + (f" ({failed} دسته ناموفق)" if failed else ""), file=sys.stderr)
    if total_failed:
        # بعد از ذخیره‌ی داده‌های سالم، اجرا را قرمز کن تا خرابی بی‌خبر نماند
        print(f"::error::{total_failed} دسته خوانده نشد (جزئیات در هشدارهای بالا)", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
