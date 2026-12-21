# -*- coding: utf-8 -*-
"""
학교 홈페이지 식당 메뉴 읽기 (자과캠 행단골·해오름 등 같은 페이지 틀)
-----------------------------------------------------------------
    https://www.skku.edu/skku/campus/support/welfare_11_m.do
        ?mode=info&srDt=YYYY-MM-DD&srCategory=<B|L|D>&conspaceCd=<건물>&srResId=<식당>&srShowTime=W
    srCategory: B 조식 / L 중식 / D 석식,  srShowTime=W: 그 주 월~금이 한 페이지에

    행단골식당  conspaceCd=20201104  srResId=3
    해오름식당  conspaceCd=20201251  srResId=12   (공대식당, 제2공학관 지하1층)

구조 (2026-11-26 행단골 조식 저장본 기준)
    <div class="cafeteria_info"> ... <pre>○학기 중: 조식-08:00~09:00,중식-11:00~13:30 ...</pre>
    <div class="weeListWrap">
      <div class="weeListTit"> 목 (11.26) </div>
      <div class="weeListCont">                     <- 코너 하나
        <h6>1F 피키피커스 <span>코너</span></h6>
        <ul><li><span>메뉴</span><pre>
            [♥천원의아침밥:일반식♥]                 <- 구분 표시 (없는 식당도 있음)
            참치김치찌개
            ...
        </pre></li></ul>
      </div>
    </div>
"""

import re
import unicodedata
from datetime import date

from bs4 import BeautifulSoup

import web

PAGE_URL = "https://www.skku.edu/skku/campus/support/welfare_11_m.do"
TOTAL_FETCH_SECONDS = 180

DAY_RE = re.compile(r"\((\d{1,2})\.(\d{1,2})\)")
HEADER_RE = re.compile(r"^\[(.*)\]$")
TIME_WORDS = {"B": "조식|아침", "L": "중식|점심", "D": "석식|저녁"}
PRICE_RE = re.compile(r"(?:[₩￦]\s*(\d{1,3}(?:,\d{3})+|\d{3,6}))|(?:(\d{1,3}(?:,\d{3})+|\d{3,6})\s*원)")

# 메인으로 치지 않을 항목 (밥, 국물 곁들임, 김치류)
NOT_MAIN = re.compile(r"^(쌀밥|밥|백미밥|잡곡밥|흑미밥|현미밥|기장밥|보리밥)(/.*)?$|김치$|깍두기$|단무지$|숭늉$")
ORIGIN_RE = re.compile(r"\s*[\[(（][^\])）]*(국내산|산\b|:)[^\])）]*[\])）]")  # "(돈육:국내산)" 같은 원산지 표기


class MenuPageError(Exception):
    """페이지는 받았지만 식단 구조를 찾지 못함"""


def menu_url(day: date, category: str, conspace_cd: str, res_id: str) -> str:
    return (f"{PAGE_URL}?mode=info&srDt={day.isoformat()}&srCategory={category}"
            f"&conspaceCd={conspace_cd}&srResId={res_id}&srShowTime=W")


def fetch(url: str, log=print) -> str:
    return web.fetch_html(url, TOTAL_FETCH_SECONDS, log=log)


def _clean(text: str) -> str:
    return re.sub(r"[ \t ]+", " ", unicodedata.normalize("NFC", text)).strip()


def parse_sections(pre_text: str) -> dict:
    """'[♥천원의아침밥:일반식♥]\\n참치김치찌개\\n...' -> {"일반식": [...], "컵밥": [...]}.  구분 표시가 없으면 {"메뉴": [...]}"""
    sections, current = {}, None
    for raw in pre_text.splitlines():
        line = _clean(raw)
        if not line:
            continue
        m = HEADER_RE.match(line)
        if m:
            name = m.group(1).replace("♥", "").strip()
            current = name.split(":")[-1].strip() or name  # "천원의아침밥:일반식" -> "일반식"
            sections.setdefault(current, [])
            continue
        sections.setdefault(current or "메뉴", []).append(line)
    return sections


HANGUL_RE = re.compile(r"[가-힣]")


def main_item(items: list) -> str:
    for it in items:
        if NOT_MAIN.search(it.replace(" ", "")):
            continue
        if not HANGUL_RE.search(it):
            continue  # "Burger Day" 같은 영문 행사 이름은 메뉴가 아님
        return ORIGIN_RE.sub("", it).strip()
    return ORIGIN_RE.sub("", items[0]).strip() if items else ""


