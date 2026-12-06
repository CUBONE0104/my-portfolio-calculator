import base64
from datetime import date, datetime
import pandas as pd
import plotly.express as px
import requests
import streamlit as st
import yfinance as yf

st.set_page_config(
    page_title="雙人資產與曝險計算器", layout="centered", page_icon="💰"
)

GITHUB_TOKEN = st.secrets.get("GITHUB_TOKEN", "")
REPO_NAME = "您的GitHub帳號/您的專案名稱"
CSV_FILE_PATH = "history_data.csv"

COLUMNS = [
    "日期",
    "使用者",
    "總資產(萬)",
    "現金(萬)",
    "股票市值(萬)",
    "現金水位",
    "現金水位(%)",
    "曝險比率",
]


def save_to_github_csv(record: dict):
  if not GITHUB_TOKEN or "您的GitHub帳號" in REPO_NAME:
    return False, "尚未設定 GITHUB_TOKEN 或 REPO_NAME，已先存入本次網頁紀錄。"
  url = f"https://api.github.com/repos/{REPO_NAME}/contents/{CSV_FILE_PATH}"
  headers = {
      "Authorization": f"token {GITHUB_TOKEN}",
      "Accept": "application/vnd.github.v3+json",
  }
  row_str = ",".join(str(record[col]) for col in COLUMNS)

  res = requests.get(url, headers=headers)
  if res.status_code == 200:
    file_data = res.json()
    sha = file_data["sha"]
    old_content = base64.b64decode(file_data["content"]).decode("utf-8").strip()
    lines = old_content.splitlines()
    # 若同一天、同一使用者已有紀錄則覆蓋更新，否則新增一列
    filtered = [
        line
        for idx, line in enumerate(lines)
        if idx == 0
        or not (
            line.startswith(f"{record['日期']},{record['使用者']},")
        )
    ]
    if not filtered:
      filtered = [",".join(COLUMNS)]
    filtered.append(row_str)
    updated_content = "\n".join(filtered) + "\n"
  else:
    sha = None
    updated_content = ",".join(COLUMNS) + "\n" + row_str + "\n"

  payload = {
      "message": f"🤖 更新 {record['使用者']} ({record['日期']}) 資產快照",
      "content": base64.b64encode(updated_content.encode("utf-8")).decode(
          "utf-8"
      ),
  }
  if sha:
    payload["sha"] = sha
  put_res = requests.put(url, headers=headers, json=payload)
  if put_res.status_code in (200, 201):
    return True, f"✅ 已同步儲存 {record['日期']} 的紀錄至 GitHub！"
  return False, f"⚠️ GitHub 寫入失敗（狀態碼 {put_res.status_code}），已保留於本次網頁紀錄。"


def load_initial_history() -> pd.DataFrame:
  url = f"https://raw.githubusercontent.com/{REPO_NAME}/main/{CSV_FILE_PATH}"
  if GITHUB_TOKEN and "您的GitHub帳號" not in REPO_NAME:
    try:
      df = pd.read_csv(url)
      if not df.empty and "日期" in df.columns and "使用者" in df.columns:
        for col in COLUMNS:
          if col not in df.columns:
            df[col] = 0.0
        return df[COLUMNS]
    except Exception:
      pass

  return pd.DataFrame([
      {
          "日期": "2026-11-01",
          "使用者": "卡拉",
          "總資產(萬)": 140.0,
          "現金(萬)": 20.0,
          "股票市值(萬)": 120.0,
          "現金水位": round(20.0 / 120.0, 3),
          "現金水位(%)": round(20.0 / 120.0 * 100, 1),
          "曝險比率": 1.42,
      },
      {
          "日期": "2026-11-15",
          "使用者": "卡拉",
          "總資產(萬)": 148.0,
          "現金(萬)": 24.0,
          "股票市值(萬)": 124.0,
          "現金水位": round(24.0 / 124.0, 3),
          "現金水位(%)": round(24.0 / 124.0 * 100, 1),
          "曝險比率": 1.38,
      },
      {
          "日期": "2026-11-01",
          "使用者": "小魚",
          "總資產(萬)": 60.0,
          "現金(萬)": 10.0,
          "股票市值(萬)": 50.0,
          "現金水位": round(10.0 / 50.0, 3),
          "現金水位(%)": round(10.0 / 50.0 * 100, 1),
          "曝險比率": 1.33,
      },
  ])


