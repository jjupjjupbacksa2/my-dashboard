import streamlit as st
import pandas as pd
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

# 화면을 넓게 사용하도록 페이지를 설정합니다.
st.set_page_config(page_title="영업팀 매출 현황", layout="wide")

# CSV 파일을 날짜형으로 읽고 결과를 캐시해 반복해서 읽지 않습니다.
@st.cache_data
def load_data():
    return pd.read_csv(Path(__file__).resolve().parent / "sales_sample.csv")


# 상단 메뉴에서 보고 싶은 대시보드를 선택합니다.
page = st.radio("대시보드 선택", ["영업팀 매출 현황", "페달 제품 현황"], horizontal=True, label_visibility="collapsed")

if page == "영업팀 매출 현황":
    try:
        df = load_data()
    except FileNotFoundError:
        st.info("매출 데이터 파일을 찾을 수 없어요. app.py와 같은 폴더에 sales_sample.csv가 있는지 파일 이름과 위치를 확인해 주세요.")
        st.stop()
    except (OSError, UnicodeError, pd.errors.ParserError, pd.errors.EmptyDataError):
        st.info("매출 데이터 파일을 읽을 수 없어요. sales_sample.csv의 내용과 파일 형식을 확인해 주세요.")
        st.stop()

    # 필요한 열을 먼저 확인한 뒤 날짜와 매출을 읽습니다.
    required_sales_columns = ["date", "region", "category", "sales", "quantity"]
    missing_columns = [column for column in required_sales_columns if column not in df.columns]
    if missing_columns:
        st.info(f"매출 데이터에 필요한 열이 없어요: {', '.join(missing_columns)}. CSV 파일에 해당 열을 추가해 주세요.")
        st.stop()
    if df.empty:
        st.info("매출 데이터가 비어 있어요. CSV 파일에 매출 데이터를 추가해 주세요.")
        st.stop()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["sales"] = pd.to_numeric(df["sales"], errors="coerce")
    if df["date"].isna().any() or df["sales"].isna().any():
        st.info("날짜 또는 매출 값이 올바르지 않아요. CSV 파일의 date와 sales 값을 확인해 주세요.")
        st.stop()

    # 사이드바에서 지역, 카테고리, 기간을 선택합니다.
    st.sidebar.title("조건 선택")
    regions = sorted(df["region"].dropna().unique())
    categories = sorted(df["category"].dropna().unique())
    selected_regions = st.sidebar.multiselect("지역", regions, default=regions)
    selected_category = st.sidebar.selectbox("카테고리", ["전체"] + categories)
    first_date = df["date"].min().date()
    last_date = df["date"].max().date()
    if first_date == last_date:
        st.sidebar.write(f"기간: {first_date}")
        selected_dates = (first_date, last_date)
    else:
        selected_dates = st.sidebar.slider("기간", min_value=first_date, max_value=last_date, value=(first_date, last_date))

    # 선택한 조건에 맞는 데이터만 남깁니다.
    filtered = df[
        df["region"].isin(selected_regions)
        & df["date"].dt.date.between(selected_dates[0], selected_dates[1])
    ]
    if selected_category != "전체":
        filtered = filtered[filtered["category"] == selected_category]
    st.sidebar.write(f"선택 조건: {len(filtered):,}건 / 전체 {len(df):,}건")

    # 대시보드 제목과 데이터 기준 기간을 표시합니다.
    st.title("영업팀 매출 현황")
    st.caption("데이터 기준: 2026년 1~10월")

    if filtered.empty:
        st.info("조건에 맞는 데이터가 없어요. 조건을 넓혀 보세요.")
        st.stop()

    # 매출 요약과 상세 데이터를 보여줄 탭을 만듭니다.
    summary_tab, detail_tab = st.tabs(["요약", "상세 데이터"])

    # 요약 탭에 매출과 주문 지표를 가로로 표시합니다.
    with summary_tab:
        total_sales = filtered["sales"].sum()
        order_count = len(filtered)
        average_order = filtered["sales"].mean() if order_count else 0

        sales_col, count_col, average_col = st.columns(3)
        sales_col.metric("총 매출", f"{total_sales:,.0f}원")
        count_col.metric("주문 건수", f"{order_count:,}건")
        average_col.metric("평균 주문액", f"{average_order:,.0f}원")

        # 월별 매출 합계로 선 그래프를 그립니다.
        st.subheader("월별 매출 추이")
        monthly_sales = filtered.groupby(filtered["date"].dt.to_period("M"))["sales"].sum()
        monthly_sales.index = monthly_sales.index.astype(str)
        st.line_chart(monthly_sales)

        # 지역별 매출 합계를 큰 순서로 막대 그래프에 표시합니다.
        st.subheader("지역별 매출")
        regional_sales = filtered.groupby("region")["sales"].sum().sort_values(ascending=False)
        st.bar_chart(regional_sales, sort=False)

    # 상세 데이터 탭에 선택한 데이터를 행 번호 없이 표시합니다.
    with detail_tab:
        st.dataframe(filtered, width="stretch", hide_index=True)


