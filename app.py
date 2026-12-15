import datetime

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf

st.set_page_config(
    page_title="주식 데이터 분석기",
    page_icon="📈",
    layout="wide",
)

st.title("주식 데이터 분석기")

# 종목 코드 입력 (쉼표로 여러 종목 입력 가능, 기본값: 빈 문자열)
ticker_input = st.text_input(
    "종목 코드 입력 (여러 종목 비교 시 쉼표로 구분)",
    value="",
    placeholder="예: 005930.KS 또는 005930.KS, 000660.KS",
)

# 기간 선택 (1개월, 3개월, 6개월, 1년)
PERIOD_MAP = {
    "1개월": "1mo",
    "3개월": "3mo",
    "6개월": "6mo",
    "1년": "1y",
}
selected_period_label = st.selectbox("기간 선택", list(PERIOD_MAP.keys()))

COLOR_PALETTE = [
    "#2563EB",  # 파랑
    "#DC2626",  # 빨강
    "#16A34A",  # 초록
    "#D97706",  # 주황
    "#9333EA",  # 보라
    "#0891B2",  # 청록
    "#DB2777",  # 핑크
    "#4F46E5",  # 남색
]


def get_candidate_symbols(raw_code: str) -> list[str]:
    code = raw_code.strip().upper()
    if code.isdigit() and len(code) == 6:
        return [f"{code}.KS", f"{code}.KQ", code]
    return [code]


def resolve_ticker_and_history(raw_code: str, period: str):
    """종목 코드로 yfinance Ticker 객체와 기간별 역사적 데이터를 조회합니다.
    6자리 숫자(한국 종목 코드)만 입력된 경우 .KS(코스피), .KQ(코스닥)도 순차적으로 시도합니다.
    """
    candidates = get_candidate_symbols(raw_code)
    for symbol in candidates:
        stock = yf.Ticker(symbol)
        hist = stock.history(period=period)
        if not hist.empty:
            return symbol, stock, hist

    fallback = raw_code.strip().upper()
    return fallback, yf.Ticker(fallback), pd.DataFrame()


def format_price(price: float, currency: str) -> str:
    if currency == "KRW":
        return f"{price:,.0f}원"
    if currency == "USD":
        return f"${price:,.2f}"
    if currency:
        return f"{price:,.2f} {currency}"
    return f"{price:,.2f}"


def format_signed_price(price_diff: float, currency: str) -> str:
    if currency == "KRW":
        return f"{price_diff:+,.0f}원"
    if currency == "USD":
        sign = "+" if price_diff >= 0 else "-"
        return f"{sign}${abs(price_diff):,.2f}"
    if currency:
        return f"{price_diff:+,.2f} {currency}"
    return f"{price_diff:+,.2f}"


def get_price_formats(currency: str) -> tuple[str, str]:
    if currency == "KRW":
        return "%{y:,.0f}원", ",.0f"
    if currency == "USD":
        return "$%{y:,.2f}", ",.2f"
    if currency:
        return f"%{{y:,.2f}} {currency}", ",.2f"
    return "%{y:,.2f}", ",.2f"


def fetch_single_stock(raw_code: str, period_code: str) -> dict | None:
    symbol, stock, hist = resolve_ticker_and_history(raw_code, period_code)
    if hist.empty:
        return None

    try:
        info = stock.info or {}
    except Exception:
        info = {}

    company_name = info.get("longName") or info.get("shortName") or symbol
    currency = (
        info.get("currency")
        or stock.fast_info.get("currency")
        or ("KRW" if symbol.endswith((".KS", ".KQ")) else "")
    )

    current_price = (
        info.get("currentPrice")
        or info.get("regularMarketPrice")
        or stock.fast_info.get("lastPrice")
        or float(hist["Close"].iloc[-1])
    )

    previous_close = (
        info.get("previousClose")
        or info.get("regularMarketPreviousClose")
        or stock.fast_info.get("previousClose")
    )
    if not previous_close and len(hist) >= 2:
        previous_close = float(hist["Close"].iloc[-2])

    if current_price is not None and previous_close:
        price_diff = current_price - previous_close
        change_rate = (price_diff / previous_close) * 100
        change_rate_str = f"{change_rate:+.2f}%"
        diff_str = format_signed_price(price_diff, currency)
    else:
        change_rate_str = "데이터 없음"
        diff_str = None

    current_price_str = (
        format_price(current_price, currency)
        if current_price is not None
        else "데이터 없음"
    )

    return {
        "symbol": symbol,
        "company_name": company_name,
        "currency": currency,
        "current_price": current_price,
        "current_price_str": current_price_str,
        "change_rate_str": change_rate_str,
        "diff_str": diff_str,
        "hist": hist,
    }


