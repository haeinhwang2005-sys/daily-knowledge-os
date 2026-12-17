import os
import json
import datetime
import feedparser
from google import genai

RSS_SOURCES = [
    # KBS 뉴스
    "https://www.youtube.com/feeds/videos.xml?channel_id=UCcQTRi69dsVYHN3exePtZ1A",
    # SBS 뉴스
    "https://www.youtube.com/feeds/videos.xml?channel_id=UCkinYTS9IHqOEwR1Sze2JTw",
    # MBC 뉴스
    "https://www.youtube.com/feeds/videos.xml?channel_id=UCF4Wxdo3inmxP-Y59wXDsFw",
    # 연합뉴스TV
    "https://www.youtube.com/feeds/videos.xml?channel_id=UCTHCOPwqNfZ0uiKOvFyhGwg",
    # 한국경제TV
    "https://www.youtube.com/feeds/videos.xml?channel_id=UCF8AeLlUbEpKju6v1H6p8Eg",
]

def fetch_recent_items(limit_per_feed=5):
    collected = []
    for url in RSS_SOURCES:
        feed = feedparser.parse(url)
        source_title = feed.feed.get("title", url)
        for entry in feed.entries[:limit_per_feed]:
            collected.append({
                "source": source_title,
                "title": entry.get("title", ""),
                "summary": entry.get("summary", "")[:300]
            })
    return collected

def generate_widget_json(items):
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    today_str = datetime.datetime.now(
        datetime.timezone(datetime.timedelta(hours=9))
    ).strftime("%Y-%m-%d")

    prompt = f"""
다음은 오늘 수집된 유튜브 뉴스 및 경제 기사 목록입니다:
{json.dumps(items, ensure_ascii=False)}

위 뉴스 중 가장 중요한 거시·금융·실물·가계 경제 이슈 1~2개를 종합해 아래 JSON 형식으로만 정확히 출력하세요.
반드시 '제1구역(거시·정책)', '제2구역(금융·자본)', '제3구역(실물·부동산·외환)', '제4구역(미시·내 지갑)' 중 해당하는 구역과 '전·중·후' 인과 단계로 매핑해야 합니다.

{{
  "date": "{today_str}",
  "zoneTag": "예: 제1구역(거시·정책) → 제2구역(금융·자본)",
  "headline": "핵심 이슈 한 줄 요약 (35자 이내)",
  "flow": {{
    "before": "전 · (몇 구역 몇 단계): 발생 배경 및 진단 (45자 이내)",
    "during": "중 · (몇 구역 몇 단계): 정책·시장 작동 과정 (45자 이내)",
    "after": "후 · (몇 구역 몇 단계): 자산·물가·내 지갑에 미치는 결과 (45자 이내)"
  }},
  "terms": [
    {{ "word": "핵심용어1", "desc": "초보자용 한 줄 뜻 (25자 이내)" }},
    {{ "word": "핵심용어2", "desc": "초보자용 한 줄 뜻 (25자 이내)" }}
  ]
}}
"""
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config={"response_mime_type": "application/json"}
    )
    return json.loads(response.text)

if __name__ == "__main__":
    news_items = fetch_recent_items()
    result = generate_widget_json(news_items)
    os.makedirs("docs", exist_ok=True)
    with open("docs/today.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print("Updated docs/today.json successfully.")