@st.cache_data(ttl=600)
def get_taiwan_stock_info(symbol):
  symbol = str(symbol).strip().upper()
  if not symbol:
    return 0.0, "請輸入股號"
  if not symbol.endswith(".TW"):
    symbol = f"{symbol}.TW"
  try:
    ticker = yf.Ticker(symbol)
    price = ticker.fast_info.get("last_price")
    if price is None:
      return 0.0, "查無此股號"
    name = ticker.info.get("shortName") or symbol
    return round(float(price), 2), name
  except Exception:
    return 0.0, "查無此股號"


if "kara_list" not in st.session_state:
  st.session_state.kara_list = [
      {
          "股號": "00631L",
          "股票名稱": "元大台灣50正2",
          "自訂產業備註": "核心槓桿",
          "即時股價": 0.0,
          "原始總成本(萬元)": 70.0,
          "持有股數(股)": 4000,
      },
      {
          "股號": "2330",
          "股票名稱": "台積電",
          "自訂產業備註": "半導體龍頭",
          "即時股價": 0.0,
          "原始總成本(萬元)": 25.0,
          "持有股數(股)": 350,
      },
  ]
  st.session_state.kara_cash = 20.0

if "fish_list" not in st.session_state:
  st.session_state.fish_list = [
      {
          "股號": "00631L",
          "股票名稱": "元大台灣50正2",
          "自訂產業備註": "核心槓桿",
          "即時股價": 0.0,
          "原始總成本(萬元)": 30.0,
          "持有股數(股)": 1500,
      }
  ]
  st.session_state.fish_cash = 10.0

if "history_records" not in st.session_state:
  st.session_state.history_records = load_initial_history()

page = st.sidebar.radio(
    "🌐 選擇計算器主角", ["👦 卡拉的資產計算器", "👧 小魚的資產投資計算器"]
)
user_label, list_key, cash_key = (
    ("卡拉", "kara_list", "kara_cash")
    if page == "👦 卡拉的資產計算器"
    else ("小魚", "fish_list", "fish_cash")
)

st.title(f"{page}")
quick_mode = st.checkbox("⚡ 開啟「秒速快算模式」 (直接手動打總市值)")
st.write("---")

if quick_mode:
  st.subheader("⚡ 秒速曝險快算面板")
  q_cash = st.number_input(
      f"{user_label} 的當前現金總額 (萬元)",
      min_value=0.0,
      value=float(st.session_state[cash_key]),
      step=1.0,
  )
  st.session_state[cash_key] = q_cash
  q_00631l = st.number_input(
      "🚀 00631L 當前總市值 (萬元)", min_value=0.0, value=90.0, step=1.0
  )
  q_others = st.number_input(
      "📈 其他所有股票 當前總市值 (萬元)", min_value=0.0, value=55.0, step=1.0
  )
  current_cash = q_cash
  stock_mv_total = q_00631l + q_others
  total_market_value = current_cash + stock_mv_total
  stock_exposure_total = (q_00631l * 2) + q_others
  exposure_ratio = (
      (stock_exposure_total / total_market_value)
      if total_market_value > 0
      else 0.0
  )
  total_stock_profit, total_roi = 0.0, 0.0
