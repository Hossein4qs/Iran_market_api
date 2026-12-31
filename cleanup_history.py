#!/usr/bin/env python3
"""حذف فایل‌های تاریخچه‌ای که به‌خاطر خرابی پارسر ساخته شدند (مثل currency_295,000.csv).

از ریشه‌ی پروژه اجرا شود:
    python cleanup_history.py           # فقط گزارش می‌دهد
    python cleanup_history.py --apply   # حذف می‌کند
"""
import re
import sys
from pathlib import Path

JUNK = re.compile(r"(currency|gold|crypto|official)_[\d,.]+")  # نماد فقط عدد است

junk = [p for p in Path("history").glob("*/*.csv") if JUNK.fullmatch(p.stem)]
print(f"{len(junk)} فایل خراب پیدا شد")
for p in sorted(junk)[:5]:
    print("  مثلاً:", p)
if "--apply" in sys.argv:
    for p in junk:
        p.unlink()
    print("حذف شدند. تغییرات را commit کنید.")
elif junk:
    print("برای حذف: python cleanup_history.py --apply")
