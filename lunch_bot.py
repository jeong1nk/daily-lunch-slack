import os
import re
from datetime import datetime, date, timezone, timedelta
import requests
from bs4 import BeautifulSoup

BLOG_ID = "daesung1081"
SLACK_WEBHOOK_URL = os.environ.get("SLACK_WEBHOOK_URL")

# URL 자동 치환 방지를 위해 도메인 문자열 조합
MOBILE_BASE = "https://" + "https://naver.com"
WEB_BASE = "https://" + "blog.naver.com"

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
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
    "Referer": f"{MOBILE_BASE}/{BLOG_ID}"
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
    # 모바일 블로그 전체글 목록 페이지 직접 조회
    list_url = f"{MOBILE_BASE}/PostList.naver?blogId={BLOG_ID}&categoryNo=0&listStyle=post"
    res = requests.get(list_url, headers=HEADERS, timeout=10)
    res.raise_for_status()

    soup = BeautifulSoup(res.text, "html.parser")
    today_date_compact = f"{TODAY.month}월{TODAY.day}일"

    found_titles = []
    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"]
        text = re.sub(r"\s+", " ", a_tag.get_text(" ", strip=True)).strip()
        if not text:
            continue

        # 게시글 번호(logNo 또는 /daesung1081/숫자) 추출
        log_match = re.search(r"logNo=(\d+)", href) or re.search(rf"/{BLOG_ID}/(\d+)", href)
        if log_match:
            found_titles.append(text)
            compact_title = text.replace(" ", "")
            if "중식메뉴" in compact_title and today_date_compact in compact_title:
                log_no = log_match.group(1)
                mobile_post_url = f"{MOBILE_BASE}/{BLOG_ID}/{log_no}"
                web_post_url = f"{WEB_BASE}/{BLOG_ID}/{log_no}"
                return text, mobile_post_url, web_post_url

    print("조회된 최신 글 목록 일부:", found_titles[:5])
    return None, None, None

def extract_menu_text(mobile_post_url):
    res = requests.get(mobile_post_url, headers=HEADERS, timeout=10)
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

def send_to_slack(title, web_url, menu_text):
    payload = {
        "text": f"🍱 *{title}*\n\n{menu_text}\n\n<{web_url}|블로그 원문 보기>"
    }
    res = requests.post(SLACK_WEBHOOK_URL, json=payload, timeout=10)
    res.raise_for_status()

if __name__ == "__main__":
    if not is_class_day(TODAY):
        print(f"[{TODAY_STR}] 수업일이 아니므로 알림을 전송하지 않습니다.")
        exit(0)

    if not SLACK_WEBHOOK_URL:
        raise ValueError("SLACK_WEBHOOK_URL 환경변수가 설정되지 않았습니다.")

    title, mobile_link, web_link = find_today_lunch_post()
    if not mobile_link:
        print(f"[{TODAY_STR}] 오늘 올라온 중식메뉴 글이 없습니다.")
    else:
        menu = extract_menu_text(mobile_link)
        send_to_slack(title, web_link, menu)
        print(f"전송 완료: {title}")
