
import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import feedparser
from datetime import datetime
from zoneinfo import ZoneInfo

st.set_page_config(page_title="US Momentum Web", page_icon="📈", layout="wide")
st.title("📈 미국주식 모멘텀 매매 웹 대시보드")
st.caption("반자동 분석 도구 | 주문은 직접 실행 | +3% 수익은 보장되지 않습니다")

st.markdown("""
**분석 흐름:** 미국 시장 지표 → 관심 종목 모멘텀/거래량 스캔 → WATCH 후보 → 진입 전 확인 → 목표가·손절가 계산
""")

default = "NVDA, AMD, TSLA, PLTR, SOFI, AAPL, MSFT, AMZN, META, COIN, SMCI, HOOD, IONQ, RIVN, MU, AVGO, ARM, TSM"
with st.sidebar:
    st.header("설정")
    tickers = st.text_area("분석 티커 (쉼표/줄바꿈)", default, height=180)
    capital = st.number_input("총 투자금 (원)", min_value=100000, value=1000000, step=100000)
    slots = st.slider("분할 투자 종목 수", 1, 5, 3)
    target = st.number_input("목표 수익률 (%)", 0.5, 10.0, 3.0, 0.5)
    stop = st.number_input("참고 손절 (%)", 0.5, 10.0, 2.0, 0.5)
    min_price = st.number_input("최저 주가 ($)", 1.0, 1000.0, 5.0, 1.0)
    max_price = st.number_input("최고 주가 ($)", 5.0, 5000.0, 250.0, 5.0)
    min_avg_volume = st.number_input("최소 20일 평균 거래량", 100000, 100000000, 1000000, 100000)
    fx = st.number_input("계산용 환율 (원/$)", 1000.0, 2000.0, 1400.0, 10.0)
    scan = st.button("시장 및 종목 분석", type="primary", use_container_width=True)

def parse_symbols(s):
    return list(dict.fromkeys(x.strip().upper() for x in s.replace("\n", ",").split(",") if x.strip()))[:50]

def market_data():
    symbols={"S&P 500":"^GSPC","NASDAQ":"^IXIC","Dow Jones":"^DJI","VIX":"^VIX","US 10Y":"^TNX"}
    out=[]
    for label,sym in symbols.items():
        try:
            d=yf.Ticker(sym).history(period="5d",interval="1d")
            if len(d)>1:
                p=float(d.Close.iloc[-1]); prev=float(d.Close.iloc[-2])
                out.append({"지표":label,"현재":round(p,2),"일간 변화(%)":round((p/prev-1)*100,2)})
        except Exception: pass
    return pd.DataFrame(out)

def scan_one(sym):
    try:
        d=yf.Ticker(sym).history(period="3mo",interval="1d",auto_adjust=True)
        if len(d)<25: return None
        c=d.Close; last=float(c.iloc[-1]); prev=float(c.iloc[-2])
        sma20=float(c.tail(20).mean()); sma50=float(c.tail(50).mean()) if len(c)>=50 else sma20
        r5=(last/float(c.iloc[-6])-1)*100
        r20=(last/float(c.iloc[-21])-1)*100 if len(c)>=21 else 0
        avgvol=float(d.Volume.tail(20).mean()); volratio=float(d.Volume.iloc[-1])/avgvol if avgvol else 0
        high20=float(d.High.tail(20).max())
        score=(2 if last>sma20 else 0)+(2 if sma20>sma50 else 0)+(2 if r5>2 else 0)+(1 if r20>5 else 0)+(2 if volratio>1.5 else 0)+(1 if last>=high20*.97 else 0)
        candidate=last>=min_price and last<=max_price and avgvol>=min_avg_volume and score>=6
        return {"티커":sym,"최근 종가($)":round(last,2),"일간(%)":round((last/prev-1)*100,2),"5일(%)":round(r5,2),"20일(%)":round(r20,2),"거래량/20일평균":round(volratio,2),"20일선":round(sma20,2),"50일선":round(sma50,2),"20일고점 근접":"예" if last>=high20*.97 else "아니오","모멘텀 점수":score,"상태":"WATCH" if candidate else "—","목표가 +%($)":round(last*(1+target/100),2),"참고 손절가 -%($)":round(last*(1-stop/100),2),"1종목 배정액(원)":round(capital/slots)}
    except Exception as e:
        return {"티커":sym,"오류":str(e)[:120]}

