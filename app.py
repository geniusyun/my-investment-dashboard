
import streamlit as st
import pandas as pd
from utils.fred_api import fetch_treasury_yields
import plotly.express as px

from utils.rsi_calculator import calculate_rsi
from utils.kiwoom_api import KiwoomAPI


# ==========================================
# 기본 설정
# ==========================================

st.set_page_config(
    page_title="My Investment Dashboard",
    page_icon="📈",
    layout="wide"
)

STOCKS = {
    "005930": "삼성전자",
    "000660": "SK하이닉스"
}


# ==========================================
# 데이터 처리 함수
# ==========================================

@st.cache_data(ttl=3600)
def load_treasury_data():
    return fetch_treasury_yields(
        start_date="1900-01-01"
    )

def to_number(value):
    if value is None:
        return None

    return pd.to_numeric(
        str(value).replace(",", "").replace("+", "").strip(),
        errors="coerce"
    )


def get_stock_dataframe(api, stock_code):

    chart = api.get_daily_chart(stock_code)

    if not chart:
        raise ValueError(f"{stock_code}: 주가 데이터가 없습니다.")

    df = pd.DataFrame(chart)

    df = df.rename(columns={
        "dt": "date",
        "cur_prc": "close",
        "open_pric": "open",
        "high_pric": "high",
        "low_pric": "low",
        "trde_qty": "volume"
    })

    if not {"date", "close"}.issubset(df.columns):
        raise ValueError(
            f"예상하지 못한 API 응답 컬럼입니다: {list(df.columns)}"
        )

    df["date"] = pd.to_datetime(
        df["date"],
        format="%Y%m%d",
        errors="coerce"
    )

    df["close"] = df["close"].map(to_number).abs()

    df = (
        df.dropna(subset=["date", "close"])
        .sort_values("date")
        .drop_duplicates(subset=["date"])
        .set_index("date")
    )

    return df


def calculate_stock_rsi(df):

    daily = df["close"]

    weekly = daily.resample("W-FRI").last().dropna()
    monthly = daily.resample("ME").last().dropna()

    # 진행 중인 주봉과 월봉 제외
    latest_date = daily.index[-1]

    if len(weekly) > 0 and weekly.index[-1] > latest_date:
        weekly = weekly.iloc[:-1]

    if len(monthly) > 0 and monthly.index[-1] > latest_date:
        monthly = monthly.iloc[:-1]

    daily_rsi = calculate_rsi(daily)
    weekly_rsi = calculate_rsi(weekly)
    monthly_rsi = calculate_rsi(monthly)

    return {
        "daily": daily_rsi,
        "weekly": weekly_rsi,
        "monthly": monthly_rsi
    }


# ==========================================
# 페이지 제목
# ==========================================

st.title("📈 My Investment Dashboard")

st.caption("주식시장 및 글로벌 경제지표 통합 모니터링")

st.divider()


# ==========================================
# 사이드바 메뉴
# ==========================================

st.sidebar.title("INVESTMENT MENU")

menu = st.sidebar.radio(
    "페이지 선택",
    [
        "종합 대시보드",
        "RSI 종목 검색",
        "공포·탐욕 지수",
        "미국 국채금리"
    ]
)


# ==========================================
# 1. 종합 대시보드
# ==========================================

if menu == "종합 대시보드":

    st.header("종합 경제지표")

    col1, col2, col3 = st.columns(3)

    col1.metric("미국 10년물 금리", "--")
    col2.metric("미국 20년물 금리", "--")
    col3.metric("미국 30년물 금리", "--")

    st.divider()

    st.subheader("시장 투자심리")

    col1, col2, col3 = st.columns(3)

    col1.metric("NASDAQ 공포·탐욕", "--")
    col2.metric("KOSPI 공포·탐욕", "--")
    col3.metric("KOSDAQ 공포·탐욕", "--")

    st.divider()

    st.info("경제지표 데이터 연동 예정")

    st.divider()
    st.subheader("🇺🇸 미국 국채금리")

    try:
        treasury_df = load_treasury_data()
        treasury_df = treasury_df.sort_values("date")

        # 각 만기별 최신 금리
        latest_10y = treasury_df.dropna(subset=["10년물"]).iloc[-1]
        latest_20y = treasury_df.dropna(subset=["20년물"]).iloc[-1]
        latest_30y = treasury_df.dropna(subset=["30년물"]).iloc[-1]

        # 30년물 - 10년물 금리차 최신값
        spread_df = treasury_df.dropna(
            subset=["10년물", "30년물"]
        ).copy()

        spread_df["금리차"] = (
            spread_df["30년물"] - spread_df["10년물"]
        )

        latest_spread = spread_df.iloc[-1]

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "미국 10년물",
            f"{latest_10y['10년물']:.2f}%"
        )

        col2.metric(
            "미국 20년물",
            f"{latest_20y['20년물']:.2f}%"
        )

        col3.metric(
            "미국 30년물",
            f"{latest_30y['30년물']:.2f}%"
        )

        col4.metric(
            "30년물 - 10년물",
            f"{latest_spread['금리차']:.2f}%p"
        )

        st.caption(
            f"최근 관측일: {latest_10y['date'].strftime('%Y-%m-%d')}"
        )

    except Exception as e:
        st.warning(f"미국 국채금리를 불러오지 못했습니다: {e}")


