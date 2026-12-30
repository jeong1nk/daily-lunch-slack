import os
import re
from datetime import datetime, date, timezone, timedelta
import requests
from bs4 import BeautifulSoup

BLOG_ID = "daesung1081"
SLACK_WEBHOOK_URL = os.environ.get("SLACK_WEBHOOK_URL")

MOBILE_DOMAIN = "m.blog." + "naver.com"
WEB_DOMAIN = "blog." + "naver.com"

KST = timezone(timedelta(hours=9))
NOW_KST = datetime.now(KST)
TODAY = NOW_KST.date()
TODAY_STR = TODAY.strftime("%Y-%m-%d")

# 커리큘럼 수업 기간 (시작일 ~ 종료일)
COURSE_START = date(2026, 12, 21)
COURSE_END = date(2027, 5, 24)

# 수업이 없는 평일 (공휴일 및 휴강일)
NO_CLASS_DATES = {
    # 12/31~1/1 신정, 휴강
    date(2026, 12, 31),
    date(2027, 1, 1),
    # 1/25~26 휴강(RHCSA 관련)
    date(2027, 1, 25),
    date(2027, 1, 26),
    # 2/8~12 설 연휴
    date(2027, 2, 8),
    date(2027, 2, 9),
    date(2027, 2, 10),
    date(2027, 2, 11),
    date(2027, 2, 12),
    # 3/1~2 삼일절, 휴강
    date(2027, 3, 1),
    date(2027, 3, 2),
    # 3/17~19 휴강
    date(2027, 3, 17),
    date(2027, 3, 18),
    date(2027, 3, 19),
    # 5/3~7 근로자의날, 어린이날, 휴강
    date(2027, 5, 3),
    date(2027, 5, 4),
    date(2027, 5, 5),
    date(2027, 5, 6),
    date(2027, 5, 7),
    # 5/13 부처님오신날
    date(2027, 5, 13),
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
    "Referer": f"https://{MOBILE_DOMAIN}/{BLOG_ID}"
}

def is_class_day(target_date: date) -> bool:
    # 1. 교육 기간 범위 체크 (2026-12-21 ~ 2027-05-24)
    if not (COURSE_START <= target_date <= COURSE_END):
        return False
    # 2. 주말 제외 (월=0 ~ 금=4, 토=5, 일=6)
    if target_date.weekday() >= 5:
        return False
    # 3. 공휴일 및 휴강일 제외
    if target_date in NO_CLASS_DATES:
        return False
    return True

def find_today_lunch_post():
    today_date_compact = f"{TODAY.month}월{TODAY.day}일"

    api_url = f"https://{MOBILE_DOMAIN}/api/blogs/{BLOG_ID}/post-list?categoryNo=0&itemCount=10&page=1"
    res = requests.get(api_url, headers=HEADERS, timeout=10)
    print("API 응답 코드:", res.status_code)

    if res.status_code == 200:
        data = res.json()
        items = data.get("result", {}).get("items", [])

        for item in items:
            title = item.get("titleWithInspectMessage", "") or item.get("title", "")
            compact_title = title.replace(" ", "")
            if "중식메뉴" in compact_title and today_date_compact in compact_title:
                log_no = item.get("logNo")
                mobile_url = f"https://{MOBILE_DOMAIN}/{BLOG_ID}/{log_no}"
                web_url = f"https://{WEB_DOMAIN}/{BLOG_ID}/{log_no}"
                return title, mobile_url, web_url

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

    # 제외할 상단 고정 안내 문구 키워드
    skip_keywords = (
        "조식", "중식", "석식",
        "배식마감", "재료 소진", "양해 부탁"
    )

    cleaned_lines = []
    for line in raw_lines:
        line = re.sub(r"[\u200b\xa0]+", " ", line).strip()
        if not line:
            continue

        # '무료셀프바' 등장 시 종료
        if "무료셀프바" in line.replace(" ", ""):
            break

        # 상단 영업시간 및 안내 문구 건너뛰기
        if any(line.startswith(kw) for kw in skip_keywords):
            continue

        # 가독성 포맷팅 ('오늘의 국' 강조 + 나머지 메뉴 불릿 처리)
        if line.startswith("오늘의 국"):
            cleaned_lines.append(f"🍲 *{line}*\n")
        else:
            cleaned_lines.append(f"• {line}")

    return "\n".join(cleaned_lines)

def send_to_slack(title, web_url, menu_text):
    payload = {
        "text": f"🍱 *{title}*\n\n{menu_text}\n\n🔗 <{web_url}|블로그 원문 보기>"
    }
    res = requests.post(SLACK_WEBHOOK_URL, json=payload, timeout=10)
    res.raise_for_status()

if __name__ == "__main__":
    print("=== 봇 실행 시작 ===")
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