def calculate_investment_return(
    raw_code: str, buy_date: datetime.date, invest_amount: float
) -> dict | None:
    """선택한 매수 날짜의 종가 대비 현재 가치와 수익률(%)을 계산합니다."""
    lookback_start = (buy_date - datetime.timedelta(days=10)).strftime(
        "%Y-%m-%d"
    )
    target_date_str = buy_date.strftime("%Y-%m-%d")

    resolved_symbol = None
    resolved_stock = None
    hist = pd.DataFrame()

    for symbol in get_candidate_symbols(raw_code):
        stock = yf.Ticker(symbol)
        df = stock.history(start=lookback_start)
        if not df.empty:
            resolved_symbol = symbol
            resolved_stock = stock
            hist = df.sort_index(ascending=True)
            break

    if resolved_stock is None or hist.empty:
        return None

    hist_dates = hist.index.strftime("%Y-%m-%d")
    on_or_after = hist[hist_dates >= target_date_str]
    if not on_or_after.empty:
        buy_row = on_or_after.iloc[0]
        actual_buy_date = on_or_after.index[0].strftime("%Y-%m-%d")
    else:
        buy_row = hist.iloc[-1]
        actual_buy_date = hist.index[-1].strftime("%Y-%m-%d")

    buy_price = float(buy_row["Close"])
    if buy_price <= 0:
        return None

    try:
        info = resolved_stock.info or {}
    except Exception:
        info = {}

    company_name = (
        info.get("longName") or info.get("shortName") or resolved_symbol
    )
    currency = (
        info.get("currency")
        or resolved_stock.fast_info.get("currency")
        or ("KRW" if resolved_symbol.endswith((".KS", ".KQ")) else "")
    )
    current_price = (
        info.get("currentPrice")
        or info.get("regularMarketPrice")
        or resolved_stock.fast_info.get("lastPrice")
        or float(hist["Close"].iloc[-1])
    )

    current_value = invest_amount * (current_price / buy_price)
    profit_amount = current_value - invest_amount
    return_rate = ((current_price / buy_price) - 1.0) * 100.0

    return {
        "symbol": resolved_symbol,
        "company_name": company_name,
        "currency": currency,
        "actual_buy_date": actual_buy_date,
        "buy_price": buy_price,
        "current_price": current_price,
        "invest_amount": invest_amount,
        "current_value": current_value,
        "profit_amount": profit_amount,
        "return_rate": return_rate,
    }


def build_line_chart(item: dict) -> go.Figure:
    hist_chart = item["hist"].sort_index(ascending=True)
    dates = pd.to_datetime(hist_chart.index.strftime("%Y-%m-%d"))
    hover_price_fmt, y_tick_fmt = get_price_formats(item["currency"])

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=dates,
            y=hist_chart["Close"],
            mode="lines",
            name="종가",
            hovertemplate=(
                f"날짜: %{{x|%Y-%m-%d}}<br>"
                f"가격: {hover_price_fmt}<extra></extra>"
            ),
        )
    )
    fig.update_layout(
        title=f"{item['company_name']} 주가 추이",
        xaxis=dict(title="날짜", tickformat="%Y-%m-%d"),
        yaxis=dict(title="가격", tickformat=y_tick_fmt),
        hovermode="x",
        height=500,
    )
    return fig