# ==========================================
# 2. RSI 종목 검색
# ==========================================

elif menu == "RSI 종목 검색":

    st.header("📉 RSI 과매도 종목 검색")

    st.caption("RSI(14) · Wilder 방식")

    st.info(
        "현재 삼성전자와 SK하이닉스 2개 종목을 "
        "키움증권 API로 조회합니다."
    )

    st.subheader("검색 조건")

    col1, col2, col3 = st.columns(3)

    col1.metric("일봉 RSI", "30 이하")
    col2.metric("주봉 RSI", "30 이하")
    col3.metric("월봉 RSI", "40 이하")

    if st.button("🔍 RSI 종목 검색", type="primary"):

        try:
            api = KiwoomAPI()

            with st.spinner("키움증권 API 인증 중..."):
                api.get_access_token()

            results = []
            stock_data = {}

            for stock_code, stock_name in STOCKS.items():

                with st.spinner(f"{stock_name} 데이터 조회 중..."):

                    df = get_stock_dataframe(api, stock_code)
                    rsi_data = calculate_stock_rsi(df)

                    daily_value = rsi_data["daily"].iloc[-1]
                    weekly_value = rsi_data["weekly"].iloc[-1]
                    monthly_value = rsi_data["monthly"].iloc[-1]

                    daily_ok = (
                        pd.notna(daily_value)
                        and daily_value <= 30
                    )

                    weekly_ok = (
                        pd.notna(weekly_value)
                        and weekly_value <= 30
                    )

                    monthly_ok = (
                        pd.notna(monthly_value)
                        and monthly_value <= 40
                    )

                    results.append({
                        "종목코드": stock_code,
                        "종목명": stock_name,
                        "최근 거래일": df.index[-1].strftime("%Y-%m-%d"),
                        "최근 종가": df["close"].iloc[-1],
                        "일봉 RSI": daily_value,
                        "주봉 RSI": weekly_value,
                        "월봉 RSI": monthly_value,
                        "일봉 조건": daily_ok,
                        "주봉 조건": weekly_ok,
                        "월봉 조건": monthly_ok,
                        "3개 조건 동시 충족": (
                            daily_ok and weekly_ok and monthly_ok
                        )
                    })

                    stock_data[stock_name] = {
                        "price": df["close"],
                        "rsi": rsi_data
                    }

            st.session_state["rsi_results"] = pd.DataFrame(results)
            st.session_state["rsi_stock_data"] = stock_data

            st.success("RSI 검색이 완료됐습니다!")

        except Exception as e:
            st.error(f"데이터 조회 중 오류가 발생했습니다: {e}")

    # 검색 결과 표시
    if "rsi_results" in st.session_state:

        result_df = st.session_state["rsi_results"]

        st.divider()

        st.subheader("📊 RSI 검색 결과")

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "검색 종목",
            f"{len(result_df)}개"
        )

        col2.metric(
            "일봉 조건 충족",
            f"{result_df['일봉 조건'].sum()}개"
        )

        col3.metric(
            "주봉 조건 충족",
            f"{result_df['주봉 조건'].sum()}개"
        )

        col4.metric(
            "3개 조건 동시 충족",
            f"{result_df['3개 조건 동시 충족'].sum()}개"
        )

        st.subheader("전체 검색 결과")

        display_df = result_df[
            [
                "종목코드",
                "종목명",
                "최근 거래일",
                "최근 종가",
                "일봉 RSI",
                "주봉 RSI",
                "월봉 RSI",
                "3개 조건 동시 충족"
            ]
        ].copy()

        for col in ["일봉 RSI", "주봉 RSI", "월봉 RSI"]:
            display_df[col] = display_df[col].round(2)

        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True
        )

        st.divider()

        st.subheader("🎯 3개 조건 동시 충족 종목")

        simultaneous = result_df[
            result_df["3개 조건 동시 충족"]
        ]

        if simultaneous.empty:
            st.info("현재 3개 조건을 모두 충족하는 종목이 없습니다.")
        else:
            st.dataframe(
                simultaneous[
                    ["종목코드", "종목명", "일봉 RSI", "주봉 RSI", "월봉 RSI"]
                ].round(2),
                use_container_width=True,
                hide_index=True
            )

        st.divider()

        st.subheader("종목별 RSI 상세 차트")

        selected_stock = st.selectbox(
            "종목 선택",
            list(st.session_state["rsi_stock_data"].keys())
        )

        selected_data = st.session_state["rsi_stock_data"][selected_stock]

        st.write(f"**{selected_stock} 주가 추이**")
        st.line_chart(selected_data["price"])

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "일봉 RSI",
            f"{selected_data['rsi']['daily'].iloc[-1]:.2f}"
        )

        col2.metric(
            "주봉 RSI",
            f"{selected_data['rsi']['weekly'].iloc[-1]:.2f}"
        )

        col3.metric(
            "월봉 RSI",
            f"{selected_data['rsi']['monthly'].iloc[-1]:.2f}"
        )

        st.write("**일봉 RSI 추이**")
        st.line_chart(selected_data["rsi"]["daily"])

        st.write("**주봉 RSI 추이**")
        st.line_chart(selected_data["rsi"]["weekly"])

        st.write("**월봉 RSI 추이**")
        st.line_chart(selected_data["rsi"]["monthly"])

        csv = result_df.to_csv(
            index=False,
            encoding="utf-8-sig"
        )

        st.download_button(
            "📥 RSI 검색 결과 CSV 다운로드",
            data=csv,
            file_name="rsi_results.csv",
            mime="text/csv"
        )

    # 기존 CSV 테스트 기능 유지
    with st.expander("CSV 파일로 RSI 테스트하기"):

        uploaded_file = st.file_uploader(
            "주가 CSV 파일 업로드",
            type=["csv"]
        )

        if uploaded_file is not None:

            df = pd.read_csv(uploaded_file)

            if not {"date", "close"}.issubset(df.columns):
                st.error("CSV에 date, close 컬럼이 필요합니다.")

            else:
                df["date"] = pd.to_datetime(
                    df["date"],
                    errors="coerce"
                )

                df["close"] = pd.to_numeric(
                    df["close"],
                    errors="coerce"
                )

                df = (
                    df.dropna(subset=["date", "close"])
                    .sort_values("date")
                    .drop_duplicates("date")
                    .set_index("date")
                )

                if df.empty:
                    st.error("유효한 주가 데이터가 없습니다.")

                else:
                    daily = df["close"]
                    weekly = daily.resample("W-FRI").last().dropna()
                    monthly = daily.resample("ME").last().dropna()

                    col1, col2, col3 = st.columns(3)

                    col1.metric(
                        "일봉 RSI",
                        f"{calculate_rsi(daily).iloc[-1]:.2f}"
                    )

                    col2.metric(
                        "주봉 RSI",
                        f"{calculate_rsi(weekly).iloc[-1]:.2f}"
                    )

                    col3.metric(
                        "월봉 RSI",
                        f"{calculate_rsi(monthly).iloc[-1]:.2f}"
                    )


