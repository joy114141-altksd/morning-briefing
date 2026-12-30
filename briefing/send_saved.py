# -*- coding: utf-8 -*-
"""
노트북이 미리 올려둔 오늘 식단(menus 브랜치의 menus.json)을 텔레그램으로 보낸다. 학교 사이트에는 접속하지 않는다.
사용법: python send_saved.py <menus.json> [--dry-run] [--date YYYY-MM-DD]
보냈으면 'sent' 를 GITHUB_OUTPUT 에 적는다. 저장된 식단이 없으면 아무것도 보내지 않는다 (노트북을 켤 때 노트북이 보냄).
"""
import argparse
import json
import os
import sys
from datetime import date, datetime
from pathlib import Path

import briefing
import weather


def message(day, saved, config):
    if saved["empty"]:  # 휴무인지, 아직 안 올라온 건지 구분할 수 없음
        return f"<b>{briefing.day_label(day)}</b> 식단이 없거나 아직 안 올라왔어요 ({saved['checked']} 확인)"
    w = weather.get(day, config.get("weather", {}), None, log=briefing.log)
    return saved["text"].replace("</b>", f"</b> {w}", 1) if w else saved["text"]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("file")
    p.add_argument("--date")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    day = date.fromisoformat(a.date) if a.date else datetime.now(briefing.KST).date()
    path = Path(a.file)
    saved = (json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}).get(day.isoformat())
    if day.weekday() >= 5 or not saved:
        print(f"{day}: 보낼 식단 없음")
        return 0
    text = message(day, saved, json.loads(briefing.CONFIG_PATH.read_text(encoding="utf-8")))
    if a.dry_run:
        print(text)
    elif not briefing.send_telegram_message(os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"], text):
        return 1
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"sent={day}\n")
    print("보냄")
    return 0


if __name__ == "__main__":
    sys.exit(main())
