import base64
from datetime import date
import pandas as pd
import plotly.express as px
import requests
import streamlit as st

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
    "00631L市值(萬)",
    "其他股票市值(萬)",
    "股票市值(萬)",
    "現金水位",
    "現金水位(%)",
    "曝險比率",
]


def calc_metrics(cash: float, m_00631l: float, m_others: float) -> dict:
  stock_mv = m_00631l + m_others
  total_assets = cash + stock_mv
  cash_level = (cash / stock_mv) if stock_mv > 0 else 0.0
  cash_level_pct = cash_level * 100.0
  exposure_total = (m_00631l * 2.0) + m_others
  exposure_ratio = (exposure_total / total_assets) if total_assets > 0 else 0.0
  return {
      "總資產(萬)": round(float(total_assets), 2),
      "現金(萬)": round(float(cash), 2),
      "00631L市值(萬)": round(float(m_00631l), 2),
      "其他股票市值(萬)": round(float(m_others), 2),
      "股票市值(萬)": round(float(stock_mv), 2),
      "現金水位": round(float(cash_level), 3),
      "現金水位(%)": round(float(cash_level_pct), 1),
      "曝險比率": round(float(exposure_ratio), 3),
  }


def sync_df_to_github(df_all: pd.DataFrame):
  if not GITHUB_TOKEN or "您的GitHub帳號" in REPO_NAME:
    return False, "尚未設定 GITHUB_TOKEN 或 REPO_NAME，已先更新於本次網頁紀錄。"
  url = f"https://api.github.com/repos/{REPO_NAME}/contents/{CSV_FILE_PATH}"
  headers = {
      "Authorization": f"token {GITHUB_TOKEN}",
      "Accept": "application/vnd.github.v3+json",
  }
  csv_text = df_all[COLUMNS].to_csv(index=False)
  res = requests.get(url, headers=headers)
  sha = res.json().get("sha") if res.status_code == 200 else None
  payload = {
      "message": "🤖 更新資產快照歷史紀錄",
      "content": base64.b64encode(csv_text.encode("utf-8")).decode("utf-8"),
  }
  if sha:
    payload["sha"] = sha
  put_res = requests.put(url, headers=headers, json=payload)
  if put_res.status_code in (200, 201):
    return True, "✅ 已同步更新至 GitHub CSV！"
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

  rows = [
      {"日期": "2026-11-01", "使用者": "卡拉", "現金": 20.0, "00631L": 80.0, "其他": 40.0},
      {"日期": "2026-11-15", "使用者": "卡拉", "現金": 24.0, "00631L": 84.0, "其他": 40.0},
      {"日期": "2026-11-01", "使用者": "小魚", "現金": 10.0, "00631L": 30.0, "其他": 20.0},
  ]
  records = []
  for r in rows:
    m = calc_metrics(r["現金"], r["00631L"], r["其他"])
    records.append({"日期": r["日期"], "使用者": r["使用者"], **m})
  return pd.DataFrame(records, columns=COLUMNS)


if "kara_inputs" not in st.session_state:
  st.session_state.kara_inputs = {"cash": 20.0, "m_00631l": 90.0, "m_others": 55.0}
if "fish_inputs" not in st.session_state:
  st.session_state.fish_inputs = {"cash": 10.0, "m_00631l": 30.0, "m_others": 20.0}
if "history_records" not in st.session_state:
  st.session_state.history_records = load_initial_history()

page = st.sidebar.radio(
    "🌐 選擇計算器主角", ["👦 卡拉的資產計算器", "👧 小魚的資產投資計算器"]
)
user_label, input_key = (
    ("卡拉", "kara_inputs")
    if page == "👦 卡拉的資產計算器"
    else ("小魚", "fish_inputs")
)

st.title(f"{page}")
st.write("---")
st.subheader("⚡ 快速輸入現金與股票市值")

cur_in = st.session_state[input_key]
q_cash = st.number_input(
    f"{user_label} 的當前現金總額 (萬元)",
    min_value=0.0,
    value=float(cur_in["cash"]),
    step=1.0,
    key=f"in_cash_{user_label}",
)
q_00631l = st.number_input(
    "🚀 00631L 當前總市值 (萬元)",
    min_value=0.0,
    value=float(cur_in["m_00631l"]),
    step=1.0,
    key=f"in_00631l_{user_label}",
)
q_others = st.number_input(
    "📈 其他股票 當前總市值 (萬元)",
    min_value=0.0,
    value=float(cur_in["m_others"]),
    step=1.0,
    key=f"in_others_{user_label}",
)
st.session_state[input_key] = {
    "cash": q_cash,
    "m_00631l": q_00631l,
    "m_others": q_others,
}