# ==========================================
# 3. 공포·탐욕 지수
# ==========================================

elif menu == "공포·탐욕 지수":

    st.header("시장 공포·탐욕 지수")

    st.write("미국 및 한국 시장 투자심리 데이터 연동 예정")


# ==========================================
# 4. 미국 국채금리
# ==========================================

elif menu == "미국 국채금리":

    st.header("미국 국채금리")

    st.caption(
        "미국 10년물·20년물·30년물 국채금리 모니터링"
    )

    st.divider()

    # 데이터 수집
    try:
        df = load_treasury_data()

        # 유효한 금리 데이터가 있는 행만 사용
        valid_df = df.dropna(
            subset=["10년물", "20년물", "30년물"],
            how="all"
        )

        if valid_df.empty:
            st.warning("국채금리 데이터가 없습니다.")

        else:
            # 가장 최근 관측 데이터
            latest = valid_df.iloc[-1]

            # 직전 관측 데이터
            previous = valid_df.iloc[-2]

            latest_date = latest["date"].strftime(
                "%Y-%m-%d"
            )

            st.subheader("최근 국채금리")

            st.caption(
                f"최근 관측일: {latest_date}"
            )

            # 금리 카드
            col1, col2, col3 = st.columns(3)

            col1.metric(
                label="미국 10년물",
                value=f"{latest['10년물']:.2f}%",
                delta=f"{latest['10년물'] - previous['10년물']:.2f}%p"
            )

            col2.metric(
                label="미국 20년물",
                value=f"{latest['20년물']:.2f}%",
                delta=f"{latest['20년물'] - previous['20년물']:.2f}%p"
            )

            col3.metric(
                label="미국 30년물",
                value=f"{latest['30년물']:.2f}%",
                delta=f"{latest['30년물'] - previous['30년물']:.2f}%p"
            )

            # ==========================================
            # 30년물 - 10년물 금리차
            # ==========================================

            spread_30_10 = latest["30년물"] - latest["10년물"]

            previous_spread_30_10 = (
                previous["30년물"] - previous["10년물"]
            )

            spread_change = (
                spread_30_10 - previous_spread_30_10
            )

            st.metric(
                label="30년물 - 10년물 금리차",
                value=f"{spread_30_10:.2f}%p",
                delta=f"{spread_change:.2f}%p"
            )

            st.divider()

            # 금리 추이 차트
            
            # ==========================================
            # 미국 국채금리 추이 그래프
            # ==========================================

            st.subheader("미국 국채금리 장기 추이")

            # 날짜를 기준으로 그래프 데이터 구성
            chart_df = valid_df.copy()

            # Plotly 선 그래프 생성
            fig = px.line(
                chart_df,
                x="date",
                y=["10년물", "20년물", "30년물"],
                labels={
                    "date": "날짜",
                    "value": "금리 (%)",
                    "variable": "국채 만기"
                },
                title="미국 10년물·20년물·30년물 국채금리"
            )

            # 그래프 크기 및 확대/축소 설정
            fig.update_layout(
                height=550,
                hovermode="x unified",
                xaxis=dict(
                    title="날짜",
                    rangeslider=dict(visible=True),
                    rangeselector=dict(
                        buttons=[
                            dict(count=1, label="1년",
                                step="year", stepmode="backward"),
                            dict(count=5, label="5년",
                                step="year", stepmode="backward"),
                            dict(count=10, label="10년",
                                step="year", stepmode="backward"),
                            dict(count=20, label="20년",
                                step="year", stepmode="backward"),
                            dict(label="전체", step="all")
                        ]
                    )
                ),
                yaxis=dict(title="금리 (%)"),
                legend=dict(title="국채 만기")
            )

            # Streamlit 화면에 그래프 표시
            st.plotly_chart(
                fig,
                use_container_width=True
            )

            st.caption("단위: 연 수익률(%) / 일별 관측 데이터")


            # ==========================================
            # 30년물 - 10년물 금리차 추이
            # ==========================================

            st.divider()

            st.subheader("미국 장단기 금리차 추이")

            # 금리차 계산용 데이터 복사
            spread_df = valid_df.copy()

            # 30년물 - 10년물 금리차 계산
            spread_df["금리차"] = (
                spread_df["30년물"] - spread_df["10년물"]
            )

            # 두 금리 모두 데이터가 있는 날짜만 사용
            spread_df = spread_df.dropna(
                subset=["30년물", "10년물"]
            )

            # 금리차 그래프 생성
            spread_fig = px.line(
                spread_df,
                x="date",
                y="금리차",
                labels={
                    "date": "날짜",
                    "금리차": "금리차 (%p)"
                },
                title="미국 30년물 - 10년물 금리차"
            )

            # 그래프 설정
            spread_fig.update_layout(
                height=450,
                hovermode="x unified",
                xaxis=dict(
                    title="날짜",
                    rangeslider=dict(
                        visible=True
                    ),
                    rangeselector=dict(
                        buttons=[
                            dict(
                                count=1,
                                label="1년",
                                step="year",
                                stepmode="backward"
                            ),
                            dict(
                                count=5,
                                label="5년",
                                step="year",
                                stepmode="backward"
                            ),
                            dict(
                                count=10,
                                label="10년",
                                step="year",
                                stepmode="backward"
                            ),
                            dict(
                                count=20,
                                label="20년",
                                step="year",
                                stepmode="backward"
                            ),
                            dict(
                                label="전체",
                                step="all"
                            )
                        ]
                    )
                ),
                yaxis=dict(
                    title="금리차 (%p)",
                    zeroline=True
                )
            )

            # 화면에 표시
            st.plotly_chart(
                spread_fig,
                use_container_width=True
            )

            st.caption(
                "금리차 = 미국 30년물 국채금리 - 미국 10년물 국채금리"
            )



            # 원본 데이터 확인
            with st.expander("국채금리 데이터 확인"):

                display_df = valid_df.copy()

                display_df["date"] = (
                    display_df["date"].dt.strftime("%Y-%m-%d")
                )

                st.dataframe(
                    display_df,
                    use_container_width=True,
                    hide_index=True
                )

    except Exception as e:

        st.error(
            f"국채금리 데이터 수집 중 오류가 발생했습니다: {e}"
        )
