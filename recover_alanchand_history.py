#!/usr/bin/env python3
"""بازیابی تاریخچه‌ی الان‌چند از commitهای git برای دوره‌ای که پارسر خراب بود.

در آن دوره data/alanchand.json این‌طور ذخیره می‌شد (ترتیب ردیف‌ها همان ترتیب سایت است):
  ارز:  name = قیمت فروش، buy = قیمت خرید
  طلا:  name = قیمت ۱۸ عیار (ردیف اول = جدیدترین)
رمزارز و بقیه‌ی قلم‌های طلا ذخیره نشده‌اند و قابل بازیابی نیستند.

از ریشه‌ی پروژه (clone کامل، نه shallow):
    python recover_alanchand_history.py           # فقط گزارش
    python recover_alanchand_history.py --apply
"""
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from sources.common import to_number

DATA = "data/alanchand.json"
DIR = Path("history") / "alanchand"
GAP = 3300   # همان فاصله‌ی scraper.py
# ترتیب ۳۸ ردیف اصلی جدول ارز
MAIN = ("usd eur aed try gbp cny cad aud rub iqd myr gel azn amd thb omr inr pkr jpy sar afn sek chf "
        "qar krw nok nzd sgd hkd kwd dkk bhd tjs tmt kgs syp brl ars").split()
USD_OTHER = ["usd_hawala", "usd_istanbul", "usd_sulaymaniyah", "usd_herat"]
PER_100 = {"iqd", "amd", "jpy", "krw", "syp"}


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8",
                          check=True).stdout


def num(v):
    return int(v) if float(v).is_integer() else round(v, 6)


def currency_points(items):
    """-> {نماد: قیمت}؛ اگر چیدمان با انتظار جور نباشد، خالی."""
    if len(items) < len(MAIN):
        return {}
    # فقط دلار و حواله‌های دلار «یک دلار چند؟» ندارند
    empty = [i.get("per_usd") is None for i in items]
    if not empty[0] or any(empty[1:len(MAIN)]) or not all(empty[len(MAIN):]):
        return {}
    rows = dict(zip(MAIN, items))
    rest = items[len(MAIN):]
    # وقتی دو حواله‌ی دلار هم‌قیمت بوده‌اند یکی حذف شده و معلوم نیست کدام؛ رد می‌شوند
    if len(rest) == len(USD_OTHER):
        rows.update(zip(USD_OTHER, rest))
    out = {}
    for symbol, it in rows.items():
        sell, buy = to_number(it.get("name")), it.get("buy")
        if sell and buy and 0.75 <= buy / sell <= 1.01:
            qty = 100 if symbol in PER_100 else 1
            out[symbol] = num((buy + sell) / 2 / qty)
    # حواله و استانبولِ یورو هم‌قیمت یورو بوده‌اند (به همین دلیل از داده حذف شده‌اند)
    if "eur" in out:
        out["eur_hawala"] = out["eur_istanbul"] = out["eur"]
    return out


def main(apply):
    if git("rev-parse", "--is-shallow-repository").strip() == "true":
        sys.exit("clone ناقص است؛ اول اجرا کن: git fetch --unshallow")
    series = {}   # (دسته، نماد) -> {ts: price}
    for commit in git("log", "--format=%H", "--reverse", "--", DATA).split():
        try:
            data = json.loads(git("show", f"{commit}:{DATA}"))
            ts = int(datetime.fromisoformat(data["updated_at_utc"]).timestamp())
            cats = data["categories"]
        except (subprocess.CalledProcessError, ValueError, KeyError):
            continue
        for category in ("currency", "gold"):
            cat = cats.get(category, {})
            items = cat.get("items") or []
            # فقط داده‌ی خراب (اسم عددی) و تازه
            if cat.get("stale") or not items or to_number(items[0].get("name")) is None:
                continue
            points = (currency_points(items) if category == "currency"
                      else {"18ayar": num(to_number(items[0]["name"]))})
            for symbol, price in points.items():
                series.setdefault((category, symbol), {})[ts] = price

    total = 0
    for (category, symbol), points in sorted(series.items()):
        path = DIR / f"{category}_{symbol}.csv"
        rows = {}
        if path.exists():
            for line in path.read_text(encoding="utf-8").split()[1:]:
                ts, price = line.split(",")
                rows[int(ts)] = price
        added = 0
        for ts, price in sorted(points.items()):
            if all(abs(ts - t) >= GAP for t in rows):
                rows[ts] = price
                added += 1
        total += added
        if apply and added:
            path.parent.mkdir(parents=True, exist_ok=True)
            body = "".join(f"{t},{rows[t]}\n" for t in sorted(rows))
            path.write_text("ts,price\n" + body, encoding="utf-8")
    print(f"{total} نقطه در {len(series)} سری " + ("اضافه شد." if apply else "قابل بازیابی است؛ با --apply اعمال کن."))


if __name__ == "__main__":
    main("--apply" in sys.argv)