else:
  st.subheader("💵 現金資產配置")
  st.session_state[cash_key] = st.number_input(
      f"{user_label} 的當前現金持有金額 (萬元)",
      min_value=0.0,
      value=float(st.session_state[cash_key]),
      step=1.0,
  )
  st.write("---")
  st.subheader("➕ 新增台股部位")
  col_in1, col_in2 = st.columns(2)
  with col_in1:
    input_symbol = st.text_input("第一步：請輸入台股股號 (如: 2330)")
  with col_in2:
    st.button("🔍 查詢股票資訊")

  if input_symbol:
    current_price, official_name = get_taiwan_stock_info(input_symbol)
    if current_price > 0:
      st.success(
          f"📈 成功尋獲股票！【{official_name}】 | 目前即時股價：{current_price} 元"
      )
      col_in3, col_in4, col_in5 = st.columns(3)
      with col_in3:
        input_shares = st.number_input(
            "第二步：輸入持有股數 (股)", min_value=0, value=1000, step=100
        )
      with col_in4:
        input_cost = st.number_input(
            "第三步：輸入原始總成本 (萬元)", min_value=0.0, value=10.0, step=1.0
        )
      with col_in5:
        input_note = st.text_input("第四步：自訂產業備註", value="AI/半導體")
      if st.button("🚀 確認新增至資產清單", use_container_width=True):
        st.session_state[list_key].append({
            "股號": input_symbol.strip().upper(),
            "股票名稱": official_name,
            "自訂產業備註": input_note,
            "即時股價": current_price,
            "原始總成本(萬元)": input_cost,
            "持有股數(股)": input_shares,
        })
        st.toast(f"✅ 已成功將 {official_name} 加入資產清單！")
        st.rerun()
    else:
      st.error("❌ 找不到該股號。")

  st.write("---")
  st.subheader("📋 當前持股明細表")
  current_list = st.session_state[list_key]
  if current_list:
    updated_rows = []
    for row in current_list:
      p, n = get_taiwan_stock_info(row["股號"])
      row["即時股價"] = p if p > 0 else row.get("即時股價", 0.0)
      if p > 0 and n != "查無此股號":
        row["股票名稱"] = n
      row["當前市值(萬元)"] = round(
          (row["持有股數(股)"] * row["即時股價"]) / 10000, 2
      )
      cost = row["原始總成本(萬元)"]
      row["報酬率(%)"] = (
          round(((row["當前市值(萬元)"] - cost) / cost * 100), 2)
          if cost > 0
          else 0.0
      )
      row["實質曝險額(萬元)"] = (
          row["當前市值(萬元)"] * 2
          if "00631L" in str(row["股號"]).upper()
          else row["當前市值(萬元)"]
      )
      updated_rows.append(row)
    df_display = pd.DataFrame(updated_rows)
    del_list = [
        i
        for i, r in df_display.iterrows()
        if st.checkbox(
            f"刪除 {r['股票名稱']} ({r['股號']})", key=f"del_{user_label}_{i}"
        )
    ]
    if del_list and st.button("🗑️ 執行刪除選中股票"):
      st.session_state[list_key] = [
          item for idx, item in enumerate(current_list) if idx not in del_list
      ]
      st.rerun()
    st.dataframe(
        df_display[[
            "股號",
            "股票名稱",
            "自訂產業備註",
            "即時股價",
            "當前市值(萬元)",
            "報酬率(%)",
        ]],
        use_container_width=True,
    )
    stock_cost_total = df_display["原始總成本(萬元)"].sum()
    stock_mv_total = df_display["當前市值(萬元)"].sum()
    stock_exposure_total = df_display["實質曝險額(萬元)"].sum()
  else:
    stock_cost_total, stock_mv_total, stock_exposure_total = 0.0, 0.0, 0.0

  current_cash = st.session_state[cash_key]
  total_cost = stock_cost_total
  total_market_value = current_cash + stock_mv_total
  exposure_ratio = (
      (stock_exposure_total / total_market_value)
      if total_market_value > 0
      else 0.0
  )
  total_stock_profit = stock_mv_total - total_cost
  total_roi = (total_stock_profit / total_cost * 100) if total_cost > 0 else 0.0

# 現金水位 = 現金 / 市值（股票總市值）
cash_level = (current_cash / stock_mv_total) if stock_mv_total > 0 else 0.0
cash_level_pct = cash_level * 100

st.write("---")
col1, col2, col3 = st.columns(3)
with col1:
  st.metric("💰 當前總資產規模", f"{total_market_value:.2f} 萬元")
