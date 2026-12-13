import pandas as pd
import streamlit as st
import yfinance as yf

st.set_page_config(
    page_title="주식 데이터 분석기",
    page_icon="📈",
    layout="centered",
)

st.title("주식 데이터 분석기")

# 종목 코드 입력 (기본값: 빈 문자열)
ticker_input = st.text_input(
    "종목 코드 입력",
    value="",
    placeholder="예: 005930.KS (삼성전자), 000660.KS (SK하이닉스), AAPL (애플)",
)

# 기간 선택 (1개월, 3개월, 6개월, 1년)
PERIOD_MAP = {
    "1개월": "1mo",
    "3개월": "3mo",
    "6개월": "6mo",
    "1년": "1y",
}
selected_period_label = st.selectbox("기간 선택", list(PERIOD_MAP.keys()))


def resolve_ticker_and_history(raw_code: str, period: str):
    """종목 코드로 yfinance Ticker 객체와 기간별 역사적 데이터를 조회합니다.
    6자리 숫자(한국 종목 코드)만 입력된 경우 .KS(코스피), .KQ(코스닥)도 순차적으로 시도합니다.
    """
    code = raw_code.strip().upper()
    candidates = [code]
    if code.isdigit() and len(code) == 6:
        candidates = [f"{code}.KS", f"{code}.KQ", code]

    for symbol in candidates:
        stock = yf.Ticker(symbol)
        hist = stock.history(period=period)
        if not hist.empty:
            return symbol, stock, hist

    return code, yf.Ticker(code), pd.DataFrame()


def format_price(price: float, currency: str) -> str:
    if currency == "KRW":
        return f"{price:,.0f}원"
    if currency == "USD":
        return f"${price:,.2f}"
    if currency:
        return f"{price:,.2f} {currency}"
    return f"{price:,.2f}"


if st.button("데이터 조회", type="primary"):
    if not ticker_input.strip():
        st.warning("종목 코드를 입력해주세요. (예: 005930.KS, 000660.KS, AAPL)")
    else:
        period_code = PERIOD_MAP[selected_period_label]

        with st.spinner("데이터를 가져오는 중입니다..."):
            try:
                symbol, stock, hist = resolve_ticker_and_history(
                    ticker_input, period_code
                )

                if hist.empty:
                    st.error(
                        f"'{ticker_input}' 종목의 데이터를 찾을 수 없습니다. 종목 코드를 확인해주세요."
                    )
                else:
                    try:
                        info = stock.info or {}
                    except Exception:
                        info = {}

                    # 회사명
                    company_name = (
                        info.get("longName")
                        or info.get("shortName")
                        or symbol
                    )

                    # 통화
                    currency = (
                        info.get("currency")
                        or stock.fast_info.get("currency")
                        or ("KRW" if symbol.endswith((".KS", ".KQ")) else "")
                    )

                    # 현재가
                    current_price = (
                        info.get("currentPrice")
                        or info.get("regularMarketPrice")
                        or stock.fast_info.get("lastPrice")
                        or float(hist["Close"].iloc[-1])
                    )

                    # 전일 종가
                    previous_close = (
                        info.get("previousClose")
                        or info.get("regularMarketPreviousClose")
                        or stock.fast_info.get("previousClose")
                    )
                    if not previous_close and len(hist) >= 2:
                        previous_close = float(hist["Close"].iloc[-2])

                    # 전일 대비 등락률 계산
                    if current_price is not None and previous_close:
                        price_diff = current_price - previous_close
                        change_rate = (price_diff / previous_close) * 100
                        change_rate_str = f"{change_rate:+.2f}%"
                        diff_str = (
                            f"{price_diff:+,.0f}원"
                            if currency == "KRW"
                            else f"{price_diff:+,.2f}"
                        )
                    else:
                        change_rate_str = "데이터 없음"
                        diff_str = None

                    current_price_str = (
                        format_price(current_price, currency)
                        if current_price is not None
                        else "데이터 없음"
                    )

                    # 1. 완료 메시지
                    st.success(f"'{company_name}' 데이터 조회가 완료되었습니다.")

                    # 2. 회사명, 현재가, 전일 대비 등락률 표시
                    st.subheader(f"회사명: {company_name} ({symbol})")

                    col1, col2 = st.columns(2)
                    with col1:
                        st.metric(label="현재가", value=current_price_str)
                    with col2:
                        st.metric(
                            label="전일 대비 등락률",
                            value=change_rate_str,
                            delta=diff_str,
                        )

                    # 3. 역사적 데이터 테이블 표시
                    st.subheader(f"역사적 데이터 ({selected_period_label})")
                    hist_display = hist.sort_index(ascending=False).copy()
                    hist_display.index = hist_display.index.strftime("%Y-%m-%d")
                    hist_display.index.name = "날짜"
                    st.dataframe(hist_display)

            except Exception as e:
                st.error(f"데이터 조회 중 오류가 발생했습니다: {e}")