def corner_name(cont) -> str:
    h6 = cont.find("h6")
    if not h6:
        return ""
    h6 = BeautifulSoup(str(h6), "html.parser").find("h6")  # 원본은 건드리지 않음
    for span in h6.find_all("span"):
        span.extract()  # "<span>코너</span>" 같은 꾸밈 글자 제거
    name = _clean(h6.get_text(" "))
    return re.sub(r"^\d+F\s*", "", name)  # "1F 피키피커스" -> "피키피커스"


def find_price(text: str) -> str:
    """'6,500원' / '￦6500' -> '6,500원'"""
    m = PRICE_RE.search(text or "")
    if not m:
        return ""
    digits = (m.group(1) or m.group(2)).replace(",", "")
    return f"{int(digits):,}원"


BARE_PRICE_RE = re.compile(r"^\s*(\d{1,3}(?:,\d{3})+|\d{3,6})\s*$")


def bare_price(text: str) -> str:
    """칸 전체가 숫자뿐일 때만 가격으로 본다: '6000' -> '6,000원'"""
    m = BARE_PRICE_RE.match(text or "")
    if not m:
        return ""
    n = int(m.group(1).replace(",", ""))
    return f"{n:,}원" if 500 <= n <= 100000 and n % 100 == 0 else ""  # 가격은 100원 단위


def corner_fields(cont) -> list:
    """메뉴 칸 말고 나머지 정보 칸들: [("가격", "6,000원"), ("", "..."), ...] (가격 찾기 + 로그용)"""
    fields = []
    h6 = cont.find("h6")
    if h6:
        for span in h6.find_all("span"):
            t = _clean(span.get_text(" "))
            if t and t != "코너":
                fields.append(("제목", t))
    for li in cont.select("ul > li"):
        if li.find("pre"):
            continue
        span = li.find("span")
        label = _clean(span.get_text(" ")) if span else ""
        value = _clean(li.get_text(" "))
        if label and value.startswith(label):
            value = value[len(label):].strip()
        if label or value:
            fields.append((label, value))
    for p in cont.find_all("p"):
        cls = " ".join(p.get("class") or [])
        if "mealImg" in cls or "btnList" in cls:
            continue
        t = _clean(p.get_text(" "))
        if t:
            fields.append((cls or "p", t))
    return fields


def meal_time(soup, category: str, season: str = "학기") -> str:
    """
    식당 안내 글에서 끼니 운영시간 찾기.
    '○학기 중: 조식-08:00~09:00,중식-11:00~13:30 ... ○방학 중: 조식-...,중식-11:30~13:30' 처럼
    학기/방학이 나뉘어 있으면 season 쪽을 고른다.
    """
    info = soup.select_one(".cafeteria_info")
    text = info.get_text(" ") if info else ""
    m = re.search(rf"{season}\s*중", text)
    if m:
        part = text[m.end():]
        other = "방학" if season == "학기" else "학기"
        end = re.search(rf"{other}\s*중", part)
        text = (part[:end.start()] if end else part) + " " + text  # 해당 시기 먼저, 못 찾으면 전체에서
    m = re.search(rf"(?:{TIME_WORDS.get(category, category)})\s*[-:]?\s*(\d{{1,2}}:\d{{2}}\s*~\s*\d{{1,2}}:\d{{2}})", text)
    return re.sub(r"\s+", "", m.group(1)) if m else ""


CLOSED_RE = re.compile(r"미운영|휴무|운영\s*(하지|안\s*함|중단)|휴업|휴점")


def parse(html: str, day: date, category: str, season: str = "학기") -> dict:
    """
    반환: {"time": "11:00~13:30" | "",
           "corners": [{"corner": "한식", "sections": {"메뉴": [...]}}, ...]}  (그날 메뉴가 없으면 corners=[])
    """
    soup = BeautifulSoup(html, "html.parser")
    if soup.select_one(".cafeteria_info") is None and soup.select_one(".weekly_list") is None:
        raise MenuPageError("식당 정보(.cafeteria_info)를 찾지 못함")

    result = {"time": meal_time(soup, category, season), "corners": []}
    for wrap in soup.select(".weeListWrap"):
        tit = wrap.select_one(".weeListTit")
        dm = DAY_RE.search(tit.get_text(" ") if tit else "")
        if not dm or (int(dm.group(1)), int(dm.group(2))) != (day.month, day.day):
            continue
        for cont in wrap.select(".weeListCont"):
            sections = {}
            for pre in cont.select("pre"):
                for k, v in parse_sections(pre.get_text("\n")).items():
                    sections.setdefault(k, []).extend(v)
            lines = [it for v in sections.values() for it in v]
            if lines and len(lines) <= 2 and any(CLOSED_RE.search(it) for it in lines):
                continue  # "나폴리폴리 미운영", "크리스마스 휴무" 같은 코너는 메뉴 없음
            if any(sections.values()):
                fields = corner_fields(cont)
                price = ""
                for label, value in fields:
                    if "가격" in label or "금액" in label:
                        price = find_price(value) or bare_price(value) or price
                if not price:
                    price = next((find_price(v) for _, v in fields if find_price(v)), "")
                if not price:  # 공대·행단골은 가격 칸에 "6000"처럼 숫자만 적혀 있다
                    price = next((bare_price(v) for _, v in fields if bare_price(v)), "")
                result["corners"].append({"corner": corner_name(cont), "sections": sections,
                                          "price": price, "fields": fields})
        break
    return result