with col2:
  st.metric(
      "💧 現金水位 (現金/市值)",
      f"{cash_level:.3f} ({cash_level_pct:.1f}%)",
      f"現金 {current_cash:.2f} / 股票市值 {stock_mv_total:.2f} 萬",
  )
with col3:
  st.metric(
      "🎯 實質曝險比率",
      f"{exposure_ratio:.3f} ({exposure_ratio*100:.1f}%)",
  )

if not quick_mode:
  st.metric(
      "🏆 投資組合總帳面損益",
      f"{total_stock_profit:+.2f} 萬元",
      f"總整體投報率 {total_roi:+.2f}%",
  )

st.write("---")
st.subheader("💾 儲存本期資產快照")
c_date, c_btn = st.columns([2, 3])
with c_date:
  record_date = st.date_input("選擇紀錄日期", value=date.today())
with c_btn:
  st.write("")
  st.write("")
  save_clicked = st.button(
      "💾 儲存目前資產快照（現金水位＋曝險＋總資產）",
      use_container_width=True,
  )

if save_clicked:
  date_str = record_date.strftime("%Y-%m-%d")
  new_record = {
      "日期": date_str,
      "使用者": user_label,
      "總資產(萬)": round(float(total_market_value), 2),
      "現金(萬)": round(float(current_cash), 2),
      "股票市值(萬)": round(float(stock_mv_total), 2),
      "現金水位": round(float(cash_level), 3),
      "現金水位(%)": round(float(cash_level_pct), 1),
      "曝險比率": round(float(exposure_ratio), 3),
  }
  df_hist = st.session_state.history_records.copy()
  mask_same = (df_hist["日期"] == date_str) & (df_hist["使用者"] == user_label)
  df_hist = df_hist[~mask_same]
  st.session_state.history_records = pd.concat(
      [df_hist, pd.DataFrame([new_record])], ignore_index=True
  )

  _, msg = save_to_github_csv(new_record)
  st.success(
      f"✅ 已記錄 {user_label} 於 {date_str} 的快照：總資產"
      f" {new_record['總資產(萬)']} 萬｜現金水位 {new_record['現金水位']}'"
      f" ({new_record['現金水位(%)']}%)｜曝險比率 {new_record['曝險比率']}"
  )
  st.caption(msg)

st.write("---")
st.subheader("🔍 曝險健康度評估")
if 1.35 <= exposure_ratio <= 1.50:
  st.success(
      f"✅ 狀態安全：當前總曝險為 **{exposure_ratio:.2f}**，符合 1.35 - 1.50"
      " 黃金區間。"
  )
elif exposure_ratio > 1.50:
  suggested_reduce = (exposure_ratio - 1.5) * total_market_value
  st.error("⚠️ 警訊：曝險過高！已超出上限 1.50。")
  st.info(f"💡 建議：獲利了結約 **{suggested_reduce/2:.1f} 萬元** 轉為現金。")
else:
  st.warning(f"ℹ️ 提示：目前總曝險低於 1.35。")

st.write("---")
st.subheader("📈 各時期歷史折線圖")
user_history = st.session_state.history_records[
    st.session_state.history_records["使用者"] == user_label
].sort_values(by="日期")

if not user_history.empty:
  tab1, tab2, tab3 = st.tabs(
      ["💵 總資產走勢", "💧 現金水位走勢", "🎯 實質曝險比率"]
  )
  with tab1:
    st.plotly_chart(
        px.line(
            user_history,
            x="日期",
            y="總資產(萬)",
            title=f"{user_label} 的總資產變化",
            markers=True,
        ),
        use_container_width=True,
    )
  with tab2:
    st.plotly_chart(
        px.line(
            user_history,
            x="日期",
            y="現金水位(%)",
            title=f"{user_label} 的現金水位變化 (%)",
            markers=True,
        ),
        use_container_width=True,
    )
  with tab3:
    st.plotly_chart(
        px.line(
            user_history,
            x="日期",
            y="曝險比率",
            title=f"{user_label} 的實質曝險比率變化",
            markers=True,
        ),
        use_container_width=True,
    )
  st.dataframe(user_history, use_container_width=True, hide_index=True)
