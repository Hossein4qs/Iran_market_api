![last update](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2FHossein4qs%2FIran_market_api%2Fmain%2Fdata%2Falanchand.json&query=%24.updated_at_tehran&label=last%20update&color=blue)

<div dir="rtl">

# &rlm;Iran Market API

قیمت ارز، طلا، سکه و رمزارز بازار ایران، به شکل JSON. رایگان، بدون توکن و بدون ثبت‌نام.

سرور و دیتابیسی هم در کار نیست: GitHub Actions قیمت‌ها رو از سه سایت می‌خونه و توی همین ریپو ذخیره می‌کنه، تو هم مستقیم از GitHub می‌خونیشون.

🔗 **[دموی آنلاین](https://hossein4qs.github.io/Iran_market_api/)**

<p align="center">
  <img src="docs/screenshots/currency.png" alt="جدول قیمت ارز" width="100%">
</p>

<p align="center">
  <img src="docs/screenshots/chart.png" alt="نمودار تاریخچه‌ی دلار" width="68%">
  <img src="docs/screenshots/mobile.png" alt="نمای موبایل در حالت تیره" width="28%">
</p>

## شروع سریع

هر منبع یه فایل جدا داره:

| منبع | آدرس JSON |
|---|---|
| [الان‌چند](https://alanchand.com) | `https://raw.githubusercontent.com/Hossein4qs/Iran_market_api/main/data/alanchand.json` |
| [ریال نرخ](https://rialnerkh.com) | `https://raw.githubusercontent.com/Hossein4qs/Iran_market_api/main/data/rialnerkh.json` |
| [بها۲۴](https://baha24.com) | `https://raw.githubusercontent.com/Hossein4qs/Iran_market_api/main/data/baha24.json` |

قیمت دلار با جاوااسکریپت:

```js
const url = "https://raw.githubusercontent.com/Hossein4qs/Iran_market_api/main/data/alanchand.json";
const data = await (await fetch(url)).json();

const usd = data.categories.currency.items.find(i => i.tag === "currency:usd");
console.log(usd.price); // تومان
```

و با پایتون:

```python
import requests

url = "https://raw.githubusercontent.com/Hossein4qs/Iran_market_api/main/data/alanchand.json"
data = requests.get(url, timeout=30).json()

usd = next(i for i in data["categories"]["currency"]["items"] if i["tag"] == "currency:usd")
print(usd["price"])
```

## هر منبع چی داره؟

| دسته | الان‌چند | ریال نرخ | بها۲۴ |
|---|---|---|---|
| `currency` (ارز) | خرید و فروش | یک قیمت | یک قیمت |
| `gold` (طلا، سکه، انس) | با حباب و قیمت واقعی | با حباب | ✓ |
| `crypto` (رمزارز) | تومان و دلار | فقط تومان | تومان و دلار |
| `official` (نرخ رسمی) | — | ✓ | — |
| `commodity` (نفت برنت) | — | — | ✓ |

## شکل خروجی

```json
{
  "source": { "id": "alanchand", "name": "الان چند", "url": "https://alanchand.com" },
  "updated_at_utc": "...",
  "updated_at_tehran": "...",
  "categories": {
    "currency": {
      "title": "ارز",
      "items": [
        {
          "tag": "currency:usd",
          "symbol": "usd",
          "name": "دلار آمریکا",
          "price": 297900,
          "buy": 296400,
          "sell": 299400,
          "change_percent": 1.11
        }
      ]
    }
  }
}
```

### چیزهایی که خوبه بدونی

- &rlm;**`tag` بین منابع یکسانه** (`currency:usd`، `gold:18ayar`، `crypto:btc`). برای مقایسه‌ی دو منبع همین کافیه.
- **قیمت‌ها تومانن**، مگه اینکه آیتم `"unit": "usd"` داشته باشه (مثل انس طلا و نفت).
- **`price` قیمت اصلیه.** توی الان‌چند میانگین خرید و فروشه.
- **ارزهای «صدتایی»** (مثل ین) به قیمت یک واحد تبدیل می‌شن.
- **رمزارزها:** قیمت دلاری توی `price_usd` و تغییرشون توی `change_percent_toman` یا `change_percent_usd` میاد. بها۲۴ قیمت‌ها رو به تتر می‌ده و قیمت تومانی از ضرب در قیمت تتر حساب می‌شه.
- **`"stale": true`** یعنی اون دسته توی اجرای آخر خونده نشده و داده‌ی قبلی رو می‌بینی.
- **داده‌ی پرت:** هر چی منبع نشون بده ذخیره می‌شه و گاهی خود سایت عدد اشتباه می‌ده. برای کار حساس، دو منبع رو با هم مقایسه کن.

## تاریخچه‌ی قیمت

هر قلم یه فایل CSV با ستون‌های `ts` (ثانیه‌ی یونیکس) و `price` داره، با حداکثر حدود یه نقطه در ساعت:

```
history/<منبع>/<دسته>_<نماد>.csv
```

مثلاً [`history/alanchand/currency_usd.csv`](history/alanchand/currency_usd.csv). نمودارهای دمو از همین فایل‌ها ساخته می‌شن.

## هر چند وقت آپدیت می‌شه؟

&rlm;workflow برای هر ۱۵ دقیقه تنظیم شده، ولی GitHub اجراهای زمان‌بندی‌شده رو عقب می‌ندازه و در عمل معمولاً **روزی چند بار** اجرا می‌شه. قبل از استفاده `updated_at_utc` رو چک کن. خود `raw.githubusercontent.com` هم چند دقیقه کش داره.

## اجرا روی سیستم خودت

```bash
pip install -r requirements.txt
python scraper.py
```

خروجی توی `data/` و `history/` ساخته می‌شه.

## راه‌اندازی روی ریپوی خودت

1. ریپو رو فورک کن.
2. از Settings ← Actions ← General گزینه‌ی **Read and write permissions** رو فعال کن.
3. از تب Actions، workflow با اسم *Update prices* رو فعال کن و یه بار دستی اجراش کن.
4. اگه صفحه‌ی دمو رو هم می‌خوای، از Settings ← Pages شاخه‌ی `main` رو انتخاب کن.

## ساختار پروژه

| مسیر | کارش |
|---|---|
| `scraper.py` | همه‌ی منابع رو اجرا و خروجی رو ذخیره می‌کنه |
| `sources/` | هر سایت یه پارسر جدا |
| `data/` | آخرین قیمت‌ها |
| `history/` | تاریخچه‌ی قیمت‌ها |
| `index.html` | صفحه‌ی دمو |
| `history_rialnerkh.py` | وارد کردن تاریخچه‌ی قدیمی از ریال نرخ |

## اضافه کردن منبع جدید

1. یه فایل توی `sources/` بساز (نمونه: `sources/baha24.py`) با `ID`، `NAME`، `BASE`، `PAGES`، `MIN_ITEMS` و تابع `parse_page(category, html)` که `(items, site_updated)` برمی‌گردونه.
2. هر آیتم حداقل `symbol`، `name` و `price` داشته باشه. نمادها رو مثل بقیه‌ی منابع انتخاب کن تا `tag`ها یکی بشن؛ خود `tag` رو `scraper.py` می‌سازه.
3. ماژول رو به `SOURCES` توی `sources/__init__.py` و `id`ش رو به `SOURCE_IDS` توی `index.html` اضافه کن. اگه دسته‌ی تازه‌ای داری، ستون‌هاش رو هم به `COLS` اضافه کن.

## وقتی چیزی خراب می‌شه

سایت‌ها هر وقت بخوان ظاهرشون رو عوض می‌کنن. در این حالت:

- داده‌های سالم ذخیره می‌شن و دسته‌ی خراب `stale` می‌شه.
- workflow قرمز می‌شه تا خبردار بشی.
- HTML صفحه‌ی مشکل‌دار با اسم `debug-html` توی artifactهای همون اجرا می‌مونه.

## شرایط استفاده

داده‌ها مال سایت‌های منبعن و این پروژه فقط اون‌ها رو می‌خونه. قبل از استفاده‌ی عمومی یا تجاری، شرایط هر سایت رو چک کن:

- **الان‌چند** یه [وب‌سرویس رسمی](https://alanchand.com/media/api) با توکن داره.
- **بها۲۴** هم [API پولی](https://baha24.com/pricing) داره.
- **ریال نرخ** اسکرپ رو صریحاً ممنوع نکرده، ولی بازنشر بخش قابل‌توجهی از سایت بدون اجازه‌ی کتبی رو مجاز نمی‌دونه.

اگه پروژه‌ات جدیه، سراغ API رسمی برو. قیمت‌ها فقط برای اطلاع‌رسانی‌ان و مبنای معامله نیستن.

## مشارکت

&rlm;Issue و PR خوشحالم می‌کنه، مخصوصاً برای منبع جدید و نمادهای جاافتاده.

</div>
