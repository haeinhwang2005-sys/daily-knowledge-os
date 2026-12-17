import os
import json
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from google import genai
from google.genai import types

# 한국 시간(KST) 기준 오늘 날짜
KST = timezone(timedelta(hours=9))
today_str = datetime.now(KST).strftime("%Y-%m-%d")

# 중앙일보 최신 주요 기사 수집 (Google News RSS 기반 중앙일보 전용 피드)
QUERIES = [
    "site:joongang.co.kr 경제 금리 환율 물가",
    "site:joongang.co.kr 국제 외교 정상회담 통상",
    "site:joongang.co.kr AI 반도체 빅테크 기술"
]

articles = []
for q in QUERIES:
    encoded_q = urllib.parse.quote(q)
    rss_url = f"https://news.google.com/rss/search?q={encoded_q}+when:1d&hl=ko&gl=KR&ceid=KR:ko"
    try:
        req = urllib.request.Request(rss_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            xml_data = resp.read()
        root = ET.fromstring(xml_data)
        for item in root.findall("./channel/item")[:5]:
            title = item.findtext("title", "").replace(" - 중앙일보", "").strip()
            pub_date = item.findtext("pubDate", "")
            if title and title not in [a["title"] for a in articles]:
                articles.append({"title": title, "pubDate": pub_date})
    except Exception as e:
        print(f"RSS 수집 경고 ({q}): {e}")

# 수집된 기사가 부족할 경우 대비 전체 중앙일보 최신 피드 보충
if len(articles) < 3:
    fallback_url = "https://news.google.com/rss/search?q=site:joongang.co.kr+when:2d&hl=ko&gl=KR&ceid=KR:ko"
    req = urllib.request.Request(fallback_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        root = ET.fromstring(resp.read())
    for item in root.findall("./channel/item")[:10]:
        title = item.findtext("title", "").replace(" - 중앙일보", "").strip()
        if title:
            articles.append({"title": title})

news_list_text = "\n".join([f"- {a['title']}" for a in articles[:15]])

prompt = f"""
당신은 한국인의 실생활 경제와 정책 흐름을 꿰뚫어 보는 수석 애널리스트입니다.
아래는 오늘({today_str}) 수집된 [중앙일보] 최신 주요 기사 헤드라인 목록입니다.

[기사 목록]
{news_list_text}

[임무]
1. 위 기사들 중 한국인의 경제, 자산, 의식주 실생활에 **가장 파급력이 큰 핵심 이슈 단 1개**만 선정하세요. (외교·국가 교류, 거시경제·금리 발표, 빅테크·AI 기술 발표 중 가장 영향력이 큰 것 1개)
2. 선정한 이슈를 아래 **4구역(4과정 4마디)** 구조로 아주 직관적이고 짧은 한마디씩 요약하세요.
   - category: "외교·국제" / "거시·경제" / "AI·빅테크" 중 하나
   - headline: 핵심 이슈 제목 (공백 포함 24자 이내)
   - zone1: [1구역·발생] 무슨 일이 일어났는가? (한 줄 요약, 32자 이내)
   - zone2: [2구역·금융·정책] 정부 정책·은행 금리·주가에 어떤 파장을 주는가? (한 줄 요약, 32자 이내)
   - zone3: [3구역·실물·산업] 환율·기업·물가·시장에는 어떤 변화가 생기는가? (한 줄 요약, 32자 이내)
   - zone4_pos: [긍정] 내 지갑·의식주·생활에 유리한 점 한마디 (28자 이내)
   - zone4_neg: [부정] 내 지갑·의식주·생활에 불리하거나 조심할 점 한마디 (28자 이내)

반드시 아래 JSON 형식으로만 출력하세요. 마크다운 백틱(```) 없이 순수 JSON만 반환하세요.
{{
  "date": "{today_str}",
  "source": "중앙일보",
  "category": "...",
  "headline": "...",
  "zone1": "...",
  "zone2": "...",
  "zone3": "...",
  "zone4_pos": "...",
  "zone4_neg": "..."
}}
"""

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
response = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents=prompt,
    config=types.GenerateContentConfig(
        response_mime_type="application/json",
        temperature=0.3
    )
)

result = json.loads(response.text)
result["date"] = today_str
result["source"] = "중앙일보"

os.makedirs("docs", exist_ok=True)
with open("docs/today.json", "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

print("생성 완료:", json.dumps(result, ensure_ascii=False))
