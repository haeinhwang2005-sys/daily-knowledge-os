import json
import os
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from google import genai
from google.genai import types

import urllib.parse
import urllib.request

RSS_URL = "https://news.google.com/rss/search?q=site:joongang.co.kr+%EA%B2%BD%EC%A0%9C+OR+%EC%A0%95%EC%B1%85+OR+%EA%B8%88%EB%A6%AC+OR+%EB%B6%80%EB%8F%99%EC%82%B0+when:1d&hl=ko&gl=KR&ceid=KR:ko"

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}
req = urllib.request.Request(RSS_URL, headers=headers)
with urllib.request.urlopen(req, timeout=15) as res:
    xml_data = res.read()

root = ET.fromstring(xml_data)
first_item = root.find("./channel/item")

if first_item is None:
    raise RuntimeError("중앙일보 기사를 찾지 못했습니다.")

title = first_item.findtext("title", default="제목 없음")
link = first_item.findtext("link", default="https://www.joongang.co.kr")
pub_date = first_item.findtext("pubDate", default="")

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

prompt = f"""
다음 중앙일보 기사를 읽고, 홈 화면 위젯에 들어갈 4구역(4마디) 브리핑을 JSON 형식으로만 작성해 주세요.

기사 제목: {title}
기사 날짜: {pub_date}

반드시 아래 JSON 키만 사용하고, 각 항목은 위젯에서 한눈에 보이도록 공백 포함 28자 이내의 간결한 한 문장으로 작성하세요.
{{
  "issue": "오늘의 핵심 이슈 1줄 요약",
  "reason": "이 일이 왜 일어났는지 원인·배경 1줄",
  "wallet": "내 지갑(물가·금리·자산)에 미치는 직간접 영향 1줄",
  "life": "내 일상·환경·앞으로의 행동 포인트 1줄"
}}
"""

response = None
for attempt in range(3):
    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.3,
            ),
        )
        break
    except Exception as e:
        print(f"API 호출 재시도 ({attempt + 1}/3): {e}")
        if attempt == 2:
            raise
        time.sleep(3)

summary = json.loads(response.text)

os.makedirs("docs", exist_ok=True)
    kst_now = datetime.now(timezone.utc) + timedelta(hours=9)
output = {
    "date": kst_now.strftime("%Y-%m-%d"),
    "title": title,
    "url": link,
    "zones": [
        {"label": "1. 핵심 이슈", "text": summary.get("issue", "")},
        {"label": "2. 발생 배경", "text": summary.get("reason", "")},
        {"label": "3. 내 지갑 영향", "text": summary.get("wallet", "")},
        {"label": "4. 일상·행동", "text": summary.get("life", "")},
    ],
}
with open("docs/today.json", "w", encoding="utf-8") as f:
    json.dump(output, f, ensure_ascii=False, indent=2)

print("저장 완료:", output["title"])
