"""
공개 웹사이트(site/)용 데이터 생성 스크립트.

FRED에서 공공 데이터(미국 국채금리, 기준금리, 원/달러 환율)를 받아
site/data/macro.json 으로 저장하고 sitemap.xml 의 lastmod 를 갱신한다.

- API 키는 서버(빌드 단계)에서만 사용하고, 결과 JSON 에는 포함하지 않는다.
- 하루 1회 GitHub Actions 등에서 실행하는 것을 전제로 한다.

실행:  python build_site.py
"""

import json
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # CI 환경에서는 환경변수만 사용
    pass

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"
OUT = SITE / "data" / "macro.json"

FRED_URL = "https://api.stlouisfed.org/fred/series/observations"

# 미국 연방준비제도 이사회(H.15, H.10) 발표 시리즈 - 공공 데이터
SERIES = {
    "us2y": {"id": "DGS2", "name": "미국 2년물 국채금리", "unit": "%"},
    "us10y": {"id": "DGS10", "name": "미국 10년물 국채금리", "unit": "%"},
    "us30y": {"id": "DGS30", "name": "미국 30년물 국채금리", "unit": "%"},
    "fedfunds": {"id": "DFF", "name": "미국 실효 연방기금금리", "unit": "%"},
}

# 유럽중앙은행(ECB) 기준환율 - Frankfurter 무료 API (키 불필요)
FX_URL = "https://api.frankfurter.dev/v1/{start}.."
FX = {
    # key: (통화, 표시 단위 배수, 이름)
    "usdkrw": ("USD", 1, "원/달러"),
    "jpykrw": ("JPY", 100, "원/100엔"),
    "eurkrw": ("EUR", 1, "원/유로"),
    "cnykrw": ("CNY", 1, "원/위안"),
}


# 국내 지수: 공공데이터포털 '금융위원회_지수시세정보' (무료, 활용신청 후 인증키 발급)
# https://www.data.go.kr/data/15094807/openapi.do  - 키가 없으면 건너뛴다.
KRX_URL = "https://apis.data.go.kr/1160100/service/GetMarketIndexInfoService/getStockMarketIndex"
KRX_INDEXES = {"kospi": "코스피", "kosdaq": "코스닥"}


def fetch_krx_index(name: str, service_key: str, years: int) -> list[list]:
    begin = (date.today() - timedelta(days=365 * years)).strftime("%Y%m%d")
    resp = requests.get(
        KRX_URL,
        params={
            "serviceKey": service_key,
            "resultType": "json",
            "idxNm": name,
            "beginBasDt": begin,
            "numOfRows": 5000,
            "pageNo": 1,
        },
        timeout=60,
    )
    if not resp.ok:
        raise RuntimeError(f"{name}: HTTP {resp.status_code}")
    items = resp.json()["response"]["body"]["items"].get("item", [])
    pts = {}
    for it in items:
        if it.get("idxNm") != name:
            continue
        d = it["basDt"]
        pts[f"{d[:4]}-{d[4:6]}-{d[6:]}"] = round(float(it["clpr"]), 2)
    if not pts:
        raise RuntimeError(f"{name}: 데이터 없음")
    return sorted([d, v] for d, v in pts.items())


# ECB 기준환율은 유로 출범일(1999-01-04)부터 제공된다. (위안화는 2000년부터)
FX_START = "1999-01-01"


def fetch_fx(start: str) -> dict:
    resp = requests.get(
        FX_URL.format(start=start),
        params={"base": "USD", "symbols": "KRW,JPY,EUR,CNY"},
        timeout=60,
    )
    resp.raise_for_status()
    rates = sorted(resp.json()["rates"].items())
    out = {}
    for key, (cur, mult, name) in FX.items():
        pts = []
        for d, r in rates:
            if "KRW" not in r or (cur != "USD" and cur not in r):
                continue
            krw_per_unit = r["KRW"] if cur == "USD" else r["KRW"] / r[cur]
            pts.append([d, round(krw_per_unit * mult, 2)])
        out[key] = pts
    return out

HISTORY_YEARS = 10


def fetch_series(series_id: str, api_key: str, start: str) -> list[list]:
    resp = requests.get(
        FRED_URL,
        params={
            "series_id": series_id,
            "api_key": api_key,
            "file_type": "json",
            "observation_start": start,
            "sort_order": "asc",
        },
        timeout=30,
    )
    if not resp.ok:
        # 응답 본문에는 키가 들어 있지 않지만, URL 은 출력하지 않는다.
        raise RuntimeError(f"{series_id}: HTTP {resp.status_code}")

    points = []
    for obs in resp.json().get("observations", []):
        try:
            points.append([obs["date"], round(float(obs["value"]), 4)])
        except ValueError:  # 휴장일은 "." 로 내려온다
            continue
    if not points:
        raise RuntimeError(f"{series_id}: 데이터 없음")
    return points


