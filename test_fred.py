from utils.fred_api import fetch_treasury_yields

# 미국 국채금리 데이터 수집
df = fetch_treasury_yields(
    start_date="2026-10-01"
)

# 최근 데이터 5개 출력
print("\n===== 미국 국채금리 데이터 =====")

print(df.tail(5).to_string(index=False))

print("\n===== 데이터 확인 =====")

print("전체 데이터 개수:", len(df))

print("최근 관측일:", df["date"].max().date())