def build_candlestick_chart(item: dict) -> go.Figure:
    """시가/고가/저가/종가 캔들스틱 차트 (상승: 파란색, 하락: 빨간색)"""
    hist_chart = item["hist"].sort_index(ascending=True)
    dates = pd.to_datetime(hist_chart.index.strftime("%Y-%m-%d"))
    _, y_tick_fmt = get_price_formats(item["currency"])

    fig = go.Figure(
        data=[
            go.Candlestick(
                x=dates,
                open=hist_chart["Open"],
                high=hist_chart["High"],
                low=hist_chart["Low"],
                close=hist_chart["Close"],
                name=item["company_name"],
                increasing_line_color="#2563EB",
                increasing_fillcolor="#2563EB",
                decreasing_line_color="#EF4444",
                decreasing_fillcolor="#EF4444",
            )
        ]
    )
    fig.update_layout(
        title=f"{item['company_name']} 주가 추이 (캔들스틱)",
        xaxis=dict(
            title="날짜",
            tickformat="%Y-%m-%d",
            hoverformat="%Y-%m-%d",
            rangeslider=dict(visible=False),
        ),
        yaxis=dict(
            title="가격",
            tickformat=y_tick_fmt,
            hoverformat=y_tick_fmt,
        ),
        hovermode="x",
        height=500,
    )
    return fig


def build_comparison_chart(items: list[dict]) -> go.Figure:
    """여러 종목의 시작일 기준 수익률(%) 정규화 비교 차트"""
    fig = go.Figure()

    name_counts: dict[str, int] = {}
    for item in items:
        name_counts[item["company_name"]] = (
            name_counts.get(item["company_name"], 0) + 1
        )

    for idx, item in enumerate(items):
        hist_chart = item["hist"].sort_index(ascending=True)
        close_series = hist_chart["Close"].dropna()
        if close_series.empty:
            continue

        dates = pd.to_datetime(close_series.index.strftime("%Y-%m-%d"))
        base_price = float(close_series.iloc[0])
        normalized_return = ((close_series / base_price) - 1.0) * 100.0

        legend_name = (
            f"{item['company_name']} ({item['symbol']})"
            if name_counts[item["company_name"]] > 1
            else item["company_name"]
        )
        color = COLOR_PALETTE[idx % len(COLOR_PALETTE)]
        formatted_prices = [
            format_price(float(p), item["currency"]) for p in close_series
        ]

        fig.add_trace(
            go.Scatter(
                x=dates,
                y=normalized_return,
                mode="lines",
                name=legend_name,
                line=dict(color=color, width=2.5),
                customdata=formatted_prices,
                hovertemplate=(
                    f"<b>{legend_name}</b><br>"
                    "날짜: %{x|%Y-%m-%d}<br>"
                    "수익률: %{y:+.2f}%<br>"
                    "종가: %{customdata}<extra></extra>"
                ),
            )
        )

    fig.add_hline(y=0, line_dash="dash", line_color="#9CA3AF", line_width=1)
    fig.update_layout(
        title="종목별 수익률 비교 (시작일 기준 정규화)",
        xaxis=dict(title="날짜", tickformat="%Y-%m-%d"),
        yaxis=dict(title="수익률 (%)", ticksuffix="%", tickformat=".2f"),
        hovermode="x",
        showlegend=True,
        legend=dict(
            title="종목명",
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
        ),
        height=520,
    )
    return fig


def render_stock_detail_charts_and_table(item: dict, period_label: str):
    tab_line, tab_candle = st.tabs(["선 차트", "캔들스틱 차트"])
    with tab_line:
        st.plotly_chart(
            build_line_chart(item),
            width="stretch",
            key=f"line_{item['symbol']}",
        )
    with tab_candle:
        st.plotly_chart(
            build_candlestick_chart(item),
            width="stretch",
            key=f"candle_{item['symbol']}",
        )

    st.subheader(f"역사적 데이터 ({period_label})")
    hist_display = item["hist"].sort_index(ascending=False).copy()
    hist_display.index = hist_display.index.strftime("%Y-%m-%d")
    hist_display.index.name = "날짜"
    st.dataframe(hist_display, key=f"df_{item['symbol']}")


