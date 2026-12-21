#!/usr/bin/env python3
"""One-time China Airlines Taiwan promotions digest to Telegram.

Runs only on 2026-12-23 in Asia/Taipei. It reads public China Airlines
promotion pages and sends the extracted page content with official links.
"""
from datetime import datetime
from html.parser import HTMLParser
from zoneinfo import ZoneInfo
import os
import re
import sys

import requests

TAIPEI = ZoneInfo("Asia/Taipei")
TARGET_DATE = "2026-12-23"
SOURCES = [
    ("華航官方活動／促銷", "https://party67.china-airlines.com/zh"),
    ("華航小花GO精選航班", "https://flights.china-airlines.com/zh-tw/limited-time_seats_sale"),
    ("華航官方最新活動", "https://www.china-airlines.com/tw/zh/itinerary-booking/exclusive-offers/latest-events"),
]
TIMEOUT = 25


class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript", "svg"):
            self.skip_depth += 1
        if tag in ("p", "li", "h1", "h2", "h3", "h4", "br", "tr"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "svg") and self.skip_depth:
            self.skip_depth -= 1
        if tag in ("p", "li", "h1", "h2", "h3", "h4", "tr"):
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip_depth:
            text = re.sub(r"\\s+", " ", data).strip()
            if text:
                self.parts.append(text)


def page_text(url):
    response = requests.get(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; LobsterAI/1.0)"},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    parser = TextExtractor()
    parser.feed(response.text)
    return response.url, parser.parts


def telegram_send(message):
    token = os.environ.get("BOT_TOKEN", "").strip()
    chat_id = os.environ.get("CHAT_ID", "").strip()
    if not token or not chat_id:
        raise RuntimeError("Missing GitHub Secrets BOT_TOKEN or CHAT_ID")
    response = requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={"chat_id": chat_id, "text": message, "disable_web_page_preview": True},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    payload = response.json()
    if not payload.get("ok"):
        raise RuntimeError(f"Telegram API rejected message: {payload}")
    print("Telegram accepted message_id:", payload["result"]["message_id"])


def main():
    now = datetime.now(TAIPEI)
    if now.date().isoformat() != TARGET_DATE:
        print(f"One-time digest is only enabled for {TARGET_DATE}; today is {now.date()}.")
        return 0

    sections = [
        "🦞 龍蝦 AI｜華航官方促銷整理",
        f"查詢時間：{now:%Y-%m-%d %H:%M}（台北時間）",
        "資料來源：華航官方網站；票價與座位以官網即時查詢為準。",
        "",
    ]
    failures = []
    keywords = ("優惠", "購票", "出發", "折", "TWD", "NT$", "台北", "航線", "售完", "期間", "日期", "票價")
    for label, url in SOURCES:
        try:
            final_url, parts = page_text(url)
            unique = []
            seen = set()
            for item in parts:
                item = re.sub(r"\\s+", " ", item).strip()
                if len(item) < 3 or item in seen:
                    continue
                seen.add(item)
                if any(word in item for word in keywords):
                    unique.append(item)
            sections.append(f"【{label}】")
            if unique:
                sections.extend(f"• {line[:220]}" for line in unique[:14])
            else:
                sections.append("• 頁面已連線，但未擷取到可辨識的優惠文字，請點官方頁查看。")
            sections.append(f"官方頁：{final_url}")
            sections.append("")
        except Exception as exc:
            failures.append(f"{label}: {type(exc).__name__}: {exc}")
            sections.extend([f"【{label}】", "• 本次讀取失敗，請直接查看官方頁。", f"官方頁：{url}", ""])

    if failures:
        sections.append("讀取提醒：" + "；".join(failures)[:900])
    sections.append("訂票入口（華航官網）：https://booking.china-airlines.com/booking/Index?country=tw&locale=zh&cc=ib")
    sections.append("注意：此通知整理官方活動頁資訊，不代表已確認特定日期／航班的即時含稅票價。")
    telegram_send("\n".join(sections)[:3900])
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