def get_news():
    sources=[("Yahoo Finance","https://finance.yahoo.com/news/rssindex"),("MarketWatch","https://feeds.marketwatch.com/marketwatch/topstories/")]
    items=[]
    for source,url in sources:
        try:
            f=feedparser.parse(url)
            for e in f.entries[:15]:
                items.append({"출처":source,"제목":e.get("title",""),"게시":e.get("published",""),"링크":e.get("link","")})
        except Exception: pass
    return pd.DataFrame(items).drop_duplicates("제목")

st.warning("무료 데이터 소스는 지연·누락·API 제한이 있을 수 있습니다. 종목 점수는 승률 예측이 아니며, WATCH는 매수 신호가 아닙니다.")
if scan:
    syms=parse_symbols(tickers)
    with st.spinner("시장 데이터와 종목별 가격/거래량을 조회하고 있습니다..."):
        m=market_data()
        rows=[scan_one(s) for s in syms]
        rows=[x for x in rows if x]
        df=pd.DataFrame(rows)
        news=get_news()
    st.subheader("시장 현황")
    if not m.empty: st.dataframe(m,use_container_width=True,hide_index=True)
    st.subheader("모멘텀 스캔")
    if not df.empty:
        df=df.sort_values("모멘텀 점수",ascending=False)
        st.dataframe(df,use_container_width=True,hide_index=True)
        watch=df[df["상태"]=="WATCH"]
        st.subheader("관찰 후보")
        if len(watch):
            st.success(f"WATCH 후보 {len(watch)}개. 진입 전 장초 5~15분 범위, 거래량, VWAP, 스프레드, 뉴스 원문을 확인하세요.")
            st.dataframe(watch,use_container_width=True,hide_index=True)
        else: st.info("조건을 만족하는 후보가 없습니다. 조건이 없으면 거래하지 않는 것도 전략입니다.")
        st.download_button("CSV 다운로드",df.to_csv(index=False).encode("utf-8-sig"),"momentum_results.csv","text/csv")
    else: st.error("데이터를 받지 못했습니다. 티커 또는 공급자 제한을 확인하세요.")
    st.subheader("시장 뉴스 헤드라인")
    if not news.empty:
        for _,r in news.head(25).iterrows(): st.markdown(f"- [{r['제목']}]({r['링크']}) · {r['출처']} · {r['게시']}")
    else: st.write("뉴스를 불러오지 못했습니다.")
else:
    st.subheader("사용 방법")
    st.markdown("""
    1. 왼쪽에서 티커 목록과 투자 조건을 설정합니다.
    2. **시장 및 종목 분석**을 누릅니다.
    3. 지수 변화, 모멘텀 점수, WATCH 후보, 목표가/참고 손절가를 확인합니다.
    4. 후보를 매수하기 전에 해당일 뉴스, 프리마켓 유동성, 장초 가격 범위와 VWAP를 별도로 확인합니다.
    5. 실제 매수·매도 주문은 증권사 앱에서 직접 실행합니다.
    """)
    st.subheader("초기 전략 체크리스트")
    st.markdown("""
    - 장 시작 직후 시장가 추격 매수는 피하고 첫 5~15분 관찰
    - 거래량 동반 초기 고점 돌파 및 VWAP 위 유지 여부 확인
    - +3% 목표가 주문은 체결 보장이 아님
    - -2% 참고 손절은 갭 하락/슬리피지로 실제 손실이 커질 수 있음
    - 매일 매매 강제 금지, 일일 손실 제한 설정
    """)
st.caption("데이터 출처: Yahoo Finance 가격 데이터 및 공개 RSS 뉴스. 투자 판단과 주문 책임은 사용자에게 있습니다.")
