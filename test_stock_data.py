
import pandas as pd

from utils.kiwoom_api import KiwoomAPI


def to_number(value):
    """키움 응답의 부호 포함 숫자를 숫자형으로 변환"""
    if value is None:
        return None

    return pd.to_numeric(
        str(value).replace(",", "").replace("+", "").strip(),
        errors="coerce"
    )


try:
    api = KiwoomAPI()

    # 1. API 인증
    auth_result = api.get_access_token()

    print("키움 API 인증 성공")

    # 2. 삼성전자 일봉 조회
    chart = api.get_daily_chart("005930")

    if not chart:
        print("조회된 데이터가 없습니다.")

    else:
        # 3. DataFrame 변환
        df = pd.DataFrame(chart)

        df = df.rename(columns={
            "dt": "date",
            "cur_prc": "close",
            "open_pric": "open",
            "high_pric": "high",
            "low_pric": "low",
            "trde_qty": "volume"
        })

        df["date"] = pd.to_datetime(
            df["date"],
            format="%Y%m%d",
            errors="coerce"
        )

        for col in ["close", "open", "high", "low", "volume"]:
            if col in df.columns:
                df[col] = df[col].map(to_number).abs()

        df = (
            df.dropna(subset=["date", "close"])
            .sort_values("date")
            .reset_index(drop=True)
        )

        # 4. 최근 데이터 확인
        print("\n삼성전자 주가 데이터")
        print(df[["date", "close"]].tail(10))

        print("\n총 데이터 개수:", len(df))

        # 5. CSV 저장
        df.to_csv(
            "samsung_daily.csv",
            index=False,
            encoding="utf-8-sig"
        )

        print("\nCSV 파일 저장 완료")

except Exception as e:
    print("오류 발생:", str(e))