metrics = calc_metrics(q_cash, q_00631l, q_others)
total_market_value = metrics["總資產(萬)"]
stock_mv_total = metrics["股票市值(萬)"]
cash_level = metrics["現金水位"]
cash_level_pct = metrics["現金水位(%)"]
exposure_ratio = metrics["曝險比率"]

st.write("---")
col1, col2, col3 = st.columns(3)
with col1:
  st.metric("💰 當前總資產規模", f"{total_market_value:.2f} 萬元")
with col2:
  st.metric(
      "💧 現金水位 (現金/市值)",
      f"{cash_level:.3f} ({cash_level_pct:.1f}%)",
      f"現金 {q_cash:.2f} / 市值 {stock_mv_total:.2f} 萬",
  )
with col3:
  st.metric(
      "🎯 實質曝險比率",
      f"{exposure_ratio:.3f} ({exposure_ratio*100:.1f}%)",
  )

st.write("---")
st.subheader("💾 儲存本期資產快照")
c_date, c_btn = st.columns([2, 3])
with c_date:
  record_date = st.date_input(
      "選擇紀錄日期", value=date.today(), key=f"rec_date_{user_label}"
  )
with c_btn:
  st.write("")
  st.write("")
  save_clicked = st.button(
      "💾 儲存目前資產快照",
      use_container_width=True,
      key=f"save_btn_{user_label}",
  )

if save_clicked:
  date_str = record_date.strftime("%Y-%m-%d")
  new_record = {"日期": date_str, "使用者": user_label, **metrics}
  df_hist = st.session_state.history_records.copy()
  mask_same = (df_hist["日期"] == date_str) & (df_hist["使用者"] == user_label)
  df_hist = df_hist[~mask_same]
  st.session_state.history_records = pd.concat(
      [df_hist, pd.DataFrame([new_record])], ignore_index=True
  )
  _, msg = sync_df_to_github(st.session_state.history_records)
  st.success(
      f"✅ 已儲存 {user_label} 於 {date_str} 的紀錄：總資產"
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
  st.warning("ℹ️ 提示：目前總曝險低於 1.35。")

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

  st.write("---")
  st.subheader("✏️ 編輯或刪除已儲存紀錄")
  date_options = user_history["日期"].tolist()
  selected_edit_date = st.selectbox(
      "選擇要修改或刪除的日期紀錄：",
      date_options,
      key=f"edit_sel_{user_label}",
  )
  target_row = user_history[user_history["日期"] == selected_edit_date].iloc[0]

  e_col1, e_col2, e_col3 = st.columns(3)
  with e_col1:
    edit_cash = st.number_input(
        "修改現金 (萬)",
        min_value=0.0,
        value=float(target_row["現金(萬)"]),
        step=1.0,
        key=f"edit_cash_{user_label}_{selected_edit_date}",
    )
  with e_col2:
    edit_00631l = st.number_input(
        "修改 00631L 市值 (萬)",
        min_value=0.0,
        value=float(target_row.get("00631L市值(萬)", 0.0)),
        step=1.0,
        key=f"edit_00631l_{user_label}_{selected_edit_date}",
    )
  with e_col3:
    edit_others = st.number_input(
        "修改其他股票市值 (萬)",
        min_value=0.0,
        value=float(target_row.get("其他股票市值(萬)", 0.0)),
        step=1.0,
        key=f"edit_others_{user_label}_{selected_edit_date}",
    )

  b_col1, b_col2 = st.columns(2)
  with b_col1:
    if st.button(
        "✅ 儲存修改並更新折線圖",
        use_container_width=True,
        key=f"btn_update_{user_label}",
    ):
      updated_m = calc_metrics(edit_cash, edit_00631l, edit_others)
      df_all = st.session_state.history_records.copy()
      mask = (df_all["日期"] == selected_edit_date) & (
          df_all["使用者"] == user_label
      )
      for k, v in updated_m.items():
        df_all.loc[mask, k] = v
      st.session_state.history_records = df_all
      _, msg = sync_df_to_github(st.session_state.history_records)
      st.success(f"✅ 已更新 {selected_edit_date} 的紀錄，折線圖已同步刷新！")
      st.caption(msg)
      st.rerun()

  with b_col2:
    if st.button(
        "🗑️ 刪除此筆日期紀錄",
        use_container_width=True,
        key=f"btn_delete_{user_label}",
    ):
      df_all = st.session_state.history_records.copy()
      mask_keep = ~(
          (df_all["日期"] == selected_edit_date)
          & (df_all["使用者"] == user_label)
      )
      st.session_state.history_records = df_all[mask_keep].reset_index(drop=True)
      _, msg = sync_df_to_github(st.session_state.history_records)
      st.success(f"🗑️ 已刪除 {user_label} 於 {selected_edit_date} 的紀錄！")
      st.caption(msg)
      st.rerun()
else:
  st.info("目前尚無歷史紀錄，輸入數值後點擊「儲存目前資產快照」即可建立折線圖。")
