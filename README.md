# 🍱 Daily Lunch Menu Slack Bot

교육 기간 동안 큰집한식뷔페(창동점) 네이버 블로그에 매일 올라오는 **오늘의 중식 메뉴**를 자동으로 크롤링하여 **Slack**으로 전송하는 자동화 봇입니다.

---

## ✨ 주요 기능

* **실시간 게시글 탐색:** 네이버 모바일 블로그 API를 통해 오늘 날짜와 `중식메뉴` 키워드가 포함된 게시글을 정확히 찾아냅니다.
* **맞춤형 본문 정제:** 영업시간 및 안내 문구(`조식`, `중식`, `석식`, `배식마감` 등)와 `무료셀프바` 이후의 고정 안내 영역을 자동으로 제외하고 핵심 메뉴만 깔끔하게 추출합니다.
* **수업 일정 기반 자동 실행:** 교육 기간(**2026.12.21 ~ 2027.05.24**) 내 평일(월~금)에만 동작하며, 주말과 공휴일·휴강일은 자동으로 건너뜁니다.
* **완전 자동화 (Serverless):** 별도 서버 없이 **GitHub Actions** 스케줄러를 통해 매일 오전 10시 50분경 자동 발송됩니다.

---

## ⚙️ 동작 구조

```text
[GitHub Actions (평일 오전 10:55 KST)]
        │
        ▼
[Python 크롤러 (lunch_bot.py)] ──▶ 수업일 및 휴강일 체크
        │
        ▼
[네이버 모바일 블로그 API] ──────▶ 오늘 날짜 '중식메뉴' 게시글 탐색 및 본문 정제
        │
        ▼
[Slack Incoming Webhook] ────────▶ 지정된 Slack 채널/DM으로 메뉴 알림 발송
```

---

## 📂 파일 구성

| 파일명 | 설명 |
| :--- | :--- |
| `lunch_bot.py` | 수업일 판별, 블로그 메뉴 크롤링·정제 및 Slack 전송 메인 스크립트 |
| `requirements.txt` | 실행에 필요한 Python 패키지 목록 (`requests`, `beautifulsoup4`) |
| `.github/workflows/daily_lunch.yml` | 평일 오전 자동 실행 및 수동 테스트를 위한 GitHub Actions 워크플로 |

---

## 🛠️ 설정 방법

1. **Slack Webhook 발급:** [Slack API](https://slack.com)에서 앱 생성 후 `Incoming Webhooks`를 활성화하여 Webhook URL을 발급받습니다.
2. **GitHub Secret 등록:** 리포지토리의 `Settings` → `Secrets and variables` → `Actions`에 `SLACK_WEBHOOK_URL` 이름으로 Webhook URL을 등록합니다.
3. **수동 테스트:** `Actions` 탭 → `Daily Lunch Menu to Slack` → `Run workflow`를 눌러 즉시 동작을 확인할 수 있습니다.
