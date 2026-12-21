# -*- coding: utf-8 -*-
"""
봉룡학사(자과캠 기숙사) 식단 읽기
--------------------------------
주간 식단표 페이지(dorm_restaurant_table.jsp)는 달력만 있고, 실제 메뉴는 아래 페이지를 iframe 으로 불러온다.
    https://dorm.skku.edu/_custom/skku/_common/board/schedule_menu/food_menu_page.jsp?date=YYYY-MM-DD&board_no=61&lng=ko

구조 (2026-11-25 저장본 기준)
    <p class="board-menu-date">2026-11-25</p>
    <div id="foodlist01"> 아침 / foodlist02 점심 / foodlist03 저녁
      <ul><li>
        <span class="board-menu-title0N">공통</span>          <- 코너 이름 (신관 / 공통 / Take-out(공통) ...)
        <p>11:30~13:00,부대햄김치덮밥,우동국,김말이튀김,단무지</p>  <- "시간,메뉴1,메뉴2,..."
      </li></ul>
    </div>
"""

import re
import unicodedata
from datetime import date

from bs4 import BeautifulSoup

import web

MENU_URL = "https://dorm.skku.edu/_custom/skku/_common/board/schedule_menu/food_menu_page.jsp"
PAGE_URL = "https://dorm.skku.edu/dorm_suwon/lifeguide/dorm_restaurant_table.jsp"
BOARD_NO = "61"

TOTAL_FETCH_SECONDS = 360  # 최대 6분까지 재시도 (아침 메시지가 너무 늦지 않게)

# 메인 메뉴로 치지 않을 밥 종류 (첫 항목이 밥이면 그 다음 항목을 메인으로)
RICE = {"밥", "쌀밥", "백미밥", "잡곡밥", "흑미밥", "현미밥", "보리밥", "기장밥", "귀리밥"}

TIME_RE = re.compile(r"^\s*(\d{1,2}:\d{2}\s*[~\-]\s*\d{1,2}:\d{2})\s*,?\s*")
PRICE_RE = re.compile(r"\*\s*[\d,]+\s*(원)?\s*\*")  # 특식 가격 표시 "*6,500*"
NO_MENU_RE = re.compile(r"식단이\s*없습니다")       # 식단 없는 날 안내 문구


class MenuPageError(Exception):
    """페이지는 받았지만 식단 구조를 찾지 못함 (사이트 구조 변경, 오류 페이지 등)"""


def menu_url(day: date) -> str:
    return f"{MENU_URL}?date={day.isoformat()}&board_no={BOARD_NO}&lng=ko"


def fetch_menu_html(day: date, log=print) -> str:
    return web.fetch_html(menu_url(day), TOTAL_FETCH_SECONDS, log=log)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()


def split_items(text: str) -> list:
    """쉼표로 나누되 괄호 안의 쉼표는 나누지 않는다."""
    items, buf, depth = [], "", 0
    for ch in text:
        if ch in "([{（":
            depth += 1
        elif ch in ")]}）" and depth:
            depth -= 1
        if ch == "," and depth == 0:
            items.append(buf)
            buf = ""
        else:
            buf += ch
    items.append(buf)
    out = []
    for it in items:
        it = it.split(" / ")[0]  # "깍두기 / 1종과일(사과)" -> 뒤쪽 덧붙임 제거
        it = it.strip(" *")
        if it:
            out.append(it)
    return out


def parse_corner_text(text: str) -> dict:
    """'11:30~13:00,*6,500*뚝배기돼지갈비찜,쌀밥,...' -> {"time", "items", "special"}"""
    text = _clean(text)
    time_str = ""
    m = TIME_RE.match(text)
    if m:
        time_str = re.sub(r"\s+", "", m.group(1))
        text = text[m.end():]
    special = bool(PRICE_RE.search(text))
    text = PRICE_RE.sub("", text)
    return {"time": time_str, "items": split_items(text), "special": special}


def main_dish(items: list) -> str:
    for it in items:
        if it.replace(" ", "") not in RICE:
            return it
    return items[0] if items else ""


def parse_menu(html: str, meals: list) -> dict:
    """
    반환: {"date": "YYYY-MM-DD" | None,
           "meals": {"점심": [{"corner", "time", "items", "special"}, ...], ...}}
    meals: config 의 meals 목록 ([{"name": "점심", "tab": "foodlist02"}, ...])
    """
    soup = BeautifulSoup(html, "html.parser")
    date_el = soup.select_one(".board-menu-date")
    page_date = _clean(date_el.get_text()) if date_el else None

    wrap = soup.select_one(".board-foodlist-wrap")
    result = {}
    for meal in meals:
        box = soup.find(id=meal["tab"])
        corners = []
        if box is not None:
            for li in box.select("li"):
                title = li.find("span")
                body = li.find("p")
                if not title or not body:
                    continue
                corner = _clean(title.get_text())
                parsed = parse_corner_text(body.get_text(" "))
                if not parsed["items"]:
                    continue
                parsed["corner"] = corner
                corners.append(parsed)
        result[meal["name"]] = corners

    # 식단이 없는 날(주말·공휴일)은 메뉴 대신 "오늘의 식단이 없습니다." 문구만 나온다.
    # 방학에는 아침 탭에만 이 문구가 나오고 점심·저녁은 있으므로, 끼니를 하나도 못 읽었을 때만 '식단 없음'.
    if not any(result.values()):
        if NO_MENU_RE.search(_clean(soup.get_text(" "))):
            return {"date": page_date, "meals": result, "no_menu": True}
        if wrap is None:
            raise MenuPageError("식단 영역(.board-foodlist-wrap)을 찾지 못함")
    return {"date": page_date, "meals": result, "no_menu": False}


def pick(menu: dict, corners: list, log=None) -> dict:
    """
    원하는 코너만 남긴다 (이름이 정확히 같은 것만: '공통'은 'Take-out(공통)'과 다름).
    그 끼니에 원하는 코너가 없으면(방학 등으로 코너 이름이 바뀐 경우) Take-out·특식이 아닌 첫 코너를 쓴다.
    """
    wanted = {_clean(c) for c in corners}
    out = {}
    for meal, items in menu["meals"].items():
        chosen = [c for c in items if c["corner"] in wanted]
        if not chosen:
            normal = [c for c in items if "take" not in c["corner"].lower() and not c.get("special")]
            if normal:
                chosen = normal[:1]
                if log:
                    log(f"  ({meal}: {'/'.join(corners)} 코너가 없어 '{chosen[0]['corner']}' 코너를 씀)")
        out[meal] = chosen
    return out
