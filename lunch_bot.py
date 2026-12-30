import os
import re
import json
from datetime import datetime, date, timezone, timedelta
import requests
from bs4 import BeautifulSoup

BLOG_ID = "daesung1081"
SLACK_WEBHOOK_URL = os.environ.get("SLACK_WEBHOOK_URL")

KST = timezone(timedelta(hours=9))
NOW_KST = datetime.now(KST)
TODAY = NOW_KST.date()
TODAY_STR = TODAY.strftime("%Y-%m-%d")

# 커리큘럼 수업 기간 (시작일 ~ 종료일)
COURSE_START = date(2026, 12, 21)
COURSE_END = date(2027, 5, 24)

# 커리큘럼 일정상 수업이 없는 평일 (방학 및 공휴일)
NO_CLASS_DATES = {
    date(2026, 12, 25), # 성탄절
    date(2026, 12, 31), # 연말 휴강
    date(2027, 1, 1),   # 신정
    date(2027, 1, 25), date(2027, 1, 26),
    date(2027, 2, 8), date(2027, 2, 9), date(2027, 2, 10),
    date(2027, 2, 11), date(2027, 2, 12),
    date(2027, 3, 1), date(2027, 3, 2),
    date(2027, 3, 17), date(2027, 3, 18), date(2027, 3, 19),
    date(2027, 5, 5),   # 어린이날
    date(2027, 5, 13),  # 부처님오신날
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Referer": f"https://naver.com{BLOG_ID}"
}

def is_class_day(target_date: date) -> bool:
    if not (COURSE_START <= target_date <= COURSE_END):
        return False
    if target_date.weekday() >= 5:
        return False
    if target_date in NO_CLASS_DATES:
        return False
    return True

def find_today_lunch_post():
    # 네이버 블로그 최신 글 목록 API 직접 조회 (RSS 지연/미갱신 우회)
    list_url = f"https://naver.com{BLOG_ID}&viewdate=&currentPage=1&categoryNo=0&parentCategoryNo=0&countPerPage=10"
    res = requests.get(list_url, headers=HEADERS, timeout=10)
    res.raise_for_status()

    # 네이버 비표준 JSON 이스케이프 보정 후 파싱
    raw_text = res.text.replace("\\'", "'")
    data = json.loads(raw_text)
    posts = data.get("postList", [])

    # 오늘 날짜 표기 패턴 (예: "12월30일" 또는 "12월 30일")
    today_date_compact = f"{TODAY.month}월{TODAY.day}일"

    for post in posts:
        # URL 인코딩된 제목 디코딩
        title = requests.utils.unquote(post.get("title", "")).replace("+", " ")
        compact_title = title.replace(" ", "")

        if "중식메뉴" in compact_title and today_date_compact in compact_title:
            log_no = post.get("logNo")
            post_url = f"https://blog.naver.com/{BLOG_ID}/{log_no}"
            return title, post_url

    return None, None

def extract_menu_text(post_url):
    mobile_url = post_url.replace("://blog.naver.com", "://https://naver.com")
    res = requests.get(mobile_url, headers=HEADERS, timeout=10)
    res.raise_for_status()

    soup = BeautifulSoup(res.text, "html.parser")
    container = soup.select_one(".se-main-container") or soup.select_one("#postViewArea")
    if not container:
        return "본문 영역을 찾을 수 없습니다."

    paragraphs = container.find_all(["p", "div"], class_=re.compile(r"se-text-paragraph"))
    if paragraphs:
        raw_lines = [p.get_text(" ", strip=True) for p in paragraphs]
    else:
        raw_lines = container.get_text("\n").splitlines()

    cleaned_lines = []
    for line in raw_lines:
        line = re.sub(r"[\u200b\xa0]+", " ", line).strip()
        if not line:
            continue
        if "무료셀프바" in line.replace(" ", ""):
            break
        cleaned_lines.append(line)

    return "\n".join(cleaned_lines)

def send_to_slack(title, url, menu_text):
    payload = {
        "text": f"🍱 *{title}*\n\n{menu_text}\n\n<{url}|블로그 원문 보기>"
    }
    res = requests.post(SLACK_WEBHOOK_URL, json=payload, timeout=10)
    res.raise_for_status()

if __name__ == "__main__":
    if not is_class_day(TODAY):
        print(f"[{TODAY_STR}] 수업일이 아니므로 알림을 전송하지 않습니다.")
        exit(0)

    if not SLACK_WEBHOOK_URL:
        raise ValueError("SLACK_WEBHOOK_URL 환경변수가 설정되지 않았습니다.")

    title, link = find_today_lunch_post()
    if not link:
        print(f"[{TODAY_STR}] 오늘 올라온 중식메뉴 글이 없습니다.")
    else:
        menu = extract_menu_text(link)
        send_to_slack(title, link, menu)
        print(f"전송 완료: {title}")