# 메인 화면: 데이터 조회 처리
if st.button("데이터 조회", type="primary"):
    raw_codes = [c.strip() for c in ticker_input.split(",") if c.strip()]

    unique_codes: list[str] = []
    seen: set[str] = set()
    for c in raw_codes:
        upper_c = c.upper()
        if upper_c not in seen:
            seen.add(upper_c)
            unique_codes.append(c)

    if not unique_codes:
        st.session_state.pop("query_result", None)
        st.warning(
            "종목 코드를 입력해주세요. (예: 005930.KS 또는 005930.KS, 000660.KS)"
        )
    else:
        period_code = PERIOD_MAP[selected_period_label]
        fetched_items: list[dict] = []
        failed_codes: list[str] = []
        seen_symbols: set[str] = set()

        with st.spinner("데이터를 가져오는 중입니다..."):
            try:
                for code in unique_codes:
                    result = fetch_single_stock(code, period_code)
                    if result is None:
                        failed_codes.append(code)
                    elif result["symbol"] not in seen_symbols:
                        seen_symbols.add(result["symbol"])
                        fetched_items.append(result)

                if not fetched_items:
                    st.session_state.pop("query_result", None)
                    st.error(
                        f"입력하신 종목({', '.join(failed_codes)})의 데이터를 찾을 수 없습니다. 종목 코드를 확인해주세요."
                    )
                else:
                    st.session_state["query_result"] = {
                        "items": fetched_items,
                        "failed_codes": failed_codes,
                        "period_label": selected_period_label,
                    }
            except Exception as e:
                st.session_state.pop("query_result", None)
                st.error(f"데이터 조회 중 오류가 발생했습니다: {e}")

