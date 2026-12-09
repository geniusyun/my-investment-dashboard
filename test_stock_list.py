
import pandas as pd

from utils.kiwoom_api import KiwoomAPI


def main():

    api = KiwoomAPI()

    print("키움 API 인증 중...")
    api.get_access_token()

    print("\n코스피 종목 조회 중...")
    kospi = api.get_stock_list("0")

    print("코스닥 종목 조회 중...")
    kosdaq = api.get_stock_list("10")

    # 데이터 통합
    kospi_df = pd.DataFrame(kospi)
    kosdaq_df = pd.DataFrame(kosdaq)

    if not kospi_df.empty:
        kospi_df["시장"] = "코스피"

    if not kosdaq_df.empty:
        kosdaq_df["시장"] = "코스닥"

    df = pd.concat(
        [kospi_df, kosdaq_df],
        ignore_index=True
    )

    if df.empty:
        print("조회된 종목이 없습니다.")
        return

    # 종목코드 문자열 처리
    df["code"] = (
        df["code"]
        .astype(str)
        .str.zfill(6)
    )

    # 중복 종목 제거
    df = df.drop_duplicates(subset=["code"])

    # 주요 컬럼 확인
    columns = [
        col for col in [
            "code",
            "name",
            "marketName",
            "state",
            "시장"
        ]
        if col in df.columns
    ]

    print("\n========== 종목 목록 조회 결과 ==========")

    print(f"코스피 조회 건수: {len(kospi_df)}")
    print(f"코스닥 조회 건수: {len(kosdaq_df)}")
    print(f"전체 종목 수: {len(df)}")

    print("\n종목 목록 상위 20개")
    print(df[columns].head(20).to_string(index=False))

    if "state" in df.columns:
        print("\n종목 상태별 건수")
        print(df["state"].value_counts(dropna=False))

    # CSV 저장
    df.to_csv(
        "stock_list.csv",
        index=False,
        encoding="utf-8-sig"
    )

    print("\nstock_list.csv 저장 완료")


if __name__ == "__main__":
    main()
