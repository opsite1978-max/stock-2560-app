import streamlit as st
import yfinance as yf
import pandas as pd
import twstock
import matplotlib.pyplot as plt

# 設定網頁標題與圖示
st.set_page_config(page_title="2560戰法獵手", page_icon="📈")

# 解決 matplotlib 中文顯示問題 (嘗試多種字體)
plt.rcParams['font.sans-serif'] = ['Arial Unicode MS', 'Microsoft JhengHei', 'SimHei', 'Heiti TC']
plt.rcParams['axes.unicode_minus'] = False

# --- 側邊欄設定 ---
st.sidebar.header("⚙️ 參數設定")
ticker_option = st.sidebar.selectbox(
    "選擇掃描範圍",
    ("🔥 台灣50 (權值股)", "🚢 航運股", "🤖 AI 概念股", "📝 自訂輸入", "⚡ 全市場 (上市櫃)")
)

if ticker_option == "📝 自訂輸入":
    custom_tickers = st.sidebar.text_input("輸入代號 (用逗號隔開)", "2330.TW, 2603.TW")

tolerance = st.sidebar.slider("回踩容忍度 (%)", 0.5, 5.0, 1.5, 0.1)
min_vol = st.sidebar.number_input("最小成交量 (張)", value=1000, step=500)

st.sidebar.markdown("---")
st.sidebar.markdown("### 關於 2560 戰法")
st.sidebar.info(
    "1. **量能多頭**: 5MV > 60MV\n"
    "2. **縮量**: 今日量 < 5MV\n"
    "3. **回踩**: 股價回測 25MA 不破"
)

# --- 股票池定義 ---
# 為了效能，使用快取裝飾器
@st.cache_data
def get_stock_list(option, custom_input=""):
    if option == "🔥 台灣50 (權值股)":
        return ["2330.TW", "2317.TW", "2454.TW", "2308.TW", "2303.TW", "2881.TW", "2412.TW", "2382.TW", "2002.TW", "1216.TW", "2603.TW", "1301.TW", "1303.TW", "2882.TW"]
    elif option == "🚢 航運股":
        return ["2603.TW", "2609.TW", "2615.TW", "2618.TW", "2610.TW", "2637.TW", "2606.TW", "5608.TW"]
    elif option == "🤖 AI 概念股":
        return ["3231.TW", "2382.TW", "2356.TW", "6669.TW", "2376.TW", "3017.TW", "2421.TW", "3661.TW", "3443.TW"]
    elif option == "📝 自訂輸入":
        return [x.strip() for x in custom_input.split(",") if x.strip()]
    elif option == "⚡ 全市場 (上市櫃)":
        # 抓取全市場代號 (為了示範速度，這裡只抓上市普通股)
        # 實際全市場掃描會較久，建議在 App 上顯示警告
        codes = []
        for code, info in twstock.codes.items():
            if info.type == "股票" and info.market in ["上市", "上櫃"]:
                suffix = ".TW" if info.market == "上市" else ".TWO"
                codes.append(f"{code}{suffix}")
        return codes
    return []

# --- 主畫面 ---
st.title("📈 2560 潛在起漲股獵手")
st.write(f"目前選擇範圍：**{ticker_option}** | 回踩容忍度：**{tolerance}%**")

if st.button("🚀 開始掃描"):
    stock_list = get_stock_list(ticker_option, custom_tickers if ticker_option == "📝 自訂輸入" else "")
    
    if not stock_list:
        st.error("股票清單為空！")
    else:
        # 進度條
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        results = []
        
        # 限制全市場掃描數量以免 Streamlit 記憶體爆掉 (如果是全市場，先掃前 500 檔或隨機)
        # 這裡為了穩定性，我們不做特殊限制，但使用者需知悉速度
        
        for i, ticker in enumerate(stock_list):
            # 更新進度
            progress = (i + 1) / len(stock_list)
            progress_bar.progress(progress)
            status_text.text(f"正在掃描: {ticker} ({i+1}/{len(stock_list)})")
            
            try:
                # 抓取資料
                df = yf.download(ticker, period="6mo", progress=False)
                if isinstance(df.columns, pd.MultiIndex):
                    df.columns = df.columns.get_level_values(0)
                
                if len(df) < 60: continue

                # 計算指標
                ma25 = df['Close'].rolling(window=25).mean()
                v5 = df['Volume'].rolling(window=5).mean()
                v60 = df['Volume'].rolling(window=60).mean()

                last_c = df['Close'].iloc[-1]
                last_l = df['Low'].iloc[-1]
                last_v = df['Volume'].iloc[-1]
                last_ma25 = ma25.iloc[-1]
                last_v5 = v5.iloc[-1]
                last_v60 = v60.iloc[-1]
                
                # 過濾成交量
                if last_v < min_vol * 1000: continue

                # 策略邏輯
                cond1 = last_v5 > last_v60 # 量能多頭
                cond2 = last_v < last_v5   # 縮量
                cond3 = (last_l <= last_ma25 * (1 + tolerance/100)) and (last_c >= last_ma25 * 0.99) # 回踩

                if cond1 and cond2 and cond3:
                    results.append({
                        "代號": ticker,
                        "收盤價": round(last_c, 2),
                        "25MA": round(last_ma25, 2),
                        "乖離率(%)": round(((last_c - last_ma25)/last_ma25)*100, 2),
                        "成交量": int(last_v),
                        "df": df,
                        "ma25": ma25,
                        "v5": v5, 
                        "v60": v60
                    })
                    
            except Exception as e:
                continue
        
        progress_bar.empty()
        status_text.empty()

        if not results:
            st.warning("⚠️ 掃描完畢，沒有發現符合條件的股票。建議放寬「回踩容忍度」。")
        else:
            st.success(f"🎉 發現 {len(results)} 檔符合條件！")
            
            # 顯示表格
            res_df = pd.DataFrame(results)
            st.dataframe(res_df[["代號", "收盤價", "25MA", "乖離率(%)", "成交量"]])

            # 繪製圖表
            st.markdown("### 📊 詳細走勢圖")
            for item in results:
                st.subheader(f"{item['代號']} - 收盤 {item['收盤價']}")
                
                df = item['df']
                fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6), sharex=True, gridspec_kw={'height_ratios': [3, 1]})
                
                # 價格圖
                ax1.plot(df.index, df['Close'], label='Close', color='black')
                ax1.plot(df.index, item['ma25'], label='25 MA', color='orange', linewidth=2)
                ax1.scatter(df.index[-1], df['Low'].iloc[-1], color='red', s=100, marker='^', label='Signal', zorder=5)
                ax1.legend()
                ax1.grid(True, alpha=0.3)
                
                # 量能圖
                colors = ['red' if c > o else 'green' for c, o in zip(df['Close'], df['Open'])]
                ax2.bar(df.index, df['Volume'], color=colors, alpha=0.3)
                ax2.plot(df.index, item['v5'], color='blue', label='5MV')
                ax2.plot(df.index, item['v60'], color='purple', label='60MV')
                ax2.legend()
                ax2.grid(True, alpha=0.3)
                
                st.pyplot(fig)
