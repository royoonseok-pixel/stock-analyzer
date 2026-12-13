import pandas as pd
import yfinance as yf


def fetch_hynix_stock_data():
    # DataFrame 출력 시 컬럼 생략 및 지수 표기법(e+06) 방지 설정
    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 1000)
    pd.set_option("display.float_format", "{:,.2f}".format)

    # SK하이닉스 KOSPI 티커 심볼
    ticker_symbol = "000660.KS"
    stock = yf.Ticker(ticker_symbol)

    # 기본 종목 정보 가져오기
    info = stock.info

    # 1. 회사명
    company_name = info.get("longName") or info.get("shortName") or "SK하이닉스"

    # 2. 현재가 및 전일 종가
    current_price = (
        info.get("currentPrice")
        or info.get("regularMarketPrice")
        or stock.fast_info.get("lastPrice")
    )
    previous_close = (
        info.get("previousClose")
        or info.get("regularMarketPreviousClose")
        or stock.fast_info.get("previousClose")
    )

    # 3. 전일 대비 등락률 계산 (%)
    if current_price is not None and previous_close:
        change_rate = ((current_price - previous_close) / previous_close) * 100
        change_rate_str = f"{change_rate:+.2f}%"
    else:
        change_rate_str = "데이터 없음"

    current_price_str = (
        f"{current_price:,.0f}원" if current_price is not None else "데이터 없음"
    )

    print("=== SK하이닉스 주식 정보 ===")
    print(f"회사명: {company_name} ({ticker_symbol})")
    print(f"현재가: {current_price_str}")
    print(f"전일 대비 등락률: {change_rate_str}")
    print()

    # 4. 최근 1개월 역사적 데이터 가져오기 및 처음 5개 행 출력
    hist_1mo = stock.history(period="1mo")
    print("=== 최근 1개월 역사적 데이터 (처음 5개 행) ===")
    if not hist_1mo.empty:
        print(hist_1mo.head(5))
    else:
        print("역사적 데이터를 가져오지 못했습니다.")


if __name__ == "__main__":
    fetch_hynix_stock_data()