def summarize(points: list[list]) -> dict:
    latest_date, latest = points[-1]
    prev = points[-2][1] if len(points) > 1 else None

    def value_on_or_before(days: int):
        target = (date.fromisoformat(latest_date) - timedelta(days=days)).isoformat()
        for d, v in reversed(points):
            if d <= target:
                return v
        return None

    def diff(base):
        return None if base is None else round(latest - base, 4)

    return {
        "date": latest_date,
        "value": latest,
        "chg_1d": diff(prev),
        "chg_1m": diff(value_on_or_before(30)),
        "chg_1y": diff(value_on_or_before(365)),
    }


def thin(points: list[list], daily_days: int = 730, weekly_days: int = 3653) -> list[list]:
    """파일 크기를 줄이기 위해 최근 2년은 일별, 2~10년 전은 주별, 그 이전은 월별 마지막 값만 남긴다."""
    end = date.fromisoformat(points[-1][0])
    daily_cut = (end - timedelta(days=daily_days)).isoformat()
    weekly_cut = (end - timedelta(days=weekly_days)).isoformat()
    buckets: dict[tuple, list] = {}
    recent = []
    for d, v in points:
        if d >= daily_cut:
            recent.append([d, v])
        elif d >= weekly_cut:
            buckets[("w",) + tuple(date.fromisoformat(d).isocalendar()[:2])] = [d, v]
        else:
            buckets[("m", d[:7])] = [d, v]
    return sorted(buckets.values()) + recent


def update_sitemap(today: str) -> None:
    path = SITE / "sitemap.xml"
    if path.exists():
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"<lastmod>[^<]*</lastmod>", f"<lastmod>{today}</lastmod>", text)
        path.write_text(text, encoding="utf-8")


def main() -> int:
    api_key = os.getenv("FRED_API_KEY")
    if not api_key:
        print("FRED_API_KEY 환경변수가 없습니다.", file=sys.stderr)
        return 1

    start = (date.today() - timedelta(days=365 * HISTORY_YEARS)).isoformat()
    series_out = {}

    raw = {}
    for key, meta in SERIES.items():
        points = fetch_series(meta["id"], api_key, start)
        raw[key] = points
        series_out[key] = {
            **meta,
            "source": "FRED, Federal Reserve Bank of St. Louis",
            "latest": summarize(points),
            "points": thin(points),
        }
        print(f"{meta['id']:8s} {len(points):5d}건  최신 {points[-1]}")

    # 장단기 금리차(10년-2년)는 같은 날짜만 맞춰 직접 계산
    y2 = dict(raw["us2y"])
    spread = [[d, round(v - y2[d], 4)] for d, v in raw["us10y"] if d in y2]
    series_out["spread_10_2"] = {
        "id": "DGS10-DGS2",
        "name": "미국 장단기 금리차 (10년-2년)",
        "unit": "%p",
        "source": "FRED 데이터로 계산",
        "latest": summarize(spread),
        "points": thin(spread),
    }

    for key, points in fetch_fx(FX_START).items():
        cur, mult, name = FX[key]
        series_out[key] = {
            "id": f"ECB {cur}/KRW",
            "name": f"환율 ({name})",
            "unit": "원",
            "source": "유럽중앙은행(ECB) 기준환율 via Frankfurter",
            "latest": summarize(points),
            "points": thin(points),
        }
        print(f"{key:8s} {len(points):5d}건  최신 {points[-1]}")

    krx_key = os.getenv("DATA_GO_KR_KEY")
    if krx_key:
        for key, name in KRX_INDEXES.items():
            try:
                points = fetch_krx_index(name, krx_key, HISTORY_YEARS)
            except Exception as e:  # 국내 지수 실패가 전체 빌드를 막지 않도록
                print(f"경고: {e}", file=sys.stderr)
                continue
            series_out[key] = {
                "id": f"KRX {name}",
                "name": name,
                "unit": "pt",
                "source": "금융위원회 지수시세정보 (공공데이터포털)",
                "latest": summarize(points),
                "points": thin(points),
            }
            print(f"{key:8s} {len(points):5d}건  최신 {points[-1]}")
    else:
        print("DATA_GO_KR_KEY 없음: 코스피·코스닥은 건너뜀")

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "series": series_out,
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    update_sitemap(date.today().isoformat())
    print(f"저장: {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
