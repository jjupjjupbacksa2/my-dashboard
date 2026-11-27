import pandas as pd

# CSV 파일을 읽어 데이터프레임으로 만듭니다.
df = pd.read_csv("sales_sample.csv")

# 행과 열의 개수를 확인합니다.
print("행·열 개수:", df.shape)

# 각 열의 이름과 자료형을 확인합니다.
print("\n열 이름과 자료형:")
print(df.dtypes)

# 각 열에 빈칸이 몇 개 있는지 확인합니다.
print("\n열별 빈칸 개수:")
print(df.isna().sum())

# 숫자 열의 개수, 평균, 최솟값 등을 확인합니다.
print("\n숫자 열 요약:")
print(df.describe())

# 서울 지역이면서 매출이 10만 원 이상인 주문을 고릅니다.
seoul_condition = df["region"] == "서울"
sales_condition = df["sales"] >= 100000
filtered_orders = df[seoul_condition & sales_condition]

# 조건에 맞는 주문의 건수를 출력합니다.
print("\n서울 지역 매출 10만 원 이상 주문 건수:", len(filtered_orders))

# 지역별 매출 합계를 큰 순서로 출력합니다.
regional_sales = df.groupby("region")["sales"].sum().sort_values(ascending=False)
print("\n지역별 매출 합계 (내림차순):")
print(regional_sales)
