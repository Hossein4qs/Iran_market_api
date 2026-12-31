#!/usr/bin/env python3
"""یکی کردن تاریخچه‌هایی از ریال نرخ که با دو اسم مختلف ذخیره شده‌اند.

از ریشه‌ی پروژه:
    python migrate_rialnerkh_history.py           # فقط گزارش
    python migrate_rialnerkh_history.py --apply   # اعمال (اجرای دوباره بی‌خطر است)
"""
import sys
from pathlib import Path

DIR = Path("history") / "rialnerkh"
RENAMES = {  # اسم قدیمی (history_rialnerkh.py) -> اسمی که scraper می‌نویسد
    **{f"currency_{c}_hav": f"currency_{c}_hawala" for c in "eur gbp aud myr cny try jpy".split()},
    "currency_usd_sherkat": "currency_usd_hawala_sherkat",
    "currency_usd_shakhs": "currency_usd_hawala_shakhs",
    "currency_hav_cad_cheque": "currency_cad_hawala",
    "gold_xau": "gold_xau_toman",
    "gold_bahar": "gold_sekkeh_bahar",
    **{f"crypto_mex_{x}": f"official_{x}" for x in ("usd_buy", "usd_sell", "eur_buy", "eur_sell")},
}


def read(name):
    path = DIR / f"{name}.csv"
    if not path.exists():
        return {}
    lines = path.read_text(encoding="utf-8").split()[1:]
    return {int(ts): price for ts, price in (l.split(",") for l in lines)}


def write(name, rows):
    body = "".join(f"{ts},{rows[ts]}\n" for ts in sorted(rows))
    (DIR / f"{name}.csv").write_text("ts,price\n" + body, encoding="utf-8")


def main(apply):
    changes, remove = {}, []
    for old, new in RENAMES.items():
        if (DIR / f"{old}.csv").exists():
            changes[new] = {**read(old), **read(new)}
            remove.append(old)

    # درهم: کد AED در سایت «حواله» است و AED_NOTE «نقدی»؛ قبلاً حواله در currency_aed ریخته
    if (DIR / "currency_aed_note.csv").exists():
        aed, hawala = read("currency_aed"), read("currency_aed_hawala")
        start = min(hawala, default=float("inf"))   # اولین اجرای scraper
        changes["currency_aed_hawala"] = {**{t: v for t, v in aed.items() if t < start}, **hawala}
        changes["currency_aed"] = {**read("currency_aed_note"),
                                   **{t: v for t, v in aed.items() if t >= start}}
        remove.append("currency_aed_note")

    for name, rows in changes.items():
        print(f"  {name}: {len(read(name))} -> {len(rows)} نقطه")
        if apply:
            write(name, rows)
    if apply:
        for name in remove:
            (DIR / f"{name}.csv").unlink()
    print(f"{len(remove)} فایل اضافه " + ("حذف شد." if apply else "حذف می‌شود؛ با --apply اعمال کن."))


if __name__ == "__main__":
    main("--apply" in sys.argv)