else:
    st.title("페달 제품 현황")
    st.caption("카테고리와 최대 가격을 선택해 제품을 비교해 보세요.")

    try:
        # 매번 새로 요청해 서버와 제품 데이터의 현재 상태를 확인합니다.
        # 배포 환경에서는 Secrets 또는 환경 변수로 API 주소를 지정합니다.
        try:
            configured_url = st.secrets.get("PEDALS_API_URL")
        except FileNotFoundError:
            configured_url = None
        api_url = configured_url or os.environ.get("PEDALS_API_URL", "http://127.0.0.1:8000/pedals")
        with urlopen(api_url, timeout=3) as response:
            result = json.load(response)
        if not isinstance(result, dict) or not isinstance(result.get("items"), list):
            raise ValueError("예상하지 못한 응답")
        products = pd.DataFrame(result["items"])
        required_columns = {"id", "name", "brand", "category", "price"}
        if not products.empty and not required_columns.issubset(products.columns):
            raise ValueError("필요한 제품 정보가 없습니다")
    except (HTTPError, URLError, TimeoutError, OSError, ValueError):
        # 서버가 꺼져 있거나 응답이 올바르지 않을 때 친절하게 안내합니다.
        st.info("페달 API에 연결할 수 없어요. 배포 환경에서는 공개 API 주소를 PEDALS_API_URL로 설정해 주세요. 영업팀 매출 현황은 계속 이용할 수 있어요.")
        if st.button("다시 시도"):
            st.rerun()
    else:
        if products.empty:
            st.info("현재 등록된 제품이 없어요. API 서버의 제품 데이터를 확인해 주세요.")
        else:
            # 전체 목록에서 카테고리를 만들고 선택한 조건을 함께 적용합니다.
            categories = sorted(products["category"].dropna().unique())
            category_col, price_col = st.columns(2)
            with category_col:
                product_category = st.selectbox("제품 카테고리", ["전체"] + categories)
            with price_col:
                max_price = st.number_input("최대 가격 (원)", min_value=0, max_value=1000000, value=1000000, step=10000)
            selected_products = products[products["price"] <= max_price]
            if product_category != "전체":
                selected_products = selected_products[selected_products["category"] == product_category]

            st.write(f"검색 결과: {len(selected_products):,}개")
            if selected_products.empty:
                st.info("선택한 조건에 맞는 제품이 없어요. 카테고리나 최대 가격을 바꿔 조건을 넓혀 보세요.")
            else:
                st.dataframe(selected_products[["id", "name", "brand", "category", "price"]], width="stretch", hide_index=True)
                st.subheader("제품별 가격")
                # 같은 이름의 제품도 구분할 수 있도록 제품 ID를 함께 표시합니다.
                chart_data = selected_products.copy()
                chart_data["제품"] = chart_data["name"] + " (" + chart_data["id"].astype(str) + ")"
                st.bar_chart(chart_data.set_index("제품")["price"], sort=False)