# ---------------------------------------------------------
# 식당별로 보낼 메뉴 고르기
# ---------------------------------------------------------
def _item_price(item: str, fallback: str) -> tuple:
    """메뉴 글자 안에 가격이 같이 적혀 있으면 떼어낸다: '까르보나라 6,500원' -> ('까르보나라', '6,500원')"""
    price = find_price(item)
    if price:
        item = _clean(PRICE_RE.sub("", item)).strip(" -·/")
    return item, price or fallback


def pick_breakfast(parsed: dict, default_price: str = "") -> list:
    """천원의 아침밥: 일반식 메인 1개 + 컵밥 1개 -> [(메뉴, 가격), ...]  (페이지에 가격이 없으면 default_price)"""
    sections, price = {}, ""
    for c in parsed["corners"]:
        price = price or c.get("price", "")
        for k, v in c["sections"].items():
            sections.setdefault(k, []).extend(v)
    price = price or default_price
    picked = []
    normal = next((v for k, v in sections.items() if "일반" in k), None)
    cup = next((v for k, v in sections.items() if "컵밥" in k), None)
    if normal:
        picked.append(main_item(normal))
    if cup:
        picked.append(main_item(cup))
    if not picked:  # 구분 표시가 없을 때: 첫 메뉴 하나
        first = next((v for v in sections.values() if v), [])
        if first:
            picked.append(main_item(first))
    return [_item_price(it, price) for it in picked if it]


def _menu_items(items: list) -> list:
    """밥·김치·영문 행사 이름·휴무 안내 등을 뺀 메뉴들"""
    return [ORIGIN_RE.sub("", it).strip() for it in items
            if not NOT_MAIN.search(it.replace(" ", "")) and HANGUL_RE.search(it) and not CLOSED_RE.search(it)]


def pick_corner_menus(parsed: dict, only_corners: list = None, show_all: bool = False) -> list:
    """
    코너별 메뉴 -> [(코너, 메뉴, 가격), ...]
      show_all=False: 코너마다 메인 1개,  True: 코너의 메뉴 전부
      only_corners: 이 이름(일부만 같아도 됨)이 들어간 코너만
    """
    out = []
    for c in parsed["corners"]:
        if only_corners and not any(w in c["corner"] for w in only_corners):
            continue
        items = [it for v in c["sections"].values() for it in v]
        chosen = _menu_items(items) if show_all else [main_item(items)]
        for it in chosen:
            if it:
                name, price = _item_price(it, c.get("price", ""))
                out.append((c["corner"], name, price))
    # 코너 이름이 전부 같으면(예: 공대식당은 모두 "한식"으로 나옴) 이름은 빼고 메뉴만
    if len({corner for corner, _, _ in out}) <= 1:
        out = [("", name, price) for _, name, price in out]
    return out


WEEKDAY_LINE_RE = re.compile(r"^\[\s*([월화수목금토일])\s*\]\s*(.+)$")
PAREN_PRICE_RE = re.compile(r"\(\s*(\d{1,2}(?:\.\d{1,2})?)\s*\)\s*$")  # "(6.5)" = 6,500원


def pick_weekday_specials(parsed: dict, day: date, corners: list) -> list:
    """
    가츠엔처럼 한 주 메뉴를 요일별로 적어둔 코너에서 그날 요일 메뉴만:
      "[화] 치즈돈가스(6.5)" -> [("", "치즈돈가스", "6,500원")]   ("[금] 크리스마스 휴무" 같은 휴무는 제외)
    """
    wd = "월화수목금토일"[day.weekday()]
    out = []
    for c in parsed["corners"]:
        if not any(w in c["corner"] for w in corners):
            continue
        for line in (it for v in c["sections"].values() for it in v):
            m = WEEKDAY_LINE_RE.match(line)
            if not m or m.group(1) != wd:
                continue
            text = m.group(2).strip()
            if CLOSED_RE.search(text):
                continue
            price = ""
            pm = PAREN_PRICE_RE.search(text)
            if pm:
                price = f"{round(float(pm.group(1)) * 1000):,}원"
                text = text[:pm.start()].strip()
            else:
                text, price = _item_price(text, "")
            if text:
                out.append(("", text, price))
    return out
