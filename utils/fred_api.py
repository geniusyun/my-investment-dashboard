import os
import requests
import pandas as pd
from dotenv import load_dotenv

# .env 파일에서 API 키 불러오기
load_dotenv()

# FRED API 주소
FRED_API_URL = "https://api.stlouisfed.org/fred/series/observations"

# 수집할 미국 국채금리 시리즈
TREASURY_SERIES = {
    "10년물": "DGS10",
    "20년물": "DGS20",
    "30년물": "DGS30"
}


def fetch_treasury_yields(start_date="2026-10-01"):

    api_key = os.getenv("FRED_API_KEY")

    if not api_key:
        raise ValueError(
            ".env 파일에서 FRED_API_KEY를 찾을 수 없습니다."
        )

    data_frames = []

    for maturity, series_id in TREASURY_SERIES.items():

        params = {
            "series_id": series_id,
            "api_key": api_key,
            "file_type": "json",
            "observation_start": start_date,
            "sort_order": "asc"
        }

        response = requests.get(
            FRED_API_URL,
            params=params,
            timeout=30
        )

        if not response.ok:
            raise RuntimeError(
                f"{series_id} API 오류: {response.text}"
            )

        result = response.json()

        if "error_message" in result:
            raise RuntimeError(result["error_message"])

        observations = result.get("observations", [])

        if not observations:
            raise RuntimeError(
                f"{series_id} 데이터가 없습니다."
            )

        df = pd.DataFrame(observations)

        df = df[["date", "value"]]

        df["date"] = pd.to_datetime(df["date"])

        df[maturity] = pd.to_numeric(
            df["value"],
            errors="coerce"
        )

        df = df[["date", maturity]]

        df = df.dropna(subset=[maturity])

        data_frames.append(df)

    # 세 가지 국채금리 데이터를 날짜 기준으로 병합
    merged_df = data_frames[0]

    for df in data_frames[1:]:
        merged_df = merged_df.merge(
            df,
            on="date",
            how="outer"
        )

    merged_df = merged_df.sort_values("date")

    merged_df = merged_df.reset_index(drop=True)

    return merged_df