# 사이드바: 수익률 계산기
with st.sidebar:
    st.header("💰 수익률 계산기")

    queried_items: list[dict] = (
        st.session_state["query_result"]["items"]
        if "query_result" in st.session_state
        else []
    )

    if queried_items:
        options = [item["symbol"] for item in queried_items] + ["직접 입력"]
        label_map = {
            item["symbol"]: f"{item['company_name']} ({item['symbol']})"
            for item in queried_items
        }
        selected_option = st.selectbox(
            "계산 종목 선택",
            options=options,
            format_func=lambda x: label_map.get(x, "직접 입력"),
        )
        if selected_option == "직접 입력":
            calc_ticker = st.text_input(
                "종목 코드 입력",
                value="",
                placeholder="예: 005930.KS, AAPL",
                key="sidebar_custom_ticker",
            )
        else:
            calc_ticker = selected_option
    else:
        first_main_code = (
            ticker_input.split(",")[0].strip() if ticker_input.strip() else ""
        )
        calc_ticker = st.text_input(
            "종목 코드",
            value=first_main_code,
            placeholder="예: 005930.KS, AAPL",
            key="sidebar_standalone_ticker",
        )

    today = datetime.date.today()
    buy_date = st.date_input(
        "매수 날짜 선택",
        value=today - datetime.timedelta(days=30),
        min_value=datetime.date(2000, 1, 1),
        max_value=today,
    )

    invest_amount = st.number_input(
        "매수 금액 입력",
        min_value=0,
        value=1000000,
        step=10000,
    )

    if st.button("수익률 계산", type="primary", width="stretch"):
        if not calc_ticker.strip():
            st.session_state.pop("calc_result", None)
            st.warning("계산할 종목 코드를 입력해주세요.")
        elif invest_amount <= 0:
            st.session_state.pop("calc_result", None)
            st.warning("매수 금액은 0보다 크게 입력해주세요.")
        else:
            with st.spinner("수익률 계산 중..."):
                try:
                    calc_res = calculate_investment_return(
                        calc_ticker, buy_date, float(invest_amount)
                    )
                    if calc_res is None:
                        st.session_state.pop("calc_result", None)
                        st.error(
                            f"'{calc_ticker}' 종목의 가격 데이터를 찾을 수 없습니다."
                        )
                    else:
                        st.session_state["calc_result"] = calc_res
                except Exception as e:
                    st.session_state.pop("calc_result", None)
                    st.error(f"수익률 계산 중 오류가 발생했습니다: {e}")

    if "calc_result" in st.session_state:
        res = st.session_state["calc_result"]
        currency = res["currency"]
        profit_amount = res["profit_amount"]
        return_rate = res["return_rate"]

        # 수익은 파란색(#2563EB), 손실은 빨간색(#EF4444)
        if profit_amount > 0:
            accent_color = "#2563EB"
            bg_color = "rgba(37, 99, 235, 0.10)"
            status_text = "수익"
        elif profit_amount < 0:
            accent_color = "#EF4444"
            bg_color = "rgba(239, 68, 68, 0.10)"
            status_text = "손실"
        else:
            accent_color = "#6B7280"
            bg_color = "rgba(107, 114, 128, 0.10)"
            status_text = "변동 없음"

        current_val_str = format_price(res["current_value"], currency)
        profit_amt_str = format_signed_price(profit_amount, currency)
        invest_amt_str = format_price(res["invest_amount"], currency)
        buy_price_str = format_price(res["buy_price"], currency)
        now_price_str = format_price(res["current_price"], currency)

        st.markdown(
            f"""
            <div style="
                margin-top: 0.75rem;
                padding: 1rem;
                border-radius: 0.5rem;
                border-left: 5px solid {accent_color};
                background-color: {bg_color};
            ">
                <div style="font-size: 0.85rem; opacity: 0.8; margin-bottom: 0.25rem;">
                    {res['company_name']} ({res['symbol']})
                </div>
                <div style="font-size: 0.9rem; margin-top: 0.4rem;">현재 가치</div>
                <div style="font-size: 1.5rem; font-weight: 700; color: {accent_color};">
                    {current_val_str}
                </div>
                <div style="font-size: 0.9rem; margin-top: 0.6rem;">수익률 ({status_text})</div>
                <div style="font-size: 1.35rem; font-weight: 700; color: {accent_color};">
                    {return_rate:+.2f}% ({profit_amt_str})
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.caption(
            f"• 매수 원금: {invest_amt_str}  \n"
            f"• 매수 기준일: {res['actual_buy_date']} (종가 {buy_price_str})  \n"
            f"• 현재가: {now_price_str}"
        )

# 메인 화면: 조회 결과 렌더링
if "query_result" in st.session_state:
    query_result = st.session_state["query_result"]
    items: list[dict] = query_result["items"]
    failed_codes: list[str] = query_result["failed_codes"]
    period_label: str = query_result["period_label"]

    if failed_codes:
        st.warning(
            f"일부 종목({', '.join(failed_codes)})의 데이터를 찾을 수 없어 제외했습니다."
        )

    names_joined = ", ".join(f"'{item['company_name']}'" for item in items)
    st.success(f"{names_joined} 데이터 조회가 완료되었습니다.")

    if len(items) == 1:
        item = items[0]
        st.subheader(f"회사명: {item['company_name']} ({item['symbol']})")

        col1, col2 = st.columns(2)
        with col1:
            st.metric(label="현재가", value=item["current_price_str"])
        with col2:
            st.metric(
                label="전일 대비 등락률",
                value=item["change_rate_str"],
                delta=item["diff_str"],
            )

        render_stock_detail_charts_and_table(item, period_label)

    else:
        # 여러 종목 비교 화면
        st.subheader("종목별 현재가 및 등락률")
        cols = st.columns(min(len(items), 4))
        for idx, item in enumerate(items):
            with cols[idx % len(cols)]:
                with st.container(border=True):
                    st.markdown(
                        f"**{item['company_name']}** (`{item['symbol']}`)"
                    )
                    st.metric(
                        label="현재가",
                        value=item["current_price_str"],
                    )
                    st.metric(
                        label="전일 대비 등락률",
                        value=item["change_rate_str"],
                        delta=item["diff_str"],
                    )

        # 시작일 기준 수익률 비교 차트
        st.subheader("여러 종목 수익률 비교")
        st.plotly_chart(
            build_comparison_chart(items),
            width="stretch",
            key="multi_stock_comparison_chart",
        )

        # 개별 종목 상세 (선 차트 / 캔들스틱 차트 탭 및 역사적 데이터)
        st.subheader("종목별 상세 차트 및 역사적 데이터")
        for item in items:
            with st.expander(
                f"{item['company_name']} ({item['symbol']}) 상세 보기",
                expanded=True,
            ):
                render_stock_detail_charts_and_table(item, period_label)
