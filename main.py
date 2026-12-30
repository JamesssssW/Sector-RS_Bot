import os
import json
import time
from datetime import datetime, timezone
from urllib.parse import quote
import requests
import yfinance as yf
import pandas as pd
import numpy as np

# ==========================================
# 1. 全市場 85 檔輪動標的設定 (分四大矩陣：25 / 25 / 17 / 18 檔)
# ==========================================
CORE_SECTORS = {
    'XLK': '科技',
    'XLF': '金融',
    'XLV': '大型醫療',
    'RSPH': '等權醫療',
    'XLY': '非必需消費',
    'XLP': '必需消費',
    'XLE': '能源',
    'XLI': '工業',
    'XLU': '公用事業',
    'XLB': '原材料',
    'XLRE': '房地產',
    'XLC': '通訊服務',
    'SMH': '半導體',
    'IBB': '生技產業',
    'XBI': '等權生技',
    'IGV': '軟體應用',
    'KRE': '地區銀行',
    'XHB': '房屋建築',
    'XRT': '零售',
    'IYT': '運輸',
    'ITA': '國防航天',
    'XME': '金屬礦業',
    'KBWB': '大型銀行',
    'IYZ': '電訊通訊',
    'PEJ': '休閒娛樂'
}

SUB_THEMATIC_SECTORS = {
    'CIBR': '網絡安全',
    'DRAM': '記憶體',
    'UFO': '太空探索',
    'LYTE': '光通信',
    'WGMI': '加密挖礦',
    'ICLN': '清潔能源',
    'TAN': '太陽能',
    'BOTZ': '機械人AI',
    'SOCL': '社交媒體',
    'FINX': '金融科技',
    'IHI': '醫療器材',
    'XHE': '等權醫材',
    'SKYY': '雲端運算',
    'PAVE': '基礎設施',
    'JETS': '航空旅遊',
    'DTCR': '數據中心',
    'GRID': '智能電網',
    'QTUM': '量子計算',
    'FDN': '互聯網',
    'ESPO': '電競遊戲',
    'PPH': '大型製藥',
    'XPH': '製藥產業',
    'INDS': '物流地產',
    'BOAT': '航運海運',
    'DRIV': '電動自駕'
}

RESOURCE_SECTORS = {
    'COPX': '銅礦金屬',
    'GDX': '金礦開採',
    'SIL': '銀礦開採',
    'URA': '鈾礦核電',
    'SLX': '鋼鐵產業',
    'REMX': '稀土戰略',
    'LIT': '鋰電儲能',
    'MOO': '農業食品',
    'PHO': '水資源',
    'XOP': '油氣開採',
    'OIH': '油田服務',
    'KIE': '保險行業',
    'IAI': '券商投行',
    'IHF': '醫療服務',
    'AMLP': '能源管道',
    'WOOD': '木材林業',
    'CPER': '銅期貨'
}

GLOBAL_MACRO_SECTORS = {
    'IWM': '羅素小盤',
    'MDY': '標普中盤',
    'MAGS': '七大巨頭',
    'IWF': '大盤成長',
    'IWD': '大盤價值',
    'EEM': '新興市場',
    'KWEB': '中概互聯',
    'EWJ': '日本市場',
    'VGK': '歐洲市場',
    'GLD': '黃金現貨',
    'SLV': '白銀現貨',
    'USO': '原油期貨',
    'DBA': '農產期貨',
    'TLT': '長期美債',
    'IEF': '中期美債',
    'LQD': '投資級債',
    'HYG': '高收益債',
    'IBIT': '比特幣'
}

SECTORS = {**CORE_SECTORS, **SUB_THEMATIC_SECTORS, **RESOURCE_SECTORS, **GLOBAL_MACRO_SECTORS}
BENCHMARK = 'SPY'
EQUAL_WEIGHT_BENCHMARK = 'RSP'
VIX_TICKER = '^VIX'
VIX3M_TICKER = '^VIX3M'
DXY_TICKER = 'DX-Y.NYB'
TNX_TICKER = '^TNX'
HISTORY_FILE = 'history.json'

tickers = list(SECTORS.keys()) + [
    BENCHMARK,
    EQUAL_WEIGHT_BENCHMARK,
    VIX_TICKER,
    VIX3M_TICKER,
    DXY_TICKER,
    TNX_TICKER
]

# TradingView 代號對照表（Yahoo 特殊宏觀代號轉成 TradingView 專屬代碼）
TV_SYMBOL_MAP = {
    '^VIX': 'TVC:VIX',
    '^VIX3M': 'CBOE:VIX3M',
    'VIX_RATIO': 'CBOE:VIX/CBOE:VIX3M',
    'DX-Y.NYB': 'TVC:DXY',
    '^TNX': 'TVC:US10Y'
}

# 如你有自訂 TradingView 儲存版面（網址 chart/XXXXXXXX/ 中間段 ID），可填入例如 "AbCdEfGh"
# 留空 "" 則預設跳去 TradingView 標準 Superchart
TV_LAYOUT_ID = ""

# ==========================================
# RS 波段輪動平衡版（方案 B）與標準化 RRG 參數
# ==========================================
RS_WEIGHT_1M = 0.25              # 21 個交易日（約 1 個月）
RS_WEIGHT_3M = 0.35              # 63 個交易日（約 3 個月）
RS_WEIGHT_6M = 0.25              # 126 個交易日（約 6 個月）
RS_WEIGHT_12M = 0.15             # 252 個交易日（約 12 個月）
RS_USE_VOL_ADJUST = False        # False = 純相對強弱（最貼合對 SPY 圖）；True = 除以 60 日波動率

RS_BREAKOUT_LOOKBACK = 5          # 突破回看視窗（交易日）
RS_STREAK_MIN_RATING = 60        # 主升突破門檻（由低於 60 升穿至 60 或以上）
RS_BREAKOUT_MIN_GAIN = 6         # 5 日內最低 RS 淨升幅門檻（防 58->59->60 微升雜訊）
RS_BREAKOUT_ONCE_ONLY = True     # True = 單次邊緣觸發（每段突破只提示 1 次，防重複洗版）
RS_BREAKOUT_INCLUDE_SPY = False  # 如想同時捕捉「剛由跑輸轉為跑贏 SPY」嘅起漲點，可改 True

# 早期啟動偵測（Early Ignition）參數
EARLY_IGNITION_MAX_RATING = 65   # 僅限尚未進入高檔區（RS < 65）嘅早期啟動標的
EARLY_IGNITION_MIN_5D_GAIN = 4   # 5 日內 RS 至少升 +4 分
EARLY_IGNITION_RVOL_MIN = 1.05   # 5D/20D 相對成交量確認門檻（若標的無量能數據則略過濾網）
RS_LINE_NEW_HIGH_WINDOW = 20     # 板塊/SPY 相對強弱線創新高視窗（交易日）
MANSFIELD_MA_WINDOW = 50         # Mansfield RS 基準均線視窗（交易日）

# 僅作市場溫度計、排除出 Top 5 股票強勢榜嘅宏觀／非股票資產
THERMOMETER_ONLY_TICKERS = {
    'TLT', 'IEF', 'LQD', 'HYG',
    'GLD', 'SLV', 'CPER', 'USO', 'DBA',
    'IBIT'
}

RRG_RATIO_FAST = 10              # RS-Ratio 短週期 EMA
RRG_RATIO_SLOW = 40              # RS-Ratio 長週期 EMA
RRG_MOM_FAST = 5                 # RS-Momentum 短週期 EMA
RRG_MOM_SLOW = 15                # RS-Momentum 長週期 EMA
RRG_STD_WINDOW = 60              # 100 軸錨定標準化滾動波動率視窗（交易日）
RRG_DEADBAND_SIGMA = 0.35        # 100 軸防假轉倉遲滯緩衝區（單位：σ，建議 0.30 至 0.50）

# 象限中文顯示對照（history.json 底層維持英文不變，無縫相容）
QUADRANT_ZH = {
    "Leading": "領先",
    "Improving": "改善",
    "Weakening": "轉弱",
    "Lagging": "落後"
}


def get_session_label():
    """讀取工作流程傳入嘅執行時段標籤（例如：美股開市／美股午盤／收市定稿／17:50 覆盤）"""
    return os.environ.get("SESSION_LABEL", "").strip()


# ==========================================
# 共用工具：TradingView 原價／對SPY 雙超連結與安全按行截斷
# ==========================================
def tv_link(ticker, label=None, bold=True):
    """生成 Discord 可點擊嘅 TradingView K 線圖超連結（英文代號專用）"""
    tv_sym = TV_SYMBOL_MAP.get(ticker, ticker)
    encoded_sym = quote(tv_sym, safe="")
    base = (
        f"https://www.tradingview.com/chart/{TV_LAYOUT_ID}/?symbol={encoded_sym}"
        if TV_LAYOUT_ID
        else f"https://www.tradingview.com/chart/?symbol={encoded_sym}"
    )
    text = label if label is not None else ticker
    display = f"**{text}**" if bold else text
    return f"[{display}]({base})"


def tv_rs_link(ticker, bench=BENCHMARK, label=None, bold=False):
    """生成 TradingView「板塊/SPY」相對強弱走勢圖超連結（中文板塊名專用）"""
    tv_sym = TV_SYMBOL_MAP.get(ticker, ticker)
    tv_bench = TV_SYMBOL_MAP.get(bench, bench)
    encoded_pair = quote(f"{tv_sym}/{tv_bench}", safe="")
    base = (
        f"https://www.tradingview.com/chart/{TV_LAYOUT_ID}/?symbol={encoded_pair}"
        if TV_LAYOUT_ID
        else f"https://www.tradingview.com/chart/?symbol={encoded_pair}"
    )
    text = label if label is not None else f"{ticker}/{bench}"
    display = f"**{text}**" if bold else text
    return f"[{display}]({base})"


def safe_truncate_lines(text, max_len=4050):
    """按完整行截斷超長 Embed，防止喺 Markdown 超連結中間斷開導致亂碼"""
    if len(text) <= max_len:
        return text
    suffix = "\n-# ...(內容過長已截斷)"
    limit = max_len - len(suffix)
    kept = []
    curr_len = 0
    for line in text.splitlines():
        add_len = len(line) + (1 if kept else 0)
        if curr_len + add_len > limit:
            break
        kept.append(line)
        curr_len += add_len
    return "\n".join(kept) + suffix


def pack_cards_into_embed(cards, max_desc=4000, max_field=1000):
    """將卡片清單裝入單張 Embed：超過 description 上限嘅卡片自動無縫續入同卡隱藏標題 field，維持 5 張 Embed 唔截斷"""
    if not cards:
        return "", []

    joined = "\n".join(cards)
    if len(joined) <= max_desc:
        return joined, []

    desc_cards = []
    desc_len = 0
    overflow_idx = len(cards)
    for idx, card in enumerate(cards):
        add_len = len(card) + (1 if desc_cards else 0)
        if desc_cards and desc_len + add_len > max_desc:
            overflow_idx = idx
            break
        desc_cards.append(card)
        desc_len += add_len

    desc_text = safe_truncate_lines("\n".join(desc_cards), max_len=max_desc)

    extra_fields = []
    curr_chunk = []
    curr_len = 0
    expanded_cards = []
    for card in cards[overflow_idx:]:
        if len(card) > max_field:
            # 區塊本身超過單個 field 上限時，改按完整行拆分續入下一個隱藏 field
            for line in card.splitlines():
                expanded_cards.append(
                    safe_truncate_lines(line, max_len=max_field) if len(line) > max_field else line
                )
        else:
            expanded_cards.append(card)

    for safe_card in expanded_cards:
        add_len = len(safe_card) + (1 if curr_chunk else 0)
        if curr_chunk and curr_len + add_len > max_field:
            extra_fields.append({
                "name": "\u200b",
                "value": "\n".join(curr_chunk),
                "inline": False
            })
            curr_chunk = [safe_card]
            curr_len = len(safe_card)
        else:
            curr_chunk.append(safe_card)
            curr_len += add_len
    if curr_chunk:
        extra_fields.append({
            "name": "\u200b",
            "value": "\n".join(curr_chunk),
            "inline": False
        })

    return desc_text, extra_fields


def _embed_total_len(embed):
    """計算單張 Discord Embed 總字元數（title + description + fields + footer）"""
    total = len(embed.get("title", "")) + len(embed.get("description", ""))
    footer = embed.get("footer", {})
    if isinstance(footer, dict):
        total += len(footer.get("text", ""))
    for field in embed.get("fields", []):
        total += len(field.get("name", "")) + len(field.get("value", ""))
    return total


def enforce_embed_total_limit(embed, max_total=5950):
    """確保單張 Embed 總字元唔超過 Discord 6,000 上限；超標時按完整行裁減溢出隱藏 field（保留說明欄位）"""
    if _embed_total_len(embed) <= max_total:
        return embed

    fields = embed.get("fields", [])
    suffix = "\n-# ...(已達字元上限)"
    # 由後向前裁減僅用於續卡嘅隱藏標題 field（name == "\u200b"）
    for idx in range(len(fields) - 1, -1, -1):
        excess = _embed_total_len(embed) - max_total
        if excess <= 0:
            break
        if fields[idx].get("name") != "\u200b":
            continue
        val = fields[idx].get("value", "")
        target_len = len(val) - excess
        if target_len <= len(suffix) + 10:
            fields.pop(idx)
        else:
            fields[idx]["value"] = safe_truncate_lines(val, max_len=target_len)

    # 若仍超標，作為最後防線按完整行截斷 description
    excess = _embed_total_len(embed) - max_total
    if excess > 0 and embed.get("description"):
        target_desc = max(len(embed["description"]) - excess, len(suffix) + 20)
        embed["description"] = safe_truncate_lines(embed["description"], max_len=target_desc)

    return embed


# ==========================================
# 2. 歷史紀錄處理 (按美股交易日期去重，保留最近 30 個交易日)
# ==========================================
def load_previous_history():
    """讀取歷史紀錄並自動相容舊版格式，統一為 records 結構"""
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)

            normalized = {}
            for k, v in data.items():
                if isinstance(v, int):
                    normalized[k] = {
                        "records": [{"date": "legacy_0", "rank": v, "quadrant": None}],
                        "rank": v,
                        "quadrant": None
                    }
                elif isinstance(v, dict) and "records" in v:
                    normalized[k] = v
                elif isinstance(v, dict) and "ranks" in v:
                    ranks = v.get("ranks", [])
                    quads = v.get("quadrants", [None] * len(ranks))
                    records = [
                        {"date": f"legacy_{i}", "rank": r, "quadrant": q}
                        for i, (r, q) in enumerate(zip(ranks, quads))
                    ]
                    normalized[k] = {
                        "records": records[-30:],
                        "rank": v.get("rank", ranks[-1] if ranks else None),
                        "quadrant": v.get("quadrant", quads[-1] if quads else None)
                    }
            return normalized
        except Exception as e:
            print(f"讀取歷史紀錄失敗：{e}")
    return {}


def save_current_history(df_result, trade_date):
    """按美股交易日期寫入或覆蓋當日紀錄，嚴格保留最近 30 個交易日；漏抓標的保留原有紀錄"""
    prev_data = load_previous_history()
    history_data = dict(prev_data)

    for idx, row in df_result.iterrows():
        ticker = row['ticker']
        curr_rank = int(idx + 1)
        curr_quad = row['quadrant']

        item_hist = prev_data.get(ticker, {})
        records = list(item_hist.get('records', []))

        new_entry = {
            "date": trade_date,
            "rank": curr_rank,
            "quadrant": curr_quad
        }

        if records and records[-1].get('date') == trade_date:
            records[-1] = new_entry
        else:
            records = [r for r in records if r.get('date') != trade_date]
            records.append(new_entry)

        records = records[-30:]

        history_data[ticker] = {
            "records": records,
            "rank": curr_rank,
            "quadrant": curr_quad
        }

    with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
        json.dump(history_data, f, ensure_ascii=False, indent=2)


# ==========================================
# 3. EMA 標準化 RRG、波段平衡 RS、起漲突破偵測與宏觀儀表板
# ==========================================
def get_group_name(ticker):
    if ticker in CORE_SECTORS:
        return 'core'
    elif ticker in SUB_THEMATIC_SECTORS:
        return 'sub_thematic'
    elif ticker in RESOURCE_SECTORS:
        return 'resource'
    return 'global_macro'


def get_quadrant_emoji(quad):
    mapping = {
        "Leading": "🟢",
        "Improving": "🔵",
        "Weakening": "🟡",
        "Lagging": "🔴"
    }
    return mapping.get(quad, "⚪")


def calc_ema_standardized_rrg(price_series, bench_series):
    """
    計算 EMA 驅動 + 100 軸錨定波幅標準化嘅 RS-Ratio 與 RS-Momentum，以及近 5 日變化量
    回傳：(ratio_z, mom_z, ratio_z_delta5, mom_z_delta5)，單位為相對 100 基準軸嘅標準差倍數 (σ)
    """
    aligned = pd.concat(
        [price_series.rename('asset'), bench_series.rename('bench')],
        axis=1,
        join='inner'
    ).dropna()
    aligned = aligned[(aligned['asset'] > 0) & (aligned['bench'] > 0)]

    if len(aligned) < 20:
        return 0.0, 0.0, 0.0, 0.0

    rel = aligned['asset'] / aligned['bench']
    ema_short = rel.ewm(span=RRG_RATIO_FAST, adjust=False).mean()
    ema_long = rel.ewm(span=RRG_RATIO_SLOW, adjust=False).mean()
    raw_ratio = 100.0 * (ema_short / ema_long)

    mom_short = raw_ratio.ewm(span=RRG_MOM_FAST, adjust=False).mean()
    mom_long = raw_ratio.ewm(span=RRG_MOM_SLOW, adjust=False).mean()
    raw_mom = 100.0 * (mom_short / mom_long)

    ratio_std = raw_ratio.rolling(window=RRG_STD_WINDOW, min_periods=20).std().fillna(1.0).clip(lower=0.30)
    mom_std = raw_mom.rolling(window=RRG_STD_WINDOW, min_periods=20).std().fillna(0.50).clip(lower=0.15)

    ratio_z_series = (raw_ratio - 100.0) / ratio_std
    mom_z_series = (raw_mom - 100.0) / mom_std

    latest_ratio_z = float(ratio_z_series.iloc[-1]) if pd.notna(ratio_z_series.iloc[-1]) else 0.0
    latest_mom_z = float(mom_z_series.iloc[-1]) if pd.notna(mom_z_series.iloc[-1]) else 0.0

    if len(ratio_z_series) >= 6 and pd.notna(ratio_z_series.iloc[-6]):
        ratio_z_delta5 = latest_ratio_z - float(ratio_z_series.iloc[-6])
    else:
        ratio_z_delta5 = 0.0

    if len(mom_z_series) >= 6 and pd.notna(mom_z_series.iloc[-6]):
        mom_z_delta5 = latest_mom_z - float(mom_z_series.iloc[-6])
    else:
        mom_z_delta5 = 0.0

    return latest_ratio_z, latest_mom_z, ratio_z_delta5, mom_z_delta5


def get_rrg_direction_arrow(ratio_z_delta5, mom_z_delta5):
    """根據近 5 日 RRG 雙軸移動方向回傳方向箭咀"""
    if ratio_z_delta5 > 0.10 and mom_z_delta5 > 0.10:
        return "↗️"
    if ratio_z_delta5 < -0.10 and mom_z_delta5 < -0.10:
        return "↘️"
    if mom_z_delta5 > 0.15:
        return "⬆️"
    if mom_z_delta5 < -0.15:
        return "⬇️"
    return ""


def resolve_quadrant_with_deadband(ratio_z, mom_z, prev_quad=None, deadband=RRG_DEADBAND_SIGMA):
    """雙軸遲滯防假轉倉緩衝區判定：±deadband 區間內延用上一交易日方向"""
    raw_ratio_pos = ratio_z >= 0.0
    raw_mom_pos = mom_z >= 0.0

    if prev_quad in ("Leading", "Improving", "Weakening", "Lagging"):
        prev_ratio_pos = prev_quad in ("Leading", "Weakening")
        prev_mom_pos = prev_quad in ("Leading", "Improving")

        if ratio_z >= deadband:
            final_ratio_pos = True
        elif ratio_z <= -deadband:
            final_ratio_pos = False
        else:
            final_ratio_pos = prev_ratio_pos

        if mom_z >= deadband:
            final_mom_pos = True
        elif mom_z <= -deadband:
            final_mom_pos = False
        else:
            final_mom_pos = prev_mom_pos
    else:
        final_ratio_pos = raw_ratio_pos
        final_mom_pos = raw_mom_pos

    def _map_quad(r_pos, m_pos):
        if r_pos and m_pos:
            return "Leading", "🟢"
        elif not r_pos and m_pos:
            return "Improving", "🔵"
        elif r_pos and not m_pos:
            return "Weakening", "🟡"
        return "Lagging", "🔴"

    raw_quad, _ = _map_quad(raw_ratio_pos, raw_mom_pos)
    final_quad, final_emoji = _map_quad(final_ratio_pos, final_mom_pos)
    held_by_deadband = (raw_quad != final_quad)
    return final_quad, final_emoji, held_by_deadband


def calc_virtual_rs_rating(score, ref_scores):
    """將基準標的 (SPY 或 RSP) 嘅原始 RS 分數映射至全市場板塊嘅 1–99 百分位評分"""
    n = len(ref_scores)
    if n <= 1:
        return 99 if score >= 0 else 1
    below = int((ref_scores < score).sum())
    equal = int((ref_scores == score).sum())
    virtual_rank = below + (equal * 0.5) + 0.5
    rating = int(round(1 + (virtual_rank - 1) / (n - 1) * 98))
    return max(1, min(99, rating))


def _is_breakout_at(r_vals, s_vals, idx):
    """檢查第 idx 日是否符合：N 日內曾低於門檻、今日剛站上門檻、淨升幅達標且未轉弱"""
    if idx < RS_BREAKOUT_LOOKBACK:
        return False

    start_idx = idx - RS_BREAKOUT_LOOKBACK
    curr_r = int(r_vals[idx])
    prev_r = int(r_vals[idx - 1])
    start_r = int(r_vals[start_idx])
    curr_s = float(s_vals[idx])
    start_s = float(s_vals[start_idx])

    if curr_r < prev_r or curr_s <= start_s:
        return False
    if (curr_r - start_r) < RS_BREAKOUT_MIN_GAIN:
        return False

    min_prev_r = int(min(r_vals[start_idx:idx]))
    crossed_min = (curr_r >= RS_STREAK_MIN_RATING) and (min_prev_r < RS_STREAK_MIN_RATING)
    if not RS_BREAKOUT_INCLUDE_SPY:
        return crossed_min

    min_prev_s = float(min(s_vals[start_idx:idx]))
    crossed_spy = (curr_s > 0.0) and (min_prev_s <= 0.0)
    return crossed_min or crossed_spy


def detect_rs_breakout(rating_vals, score_vals):
    """單次邊緣觸發：今日符合主升突破，且昨日尚未觸發（防重複洗版）"""
    n = len(rating_vals)
    if n <= RS_BREAKOUT_LOOKBACK:
        return False
    today_ok = _is_breakout_at(rating_vals, score_vals, n - 1)
    if not today_ok:
        return False
    if RS_BREAKOUT_ONCE_ONLY and n > RS_BREAKOUT_LOOKBACK + 1:
        yesterday_ok = _is_breakout_at(rating_vals, score_vals, n - 2)
        return not yesterday_ok
    return True


def detect_early_ignition(
    price_series,
    bench_series,
    rating_vals,
    quadrant,
    mom_z,
    ratio_z_delta5,
    mom_z_delta5,
    rvol_5_20,
    is_rs_breakout,
):
    """
    早期啟動偵測（Early Ignition）：
    捕捉尚未進入高檔區（RS < EARLY_IGNITION_MAX_RATING）、但已出現 RS 線創新高或
    Mansfield RS 由負翻正，且 RRG 改善／領先、動能向上並獲量能確認（若有）嘅早期標的。
    回傳：(is_ignition: bool, reason: str)
    """
    if is_rs_breakout:
        return False, ""
    if len(rating_vals) < 6:
        return False, ""

    curr_rating = int(rating_vals[-1])
    if curr_rating >= EARLY_IGNITION_MAX_RATING:
        return False, ""

    rs_5d_delta = curr_rating - int(rating_vals[-6])
    if rs_5d_delta < EARLY_IGNITION_MIN_5D_GAIN or curr_rating < int(rating_vals[-2]):
        return False, ""

    if quadrant not in ("Improving", "Leading"):
        return False, ""
    if mom_z <= 0.0 or (mom_z_delta5 <= 0.0 and ratio_z_delta5 <= 0.0):
        return False, ""

    aligned = pd.concat(
        [price_series.rename('asset'), bench_series.rename('bench')],
        axis=1,
        join='inner'
    ).dropna()
    aligned = aligned[(aligned['asset'] > 0) & (aligned['bench'] > 0)]
    if aligned.empty:
        return False, ""

    rel = aligned['asset'] / aligned['bench']

    rs_line_new_high = (
        len(rel) >= RS_LINE_NEW_HIGH_WINDOW
        and float(rel.iloc[-1]) >= float(rel.tail(RS_LINE_NEW_HIGH_WINDOW).max()) * 0.998
        and float(rel.iloc[-1]) > float(rel.iloc[-6])
    )

    mansfield_cross = False
    if len(rel) >= MANSFIELD_MA_WINDOW + 5:
        rel_ma = rel.rolling(MANSFIELD_MA_WINDOW).mean()
        mansfield = (rel / rel_ma - 1.0) * 100.0
        recent_prev = mansfield.tail(6).iloc[:-1].dropna()
        if pd.notna(mansfield.iloc[-1]) and not recent_prev.empty:
            mansfield_cross = (float(mansfield.iloc[-1]) > 0.0) and (float(recent_prev.min()) <= 0.0)

    if not (rs_line_new_high or mansfield_cross):
        return False, ""

    if rvol_5_20 is not None and rvol_5_20 < EARLY_IGNITION_RVOL_MIN:
        return False, ""

    if rs_line_new_high and mansfield_cross:
        reason = "RS新高+Mansfield翻正"
    elif rs_line_new_high:
        reason = f"RS線{RS_LINE_NEW_HIGH_WINDOW}日新高"
    else:
        reason = "Mansfield翻正"
    return True, reason


def build_vix_metrics(raw_vix_series, raw_vix3m_series=None):
    """獨立計算 VIX 讀數、20D 均線，以及 VIX / VIX3M 期限結構（附 TradingView 連結）"""
    vix_tag = tv_link(VIX_TICKER, label="VIX")
    ratio_tag = tv_link("VIX_RATIO", label="VIX/VIX3M")

    if raw_vix_series is None or raw_vix_series.empty:
        return f"⚪ {vix_tag} 暫未能取得數據\n⚪ {ratio_tag} 暫未能取得數據", None

    vix_latest = float(raw_vix_series.iloc[-1])
    if len(raw_vix_series) >= 2:
        vix_prev = float(raw_vix_series.iloc[-2])
        vix_chg_pct = ((vix_latest - vix_prev) / vix_prev * 100.0) if vix_prev > 0 else 0.0
    else:
        vix_chg_pct = 0.0

    vix_sma20 = (
        float(raw_vix_series.rolling(window=20).mean().iloc[-1])
        if len(raw_vix_series) >= 20
        else vix_latest
    )

    if vix_latest < 15:
        vix_emoji, vix_status = "🟢", "低波平靜"
    elif vix_latest < 20:
        vix_emoji, vix_status = "🟡", "正常波幅"
    elif vix_latest < 30:
        vix_emoji, vix_status = "🟠", "警戒升溫"
    else:
        vix_emoji, vix_status = "🔴", "極度恐慌⚠️"

    vix_trend = "高於均線" if vix_latest > vix_sma20 else "低於均線"
    vix_block = (
        f"{vix_emoji} {vix_tag} `{vix_latest:.2f}` (`{vix_chg_pct:+.1f}%`) · {vix_status}\n"
        f"-#  20D均 {vix_sma20:.2f} ({vix_trend})"
    )

    term_ratio = None
    vix3m_latest = None
    term_emoji = "⚪"
    term_title = "數據缺失"
    term_note = "暫未能取得 VIX3M"
    term_block = f"⚪ {ratio_tag} 暫未能取得數據"

    if raw_vix3m_series is not None and not raw_vix3m_series.empty:
        aligned = pd.concat(
            [raw_vix_series.rename('vix'), raw_vix3m_series.rename('vix3m')],
            axis=1,
            join='inner'
        ).dropna()
        aligned = aligned[aligned['vix3m'] > 0]

        if not aligned.empty:
            ratio_series = aligned['vix'] / aligned['vix3m']
            term_ratio = float(ratio_series.iloc[-1])
            ratio_prev = float(ratio_series.iloc[-2]) if len(ratio_series) >= 2 else term_ratio
            ratio_5d_max = float(ratio_series.tail(5).max())
            vix3m_latest = float(aligned['vix3m'].iloc[-1])

            if term_ratio >= 1.15:
                term_emoji = "🔴"
                if term_ratio < ratio_prev:
                    term_title, term_note = "極端倒掛回落⚡", "恐慌高潮／留意見底"
                else:
                    term_title, term_note = "極端倒掛⚠️", "投降拋售中，勿急接刀"
            elif term_ratio >= 1.00:
                term_emoji = "🟠"
                if ratio_5d_max >= 1.10 and term_ratio < ratio_prev:
                    term_title, term_note = "倒掛收斂回落⚡", "短線築底觀察"
                else:
                    term_title, term_note = "期限倒掛", "短線恐慌升溫"
            elif term_ratio >= 0.92:
                if ratio_5d_max >= 1.02 and term_ratio < ratio_prev:
                    term_emoji = "🟢"
                    term_title, term_note = "重返正價差⚡", "短線見底確認"
                else:
                    term_emoji = "🟡"
                    term_title, term_note = "結構趨平", "避險需求上升"
            else:
                term_emoji = "🟢"
                if ratio_5d_max >= 1.02:
                    term_title, term_note = "恐慌出清⚡", "重返正價差／見底確認"
                else:
                    term_title, term_note = "正價差 Contango", "結構健康"

            term_block = (
                f"{term_emoji} {ratio_tag} `{term_ratio:.2f}` · {term_title}\n"
                f"-#  VIX3M {vix3m_latest:.2f} · {term_note}"
            )

    vix_info = {
        "latest": vix_latest,
        "chg_pct": vix_chg_pct,
        "sma20": vix_sma20,
        "emoji": vix_emoji,
        "status": vix_status,
        "vix3m": vix3m_latest,
        "term_ratio": term_ratio,
        "term_emoji": term_emoji,
        "term_title": term_title,
        "term_note": term_note
    }
    return f"{vix_block}\n{term_block}", vix_info


def build_dxy_tnx_metrics(raw_dxy_series, raw_tnx_series):
    """獨立計算美元指數 (DXY) 與 10 年期美債息 (US10Y)（附 TradingView 連結）"""
    dxy_tag = tv_link(DXY_TICKER, label="DXY 美元")
    tnx_tag = tv_link(TNX_TICKER, label="US10Y 債息")

    if raw_dxy_series is None or raw_dxy_series.empty:
        dxy_block = f"⚪ {dxy_tag} 暫未能取得數據"
    else:
        dxy_latest = float(raw_dxy_series.iloc[-1])
        if len(raw_dxy_series) >= 2:
            dxy_prev = float(raw_dxy_series.iloc[-2])
            dxy_chg_pct = ((dxy_latest - dxy_prev) / dxy_prev * 100.0) if dxy_prev > 0 else 0.0
        else:
            dxy_chg_pct = 0.0

        dxy_sma20 = (
            float(raw_dxy_series.rolling(window=20).mean().iloc[-1])
            if len(raw_dxy_series) >= 20
            else dxy_latest
        )
        dxy_sma50 = (
            float(raw_dxy_series.rolling(window=50).mean().iloc[-1])
            if len(raw_dxy_series) >= 50
            else dxy_sma20
        )

        if dxy_latest > dxy_sma20 and dxy_latest > dxy_sma50:
            dxy_emoji, dxy_status, dxy_pos = "🟠", "偏強上行", "高於雙均線"
        elif dxy_latest < dxy_sma20 and dxy_latest < dxy_sma50:
            dxy_emoji, dxy_status, dxy_pos = "🟢", "偏軟回落", "低於雙均線"
        else:
            dxy_emoji, dxy_status, dxy_pos = "🟡", "區間震盪", "均線之間"

        dxy_block = (
            f"{dxy_emoji} {dxy_tag} `{dxy_latest:.2f}` (`{dxy_chg_pct:+.2f}%`) · {dxy_status}\n"
            f"-#  20D均 {dxy_sma20:.2f} · 50D均 {dxy_sma50:.2f} ({dxy_pos})"
        )

    if raw_tnx_series is None or raw_tnx_series.empty:
        tnx_block = f"⚪ {tnx_tag} 暫未能取得數據"
    else:
        tnx_s = raw_tnx_series.copy()
        if float(tnx_s.iloc[-1]) > 20.0:
            tnx_s = tnx_s / 10.0

        tnx_latest = float(tnx_s.iloc[-1])
        tnx_chg_bp = (tnx_latest - float(tnx_s.iloc[-2])) * 100.0 if len(tnx_s) >= 2 else 0.0
        tnx_5d_bp = (tnx_latest - float(tnx_s.iloc[-6])) * 100.0 if len(tnx_s) >= 6 else 0.0
        tnx_sma20 = (
            float(tnx_s.rolling(window=20).mean().iloc[-1])
            if len(tnx_s) >= 20
            else tnx_latest
        )

        if tnx_latest > tnx_sma20 and tnx_5d_bp >= 15.0:
            tnx_emoji, tnx_status = "🔴", "急升壓估值⚠️"
        elif tnx_latest > tnx_sma20:
            tnx_emoji, tnx_status = "🟠", "偏強上行"
        elif tnx_latest < tnx_sma20 and tnx_5d_bp <= -15.0:
            tnx_emoji, tnx_status = "🟢", "顯著回落（估值鬆綁）"
        elif tnx_latest < tnx_sma20:
            tnx_emoji, tnx_status = "🟢", "偏軟回落"
        else:
            tnx_emoji, tnx_status = "🟡", "持平震盪"

        tnx_trend = "高於20D均" if tnx_latest > tnx_sma20 else "低於20D均"
        tnx_block = (
            f"{tnx_emoji} {tnx_tag} `{tnx_latest:.2f}%` (`{tnx_chg_bp:+.1f}bp`) · {tnx_status}\n"
            f"-#  20D均 {tnx_sma20:.2f}% · 5D {tnx_5d_bp:+.0f}bp ({tnx_trend})"
        )

    return f"{dxy_block}\n{tnx_block}"


def build_risk_barometer(data):
    """計算機構級風險溫度計：HYG/IEF（信用利差）與 XLY/XLP（風險偏好）對比 EMA21/SMA50"""
    pairs = [
        ("HYG", "IEF", "HYG/IEF 信用", "信用健康", "信用收緊⚠️"),
        ("XLY", "XLP", "XLY/XLP 風險偏好", "風險偏好升溫", "避險防禦"),
    ]
    lines = []
    for num, den, label, bull_text, bear_text in pairs:
        tag = tv_rs_link(num, bench=den, label=label, bold=True)
        if num not in data.columns or den not in data.columns:
            lines.append(f"⚪ {tag} 暫未能取得數據")
            continue

        pair_df = pd.concat(
            [data[num].rename("num"), data[den].rename("den")],
            axis=1,
            join="inner"
        ).dropna()
        pair_df = pair_df[(pair_df["num"] > 0) & (pair_df["den"] > 0)]
        if len(pair_df) < 21:
            lines.append(f"⚪ {tag} 數據不足")
            continue

        ratio_s = pair_df["num"] / pair_df["den"]
        latest = float(ratio_s.iloc[-1])
        ema21 = float(ratio_s.ewm(span=21, adjust=False).mean().iloc[-1])
        sma50 = float(ratio_s.rolling(window=50).mean().iloc[-1]) if len(ratio_s) >= 50 else ema21
        chg_5d = ((latest / float(ratio_s.iloc[-6])) - 1.0) * 100.0 if len(ratio_s) >= 6 and float(ratio_s.iloc[-6]) > 0 else 0.0

        if latest >= ema21 and latest >= sma50:
            emoji, status = "🟢", bull_text
        elif latest < ema21 and latest < sma50:
            emoji, status = "🔴", bear_text
        else:
            emoji, status = "🟡", "中性震盪"

        lines.append(f"{emoji} {tag} `{chg_5d:+.2f}%` (5D) · {status}")
    return "\n".join(lines)


def _extract_field_series(raw_df, ticker, field='Close'):
    """安全抽出單一標的嘅指定欄位序列（相容 yfinance 單／多層欄位格式）"""
    if raw_df is None or raw_df.empty:
        return pd.Series(dtype=float)
    if isinstance(raw_df.columns, pd.MultiIndex):
        if field not in raw_df.columns.get_level_values(0):
            return pd.Series(dtype=float)
        part = raw_df[field]
        if isinstance(part, pd.Series):
            s = part
        elif ticker in part.columns:
            s = part[ticker]
        elif part.shape[1] >= 1:
            s = part.iloc[:, 0]
        else:
            return pd.Series(dtype=float)
    elif field in raw_df.columns:
        part = raw_df[field]
        s = part.iloc[:, 0] if isinstance(part, pd.DataFrame) else part
    elif field == 'Close' and ticker in raw_df.columns:
        s = raw_df[ticker]
    else:
        return pd.Series(dtype=float)
    return s.dropna()


def _extract_close_series(raw_df, ticker):
    """相容舊介面：安全抽出單一標的嘅 Close 序列"""
    return _extract_field_series(raw_df, ticker, field='Close')


def download_market_data_with_retry(ticker_list, period='2y', max_retries=2):
    """批量下載 Close 與 Volume 數據；如個別標的 Close 漏抓，自動單獨重試補抓"""
    try:
        # 改用 2 年數據，確保 12 個月 (252 日) 回報率加近 15 日 RS 歷史軌跡完整無 NaN
        raw = yf.download(ticker_list, period=period, progress=False, auto_adjust=True)
        if raw is None or raw.empty:
            close_df = pd.DataFrame()
            volume_df = pd.DataFrame()
        elif isinstance(raw.columns, pd.MultiIndex):
            lvl0 = raw.columns.get_level_values(0)
            close_df = raw['Close'].copy() if 'Close' in lvl0 else pd.DataFrame()
            volume_df = raw['Volume'].copy() if 'Volume' in lvl0 else pd.DataFrame()
        elif 'Close' in raw.columns and len(ticker_list) == 1:
            s_c = _extract_field_series(raw, ticker_list[0], field='Close')
            s_v = _extract_field_series(raw, ticker_list[0], field='Volume')
            close_df = s_c.to_frame(name=ticker_list[0]) if not s_c.empty else pd.DataFrame()
            volume_df = s_v.to_frame(name=ticker_list[0]) if not s_v.empty else pd.DataFrame()
        else:
            close_df = raw.copy()
            volume_df = pd.DataFrame()
    except Exception as e:
        raise RuntimeError(f"Yahoo Finance 數據下載失敗: {e}")

    if isinstance(close_df, pd.Series):
        close_df = close_df.to_frame(name=ticker_list[0] if ticker_list else 'close')
    if isinstance(volume_df, pd.Series):
        volume_df = volume_df.to_frame(name=ticker_list[0] if ticker_list else 'volume')
    if not close_df.empty:
        close_df = close_df.dropna(axis=1, how='all')
    if not volume_df.empty:
        volume_df = volume_df.dropna(axis=1, how='all')

    # 僅根據 Close 判斷漏抓；指數類標的（^VIX、^TNX 等）無 Volume 屬正常情況
    missing = [t for t in ticker_list if t not in close_df.columns or close_df[t].dropna().empty]
    had_missing = bool(missing)

    for attempt in range(1, max_retries + 1):
        if not missing:
            break
        print(f"⚠️ 偵測到 {len(missing)} 檔漏抓標的（第 {attempt}/{max_retries} 次單獨補抓）：{', '.join(missing)}")
        time.sleep(1.5 * attempt)
        still_missing = []
        for t in missing:
            try:
                single_raw = yf.download(
                    t, period=period, progress=False, auto_adjust=True, threads=False
                )
                s_c = _extract_field_series(single_raw, t, field='Close')
                if s_c.empty:
                    still_missing.append(t)
                    continue
                if close_df.empty:
                    close_df = s_c.to_frame(name=t)
                else:
                    merged_index = close_df.index.union(s_c.index).sort_values()
                    close_df = close_df.reindex(merged_index)
                    close_df[t] = s_c.reindex(merged_index)

                s_v = _extract_field_series(single_raw, t, field='Volume')
                if not s_v.empty:
                    if volume_df.empty:
                        volume_df = s_v.to_frame(name=t)
                    else:
                        v_index = volume_df.index.union(s_v.index).sort_values()
                        volume_df = volume_df.reindex(v_index)
                        volume_df[t] = s_v.reindex(v_index)

                print(f"✅ 補抓成功：{t}（{len(s_c)} 筆）")
            except Exception as e:
                print(f"⚠️ 補抓 {t} 失敗：{e}")
                still_missing.append(t)
            time.sleep(0.3)
        missing = still_missing

    if had_missing:
        if missing:
            print(f"⚠️ 重試 {max_retries} 次後仍無法取得：{', '.join(missing)}")
        else:
            print(f"✅ 補抓完成，已齊全取得全部 {len(ticker_list)} 檔數據！")

    return close_df, volume_df


def calculate_rrg_and_rs(prev_history):
    print(f"正在下載全市場 {len(SECTORS)} 檔 ETF 及 SPY / RSP / VIX / VIX3M / DXY / US10Y 兩年數據（含成交量）...")

    data, volume_df = download_market_data_with_retry(tickers, period='2y', max_retries=2)

    if data is None or isinstance(data, pd.Series) or data.empty:
        raise ValueError("❌ 錯誤：Yahoo Finance 下載返回的數據為空，請稍後再試。")

    # 在對齊與 ffill 之前，獨立抽出非美股時段宏觀序列，確保單日變動唔被假期補值稀釋
    raw_vix_series = data[VIX_TICKER].dropna() if VIX_TICKER in data.columns else pd.Series(dtype=float)
    raw_vix3m_series = data[VIX3M_TICKER].dropna() if VIX3M_TICKER in data.columns else pd.Series(dtype=float)
    raw_dxy_series = data[DXY_TICKER].dropna() if DXY_TICKER in data.columns else pd.Series(dtype=float)
    raw_tnx_series = data[TNX_TICKER].dropna() if TNX_TICKER in data.columns else pd.Series(dtype=float)

    if BENCHMARK not in data.columns:
        raise ValueError(f"❌ 錯誤：未能取得基準 {BENCHMARK} 數據。")

    # 強制鎖死對齊 SPY 嘅美股交易日期，防止外匯非美股交易日多出一行導致 ETF 單日變動歸零
    spy_valid_dates = data[BENCHMARK].dropna().index
    data = data.reindex(spy_valid_dates).dropna(axis=1, how='all').ffill()
    # 成交量對齊交易日但唔做 ffill，保留缺失值為 NaN 以免虛增量能
    if volume_df is not None and not volume_df.empty:
        volume_df = volume_df.reindex(spy_valid_dates).dropna(axis=1, how='all')
    else:
        volume_df = pd.DataFrame(index=spy_valid_dates)

    if len(data) < 200:
        raise ValueError(f"❌ 錯誤：下載的 {BENCHMARK} 數據不足 200 筆（目前只有 {len(data)} 筆），無法計算 SMA200。")

    # 1. 美股交易日期及 SPY 混合均線大市環境 (EMA21 / SMA50 / SMA200 五態)
    spy_series = data[BENCHMARK].dropna()
    trade_date = spy_series.index[-1].strftime('%Y-%m-%d')
    spy_ema21 = float(spy_series.ewm(span=21, adjust=False).mean().iloc[-1])
    spy_sma50 = float(spy_series.rolling(window=50).mean().iloc[-1])
    spy_sma200 = float(spy_series.rolling(window=200).mean().iloc[-1])
    spy_latest = float(spy_series.iloc[-1])

    if spy_latest >= spy_ema21 and spy_latest >= spy_sma50 and spy_latest >= spy_sma200:
        spy_emoji, spy_status, regime_level, is_bull_market = "🟢", "強勢多頭", "bull", True
    elif spy_latest < spy_ema21 and spy_latest >= spy_sma50 and spy_latest >= spy_sma200:
        spy_emoji, spy_status, regime_level, is_bull_market = "🟡", "多頭回調", "pullback", True
    elif spy_latest < spy_sma50 and spy_latest >= spy_sma200:
        spy_emoji, spy_status, regime_level, is_bull_market = "🟠", "中期警戒", "caution", True
    elif spy_latest < spy_sma200 and spy_latest >= spy_ema21:
        spy_emoji, spy_status, regime_level, is_bull_market = "🔴", "空頭反彈", "bear_bounce", False
    else:
        spy_emoji, spy_status, regime_level, is_bull_market = "🔴", "空頭警戒", "bear", False

    d21 = ((spy_latest / spy_ema21) - 1.0) * 100.0 if spy_ema21 > 0 else 0.0
    d50 = ((spy_latest / spy_sma50) - 1.0) * 100.0 if spy_sma50 > 0 else 0.0
    d200 = ((spy_latest / spy_sma200) - 1.0) * 100.0 if spy_sma200 > 0 else 0.0

    # 2. 方案 B：波段輪動平衡版 RS（1M 25% + 3M 35% + 6M 25% + 12M 15%）
    daily_returns = data.pct_change(1, fill_method=None)
    ret_1m_df = data.pct_change(21, fill_method=None)
    ret_3m_df = data.pct_change(63, fill_method=None)
    ret_6m_df = data.pct_change(126, fill_method=None)
    ret_12m_df = data.pct_change(252, fill_method=None)

    vol_60d_daily_df = (daily_returns.rolling(window=60, min_periods=20).std() * 100.0).fillna(1.0).clip(lower=0.2)

    sector_cols = [t for t in SECTORS.keys() if t in data.columns]
    e1m_df = ret_1m_df[sector_cols].sub(ret_1m_df[BENCHMARK], axis=0) * 100.0
    e3m_df = ret_3m_df[sector_cols].sub(ret_3m_df[BENCHMARK], axis=0) * 100.0
    e6m_df = ret_6m_df[sector_cols].sub(ret_6m_df[BENCHMARK], axis=0) * 100.0
    e12m_df = ret_12m_df[sector_cols].sub(ret_12m_df[BENCHMARK], axis=0) * 100.0

    # 動態權重歸一化：新上市未滿 252 日嘅 ETF 自動按有效週期加權，唔會跌分或出 NaN
    w1 = e1m_df.notna().astype(float) * RS_WEIGHT_1M
    w3 = e3m_df.notna().astype(float) * RS_WEIGHT_3M
    w6 = e6m_df.notna().astype(float) * RS_WEIGHT_6M
    w12 = e12m_df.notna().astype(float) * RS_WEIGHT_12M
    w_sum = (w1 + w3 + w6 + w12).replace(0.0, np.nan)

    weighted_df = (
        (e1m_df.fillna(0.0) * w1)
        + (e3m_df.fillna(0.0) * w3)
        + (e6m_df.fillna(0.0) * w6)
        + (e12m_df.fillna(0.0) * w12)
    ) / w_sum
    weighted_df = weighted_df.fillna(0.0)

    if RS_USE_VOL_ADJUST:
        rs_score_hist_df = weighted_df / vol_60d_daily_df[sector_cols]
    else:
        rs_score_hist_df = weighted_df

    # 逐日橫向轉換為 1–99 IBD RS 評分，即時追蹤近 5 日變化、雙級啟動／突破訊號
    recent_scores = rs_score_hist_df.tail(15)
    n_cols = len(sector_cols)
    if n_cols > 1:
        asc_rank_hist = recent_scores.rank(axis=1, method='average', ascending=True)
        rs_rating_hist_df = (1 + (asc_rank_hist - 1) / (n_cols - 1) * 98).round().astype(int).clip(1, 99)
    else:
        rs_rating_hist_df = pd.DataFrame(99, index=recent_scores.index, columns=sector_cols)

    results = []
    for t, name in SECTORS.items():
        if t in sector_cols:
            rs_score = float(rs_score_hist_df[t].iloc[-1])
            rs_rating = int(rs_rating_hist_df[t].iloc[-1])

            # 計算連續上升日數、5 日 RS 變化、近 4 日軌跡及「主升突破」單次邊緣觸發
            rating_vals = rs_rating_hist_df[t].values
            score_vals = recent_scores[t].values
            is_rs_breakout = detect_rs_breakout(rating_vals, score_vals)

            rs_up_streak = 0
            for k in range(len(rating_vals) - 1, 0, -1):
                if rating_vals[k] > rating_vals[k - 1]:
                    rs_up_streak += 1
                else:
                    break

            streak_start_idx = max(0, len(rating_vals) - 1 - rs_up_streak)
            rs_streak_delta = int(rating_vals[-1] - rating_vals[streak_start_idx]) if rs_up_streak > 0 else 0
            rs_5d_delta = int(rating_vals[-1] - rating_vals[-6]) if len(rating_vals) >= 6 else 0
            rs_trail = "➔".join(f"{int(v):02d}" for v in rating_vals[-4:]) if len(rating_vals) >= 4 else ""

            close_s = data[t]
            above_sma50 = bool(close_s.iloc[-1] >= close_s.rolling(50).mean().iloc[-1]) if len(close_s) >= 50 else None

            # 5D / 20D 相對成交量（排除缺失及非正值）
            rvol_5_20 = None
            if t in volume_df.columns:
                vol_s = volume_df[t].dropna()
                vol_s = vol_s[vol_s > 0]
                if len(vol_s) >= 20:
                    avg20 = float(vol_s.tail(20).mean())
                    if avg20 > 0:
                        rvol_5_20 = float(vol_s.tail(5).mean() / avg20)

            # EMA + 100 軸錨定波幅標準化 RRG + 5 日方向箭咀 + 上一交易日遲滯防假轉倉緩衝區
            ratio_z, mom_z, ratio_z_delta5, mom_z_delta5 = calc_ema_standardized_rrg(close_s, spy_series)
            rrg_arrow = get_rrg_direction_arrow(ratio_z_delta5, mom_z_delta5)
            item_hist = prev_history.get(t, {})
            past_records = [r for r in item_hist.get('records', []) if r.get('date') != trade_date]
            prev_quad = past_records[-1].get('quadrant') if past_records else None

            quadrant, quad_emoji, held_by_deadband = resolve_quadrant_with_deadband(
                ratio_z, mom_z, prev_quad=prev_quad, deadband=RRG_DEADBAND_SIGMA
            )

            # 早期啟動偵測（RS線新高 / Mansfield RS 翻正 + 量能確認）
            is_early_ignition, ignition_reason = detect_early_ignition(
                close_s,
                spy_series,
                rating_vals,
                quadrant,
                mom_z,
                ratio_z_delta5,
                mom_z_delta5,
                rvol_5_20,
                is_rs_breakout,
            )

            results.append({
                'ticker': t,
                'name': name,
                'group': get_group_name(t),
                'rs_score': rs_score,
                'rs_rating': rs_rating,
                'rs_up_streak': rs_up_streak,
                'rs_streak_delta': rs_streak_delta,
                'rs_5d_delta': rs_5d_delta,
                'rs_trail': rs_trail,
                'is_rs_breakout': is_rs_breakout,
                'is_early_ignition': is_early_ignition,
                'ignition_reason': ignition_reason,
                'rvol_5_20': rvol_5_20,
                'above_sma50': above_sma50,
                'ratio_z': ratio_z,
                'mom_z': mom_z,
                'rrg_arrow': rrg_arrow,
                'quadrant': quadrant,
                'quad_emoji': quad_emoji,
                'held_by_deadband': held_by_deadband
            })

    df_rs = pd.DataFrame(results)
    df_rs = df_rs.sort_values(by='rs_score', ascending=False).reset_index(drop=True)

    # 3. 組合手機版頂部 SPY / RSP / VIX / VIX3M / DXY / US10Y / 風險溫度計 宏觀儀表板
    n = len(df_rs)
    beat_count = int((df_rs['rs_score'] > 0).sum())
    if beat_count == n:
        spy_rs_display = "RS <01"
    elif beat_count == 0:
        spy_rs_display = "RS >99"
    else:
        spy_rs_display = f"RS {calc_virtual_rs_rating(0.0, df_rs['rs_score']):02d}"

    spy_tag = tv_link(BENCHMARK)
    spy_line = (
        f"{spy_emoji} {spy_tag} `{spy_rs_display}` · {spy_status}\n"
        f"-#  EMA21 {d21:+.1f}% · SMA50 {d50:+.1f}% · SMA200 {d200:+.1f}%"
    )

    rsp_info = None
    rsp_tag = tv_link(EQUAL_WEIGHT_BENCHMARK)
    if EQUAL_WEIGHT_BENCHMARK in data.columns:
        rsp_series = data[EQUAL_WEIGHT_BENCHMARK].dropna()
        rsp_latest = float(rsp_series.iloc[-1])
        if len(rsp_series) >= 200:
            rsp_sma200 = float(rsp_series.rolling(window=200).mean().iloc[-1])
            rsp_above_sma200 = rsp_latest >= rsp_sma200
            rsp_sma_emoji = "🟢" if rsp_above_sma200 else "🔴"
            rsp_sma_text = "企穩 SMA200" if rsp_above_sma200 else "跌破 SMA200"
        else:
            rsp_sma_emoji = "⚪"
            rsp_sma_text = "SMA200不足"

        # RSP 同步使用完全相同嘅 1M / 3M / 6M / 12M 方案 B 權重
        rsp_periods = [
            (ret_1m_df, RS_WEIGHT_1M),
            (ret_3m_df, RS_WEIGHT_3M),
            (ret_6m_df, RS_WEIGHT_6M),
            (ret_12m_df, RS_WEIGHT_12M),
        ]
        rsp_num = 0.0
        rsp_den = 0.0
        for ret_df, weight in rsp_periods:
            val_rsp = ret_df[EQUAL_WEIGHT_BENCHMARK].iloc[-1]
            val_spy = ret_df[BENCHMARK].iloc[-1]
            if pd.notna(val_rsp) and pd.notna(val_spy):
                rsp_num += float((val_rsp - val_spy) * 100.0) * weight
                rsp_den += weight

        rsp_weighted = (rsp_num / rsp_den) if rsp_den > 0 else 0.0
        if RS_USE_VOL_ADJUST:
            rsp_raw_vol = (
                float(vol_60d_daily_df[EQUAL_WEIGHT_BENCHMARK].iloc[-1])
                if EQUAL_WEIGHT_BENCHMARK in vol_60d_daily_df.columns
                and pd.notna(vol_60d_daily_df[EQUAL_WEIGHT_BENCHMARK].iloc[-1])
                else 1.0
            )
            rsp_rs_score = rsp_weighted / max(rsp_raw_vol, 0.2)
        else:
            rsp_rs_score = rsp_weighted

        rsp_rs_rating = calc_virtual_rs_rating(rsp_rs_score, df_rs['rs_score'])

        rsp_ratio_z, rsp_mom_z, _, _ = calc_ema_standardized_rrg(rsp_series, spy_series)
        rsp_quad, rsp_quad_emoji, _ = resolve_quadrant_with_deadband(
            rsp_ratio_z, rsp_mom_z, prev_quad=None, deadband=0.0
        )
        rsp_quad_zh = QUADRANT_ZH.get(rsp_quad, rsp_quad)

        if rsp_rs_score > 0:
            rsp_vs_spy = "跑贏"
        elif rsp_rs_score < 0:
            rsp_vs_spy = "跑輸"
        else:
            rsp_vs_spy = "持平"

        rsp_vs_link = tv_rs_link(EQUAL_WEIGHT_BENCHMARK, label=f"{rsp_vs_spy} SPY", bold=False)
        rsp_line = (
            f"{rsp_sma_emoji} {rsp_tag} `RS {rsp_rs_rating:02d}` · {rsp_sma_text}\n"
            f"-#  {rsp_quad_emoji}{rsp_quad_zh}({rsp_ratio_z:+.1f}σ) · {rsp_vs_link} (等權平均參考)"
        )
        rsp_info = {
            "rs_rating": rsp_rs_rating,
            "rs_score": rsp_rs_score,
            "quadrant": rsp_quad,
            "ratio_z": rsp_ratio_z,
            "vs_spy": rsp_vs_spy
        }
    else:
        rsp_line = f"⚪ {rsp_tag} 暫未能取得數據"

    vix_block, vix_info = build_vix_metrics(raw_vix_series, raw_vix3m_series)
    dxy_tnx_block = build_dxy_tnx_metrics(raw_dxy_series, raw_tnx_series)
    risk_barometer_block = build_risk_barometer(data)

    session_label = get_session_label()
    session_suffix = f"（{session_label}）" if session_label else ""
    market_regime = (
        f"### 📡 大市環境｜{trade_date}{session_suffix}\n"
        f"{spy_line}\n"
        f"{rsp_line}\n"
        f"{vix_block}\n"
        f"{dxy_tnx_block}\n"
        f"{risk_barometer_block}"
    )
    return df_rs, market_regime, trade_date, is_bull_market, rsp_info, vix_info, regime_level


# ==========================================
# 4. 手機 2 行緊湊卡片（中文名連對SPY圖）與 Discord 五張獨立 Embed 發送
# ==========================================
def format_rank_change(current_rank, prev_rank):
    if prev_rank is None:
        return "NEW"
    diff = prev_rank - current_rank
    if diff > 0:
        return f"▲{diff}"
    elif diff < 0:
        return f"▼{abs(diff)}"
    else:
        return "─"


def _format_rvol_tag(rvol):
    """若 5D/20D 相對成交量有效且達放量門檻，回傳簡短量能標記"""
    if pd.notna(rvol) and float(rvol) >= EARLY_IGNITION_RVOL_MIN:
        return f" · 量{float(rvol):.2f}x"
    return ""


def generate_mobile_cards(sub_df, prev_history, trade_date):
    """生成手機直向緊湊 2 行卡片清單：粗體代號開 K 線、中文名開對 SPY 圖；⭐轉倉／🌱啟動／🔥突破才展開額外細字"""
    cards = []
    rotations = []

    for _, row in sub_df.iterrows():
        rank = int(row['global_rank'])
        ticker = row['ticker']
        name = row['name']
        ticker_link = tv_link(ticker)
        name_rs_link = tv_rs_link(ticker, label=name, bold=False)

        item_hist = prev_history.get(ticker, {})
        all_records = item_hist.get('records', [])

        past_records = [r for r in all_records if r.get('date') != trade_date]
        past_ranks = [r['rank'] for r in past_records]
        past_quads = [r['quadrant'] for r in past_records]
        prev_rank = past_ranks[-1] if past_ranks else None
        prev_quad = past_quads[-1] if past_quads else None

        change_str = format_rank_change(rank, prev_rank)

        emoji = row['quad_emoji']
        quad = row['quadrant']
        quad_zh = QUADRANT_ZH.get(quad, quad)
        ratio_z = float(row['ratio_z'])
        mom_z = float(row['mom_z'])
        rrg_arrow = str(row.get('rrg_arrow', ''))
        held_by_deadband = bool(row['held_by_deadband'])
        rs_5d_delta = int(row.get('rs_5d_delta', 0))
        rvol = row.get('rvol_5_20', None)
        vol_part = _format_rvol_tag(rvol)

        full_ranks = past_ranks + [rank]
        full_quads = past_quads + [quad]

        ranks_5d = full_ranks[-5:]
        avg_rank_5d = sum(ranks_5d) / len(ranks_5d) if ranks_5d else rank
        rank_std = float(np.std(ranks_5d)) if len(ranks_5d) > 1 else 0.0

        leading_days = 0
        for q in reversed(full_quads):
            if q == "Leading":
                leading_days += 1
            else:
                break

        if quad == "Leading":
            if leading_days <= 2:
                quality_str = "剛轉強"
            else:
                quality_str = f"強{leading_days}天"
        elif rank_std > 3.5:
            quality_str = "波動⚠️"
        elif rank < avg_rank_5d - 1:
            quality_str = "穩升📈"
        elif rank > avg_rank_5d + 1:
            quality_str = "回落📉"
        else:
            quality_str = "橫盤"

        has_rotated = False
        prev_emoji = ""
        prev_quad_zh = ""
        if prev_quad and prev_quad != quad:
            has_rotated = True
            prev_emoji = get_quadrant_emoji(prev_quad)
            prev_quad_zh = QUADRANT_ZH.get(prev_quad, prev_quad)
            priority = 0 if quad == "Leading" else (1 if quad == "Improving" else 2)
            rotations.append((
                priority,
                rank,
                f"▸ **#{rank:02d}** {ticker_link} {name_rs_link} `RS {int(row['rs_rating']):02d}`\n"
                f"-#  {prev_emoji}{prev_quad_zh} ➔ {emoji}{quad_zh} (趨勢 {ratio_z:+.1f}σ{rrg_arrow} / 動能 {mom_z:+.1f}σ)"
            ))

        quad_tag = f"{quad_zh}🛡️" if (not has_rotated and held_by_deadband) else quad_zh
        rs_badge = f"RS {int(row['rs_rating']):02d}"
        is_streak = bool(row.get('is_rs_breakout', False))
        is_early = bool(row.get('is_early_ignition', False))
        is_thermo = ticker in THERMOMETER_ONLY_TICKERS

        # 主行尾端集中顯示特別標記（溫度計 🌡️、剛轉倉 ⭐、早期啟動 🌱、主升突破 🔥）
        tail_icons = ""
        if is_thermo:
            tail_icons += " 🌡️"
        if has_rotated:
            tail_icons += " ⭐"
        if is_early:
            tail_icons += " 🌱"
        if is_streak:
            tail_icons += " 🔥"

        sub_parts = [
            f"{quad_tag}({ratio_z:+.1f}σ{rrg_arrow})",
            quality_str,
            f"5日均{avg_rank_5d:.1f}"
        ]

        line_main = f"{emoji} **#{rank:02d}** {ticker_link} {name_rs_link} `{rs_badge}` {change_str}{tail_icons}"
        line_sub = "-# " + " · ".join(sub_parts)
        item_lines = [line_main, line_sub]

        # 條件展開 1：當日剛跨象限轉倉，寫明方向與即時動能
        if has_rotated:
            item_lines.append(
                f"-# ⭐轉倉 · {prev_emoji}{prev_quad_zh}➔{emoji}{quad_zh} · 動能{mom_z:+.1f}σ"
            )

        # 條件展開 2：當日觸發早期啟動，寫明觸發指標與量能
        if is_early:
            ignition_reason = str(row.get('ignition_reason', ''))
            item_lines.append(
                f"-# 🌱早期啟動 · {ignition_reason} · 5日{rs_5d_delta:+d}{vol_part}"
            )

        # 條件展開 3：當日剛觸發主升突破，寫明 5 日淨升幅、量能與近 4 日 RS 軌跡
        if is_streak:
            rs_trail = str(row.get('rs_trail', ''))
            trail_part = f" · 近4日 {rs_trail}" if rs_trail else ""
            item_lines.append(
                f"-# 🔥剛穿{RS_STREAK_MIN_RATING} · 5日{rs_5d_delta:+d}{vol_part}{trail_part}"
            )

        cards.append("\n".join(item_lines))

    return cards, rotations


def generate_mobile_list(sub_df, prev_history, trade_date):
    """生成合併後嘅手機直向緊湊清單字串與跨象限轉倉明細"""
    cards, rotations = generate_mobile_cards(sub_df, prev_history, trade_date)
    return "\n".join(cards), rotations


def build_early_ignition_summary(df):
    """彙整全市場早期啟動（🌱 RS 線新高／Mansfield 翻正 + 動能向上 + 量能確認）標的"""
    header = f"### 🌱 早期啟動雷達（RS<{EARLY_IGNITION_MAX_RATING}｜新高／翻正）"

    if df.empty or 'is_early_ignition' not in df.columns:
        return f"{header}\n-# 今日暫無符合條件之早期啟動標的"

    ign_df = df[df['is_early_ignition']].copy()
    if ign_df.empty:
        return f"{header}\n-# 今日暫無符合條件之早期啟動標的"

    ign_df['_is_thermo'] = ign_df['ticker'].isin(THERMOMETER_ONLY_TICKERS)
    ign_df = ign_df.sort_values(by=['_is_thermo', 'rs_5d_delta', 'global_rank'], ascending=[True, False, True])

    max_show = 5
    lines = []
    for _, row in ign_df.head(max_show).iterrows():
        quad_zh = QUADRANT_ZH.get(row['quadrant'], row['quadrant'])
        thermo_tag = " · 🌡️溫度計" if row['ticker'] in THERMOMETER_ONLY_TICKERS else ""
        vol_part = _format_rvol_tag(row.get('rvol_5_20', None))
        rrg_arrow = str(row.get('rrg_arrow', ''))
        t_link = tv_link(row['ticker'])
        n_link = tv_rs_link(row['ticker'], label=row['name'], bold=False)
        lines.append(
            f"🌱 **#{int(row['global_rank']):02d}** {t_link} {n_link} "
            f"`RS {int(row['rs_rating']):02d}` (5日 `{int(row['rs_5d_delta']):+d}`)\n"
            f"-#  {row['quad_emoji']}{quad_zh}({float(row['ratio_z']):+.1f}σ{rrg_arrow}) · {row['ignition_reason']}{vol_part}{thermo_tag}"
        )

    extra_note = (
        f"\n-# ...另外尚有 {len(ign_df) - max_show} 檔早期啟動（明細見下方 🌱 標記）"
        if len(ign_df) > max_show
        else ""
    )
    return header + "\n" + "\n".join(lines) + extra_note


def build_rs_streak_summary(df):
    """彙整全市場剛由低於門檻突破、且 5 日淨升幅達標嘅主升突破提示"""
    spy_suffix = "／轉贏SPY" if RS_BREAKOUT_INCLUDE_SPY else ""
    header = f"### 🔥 主升突破提示（{RS_BREAKOUT_LOOKBACK}日強升+{RS_BREAKOUT_MIN_GAIN}剛穿{RS_STREAK_MIN_RATING}{spy_suffix}）"

    if df.empty or 'is_rs_breakout' not in df.columns:
        return f"{header}\n-# 今日暫無板塊剛由低於 {RS_STREAK_MIN_RATING} 強勢突破"

    streak_df = df[df['is_rs_breakout']].copy()
    if streak_df.empty:
        return f"{header}\n-# 今日暫無板塊剛由低於 {RS_STREAK_MIN_RATING} 強勢突破"

    streak_df = streak_df.sort_values(by=['global_rank'], ascending=[True])

    max_show = 5
    lines = []
    for _, row in streak_df.head(max_show).iterrows():
        quad_zh = QUADRANT_ZH.get(row['quadrant'], row['quadrant'])
        thermo_tag = " · 🌡️溫度計" if row['ticker'] in THERMOMETER_ONLY_TICKERS else ""
        vol_part = _format_rvol_tag(row.get('rvol_5_20', None))
        rrg_arrow = str(row.get('rrg_arrow', ''))
        t_link = tv_link(row['ticker'])
        n_link = tv_rs_link(row['ticker'], label=row['name'], bold=False)
        lines.append(
            f"🔥 **#{int(row['global_rank']):02d}** {t_link} {n_link} "
            f"`RS {int(row['rs_rating']):02d}` (5日 `{int(row['rs_5d_delta']):+d}`)\n"
            f"-#  {row['quad_emoji']}{quad_zh}({float(row['ratio_z']):+.1f}σ{rrg_arrow}) · 近4日 {row['rs_trail']}{vol_part}{thermo_tag}"
        )

    extra_note = (
        f"\n-# ...另外尚有 {len(streak_df) - max_show} 檔剛突破（明細見下方 🔥 標記）"
        if len(streak_df) > max_show
        else ""
    )
    return header + "\n" + "\n".join(lines) + extra_note


def build_spy_benchmark_summary(df, rsp_info=None):
    """手機版 SPY / RSP 基準分界線與純股票板塊廣度（含 >50MA 比例）"""
    n = len(df)
    if n == 0:
        return ""

    equity_df = df[~df['ticker'].isin(THERMOMETER_ONLY_TICKERS)]
    eq_n = len(equity_df)
    if eq_n == 0:
        equity_df = df
        eq_n = n

    beat_df = equity_df[equity_df['rs_score'] > 0]
    beat_count = len(beat_df)
    beat_pct = (beat_count / eq_n) * 100.0

    all_beat_df = df[df['rs_score'] > 0]
    if len(all_beat_df) == n:
        spy_rs_str = "RS <01"
    elif len(all_beat_df) == 0:
        spy_rs_str = "RS >99"
    else:
        spy_rs_str = f"RS {calc_virtual_rs_rating(0.0, df['rs_score']):02d}"

    if beat_count == eq_n:
        threshold_str = "RS ≥ 01 (全數跑贏)"
    elif beat_count == 0:
        threshold_str = "無股票跑贏 ⚠️"
    else:
        min_beat_rs = int(beat_df['rs_rating'].min())
        threshold_str = f"RS ≥ {min_beat_rs:02d}"

    if beat_pct >= 60:
        breadth_tag = "廣度強勁（百花齊放）"
    elif beat_pct >= 35:
        breadth_tag = "結構分化（板塊輪動）"
    else:
        breadth_tag = "極度窄幅（權重抱團⚠️）"

    sma50_part = ""
    if 'above_sma50' in equity_df.columns:
        sma50_valid = equity_df['above_sma50'].dropna()
        if not sma50_valid.empty:
            sma50_count = int(sma50_valid.sum())
            sma50_pct = (sma50_count / len(sma50_valid)) * 100.0
            sma50_part = f" · >50MA `{sma50_pct:.0f}%`"

    spy_tag = tv_link(BENCHMARK)
    rsp_part = (
        f" · {tv_link(EQUAL_WEIGHT_BENCHMARK)} `RS {rsp_info['rs_rating']:02d}` ({rsp_info['vs_spy']})"
        if rsp_info
        else ""
    )

    shield_count = int(df['held_by_deadband'].sum()) if 'held_by_deadband' in df.columns else 0
    shield_note = f" · 🛡️緩衝鎖定 `{shield_count}` 檔" if shield_count > 0 else ""

    return (
        f"### 🎯 大市基準與廣度\n"
        f"▸ {spy_tag} `{spy_rs_str}`{rsp_part}\n"
        f"▸ **跑贏門檻** **`{threshold_str}`** · 股票廣度 `{beat_count}/{eq_n} ({beat_pct:.0f}%)`{sma50_part}\n"
        f"-#  {breadth_tag}{shield_note}"
    )


def build_top_leading_summary(df, is_bull_market, regime_level="bull"):
    """純強勢領先榜：列出 Top 5 領先股票板塊與相對趨勢強度（不含現價及配倉）"""
    all_leading = df[df['quadrant'] == 'Leading'].copy()
    equity_leading = all_leading[~all_leading['ticker'].isin(THERMOMETER_ONLY_TICKERS)].head(5).copy()
    macro_leading = all_leading[all_leading['ticker'].isin(THERMOMETER_ONLY_TICKERS)].copy()

    if not macro_leading.empty:
        macro_tags = [
            f"{tv_link(row['ticker'], bold=False)}({tv_rs_link(row['ticker'], label=row['name'], bold=False)} RS {int(row['rs_rating']):02d})"
            for _, row in macro_leading.iterrows()
        ]
        # 每行最多 3 檔溫度計，避免 10 檔同時領先時單行超過 field 1,024 字元上限
        macro_lines = [
            f"-# {'  ' if i > 0 else '🌡️ 領先宏觀溫度計：'}{' · '.join(macro_tags[i:i + 3])}"
            for i in range(0, len(macro_tags), 3)
        ]
        macro_lines[-1] += "（不列作股票強勢榜）"
        macro_note = "\n" + "\n".join(macro_lines)
    else:
        macro_note = "\n-# 🌡️ 宏觀溫度計：目前無債券／大宗商品／BTC 處於領先象限"

    header = "### 🏆 Top 5 強勢領先板塊"

    if equity_leading.empty:
        return f"{header}\n*目前暫無股票板塊處於領先象限，建議觀望為主。*{macro_note}"

    lines = []
    for _, row in equity_leading.iterrows():
        t_link = tv_link(row['ticker'])
        n_link = tv_rs_link(row['ticker'], label=row['name'], bold=False)
        rrg_arrow = str(row.get('rrg_arrow', ''))
        lines.append(
            f"🟢 **#{int(row['global_rank']):02d}** {t_link} {n_link} "
            f"`RS {int(row['rs_rating']):02d}` · 強{row['ratio_z']:+.1f}σ{rrg_arrow}"
        )

    if not is_bull_market:
        header += "\n-# ⚠️ 空頭警戒：SPY 跌破 SMA200，市場逆風建議控制倉位"
    elif regime_level == "caution":
        header += "\n-# 🟠 中期警戒：SPY 跌破 SMA50，建議收緊倉位留意風險偏好"

    return header + "\n" + "\n".join(lines) + macro_note


def build_system_legend():
    """系統圖示與指標說明（放於 Embed 5/5 獨立 field，總長低於 1,024 上限）"""
    return (
        "-# 💡 撳英文代號開 K 線｜撳中文名開「對SPY」強弱圖\n"
        "-# **【RRG 四象限與方向】**\n"
        "-# 🟢 領先 · 🔵 改善 · 🟡 轉弱 · 🔴 落後｜↗️↘️⬆️⬇️ 5日動能方向\n"
        "-# **【雙級啟動與訊號】**\n"
        f"-# 🌱 早期啟動：RS<{EARLY_IGNITION_MAX_RATING}、{RS_LINE_NEW_HIGH_WINDOW}日RS新高／Mansfield翻正＋量能\n"
        f"-# 🔥 主升突破：{RS_BREAKOUT_LOOKBACK}日強升+{RS_BREAKOUT_MIN_GAIN}剛穿 RS {RS_STREAK_MIN_RATING}（單次觸發）\n"
        f"-# ⭐ 轉倉 · 🛡️ ±{RRG_DEADBAND_SIGMA:.2f}σ 緩衝 · ⚡ VIX 見底訊號 · 🌡️ 溫度計\n"
        "-# **【核心指標】**\n"
        "-# • 大市環境：SPY `EMA21/SMA50/SMA200` 五態＋信用／風險偏好\n"
        "-# • RS 01-99：1/3/6/12月強弱｜股票廣度剔除10檔溫度計\n"
        "-# • (±σ) 趨勢強度 · 5日均 排名 · 量x 相對量(5D/20D)"
    )


def send_single_embed(webhook_url, embed, label):
    """獨立發送單張 Embed，避開 6,000 字元總上限並處理 429 限速"""
    payload = {"embeds": [embed]}
    for attempt in range(2):
        response = requests.post(webhook_url, json=payload, timeout=30)
        if response.status_code in (200, 204):
            print(f"✅ 成功發送：{label}")
            return
        elif response.status_code == 429 and attempt == 0:
            retry_after = float(response.json().get("retry_after", 2.0))
            print(f"⏳ 觸發 Discord 限速，等待 {retry_after:.1f} 秒後重試：{label}")
            time.sleep(retry_after + 0.5)
        else:
            raise RuntimeError(f"❌ [{label}] 發送失敗，狀態碼：{response.status_code}, 回應：{response.text}")


def get_discord_webhook_urls():
    """讀取 DISCORD_WEBHOOK_URL 與 DISCORD_WEBHOOK_URL_2（亦支援逗號或換行分隔並自動去重）"""
    urls = []
    for env_key in ('DISCORD_WEBHOOK_URL', 'DISCORD_WEBHOOK_URL_2'):
        raw_val = os.environ.get(env_key, '')
        for part in raw_val.replace('\n', ',').split(','):
            url = part.strip()
            if url and url not in urls:
                urls.append(url)
    return urls


def send_to_discord(df, prev_history, market_regime, trade_date, is_bull_market, rsp_info=None, vix_info=None, regime_level="bull"):
    webhook_urls = get_discord_webhook_urls()
    if not webhook_urls:
        raise RuntimeError("❌ 錯誤：未設定 DISCORD_WEBHOOK_URL 環境變數（或為空值）")

    df['global_rank'] = df.reset_index().index + 1

    df_core = df[df['group'] == 'core'].copy()
    df_sub = df[df['group'] == 'sub_thematic'].copy()
    df_res = df[df['group'] == 'resource'].copy()
    df_global = df[df['group'] == 'global_macro'].copy()

    cards_core, rot_core = generate_mobile_cards(df_core, prev_history, trade_date)
    cards_sub, rot_sub = generate_mobile_cards(df_sub, prev_history, trade_date)
    cards_res, rot_res = generate_mobile_cards(df_res, prev_history, trade_date)
    cards_global, rot_global = generate_mobile_cards(df_global, prev_history, trade_date)

    # 跨象限轉倉快訊最多顯示 6 條（轉強優先），為早期啟動雷達預留充足空間並壓喺總上限內
    max_rot_show = 6
    all_rotations_sorted = sorted(rot_core + rot_sub + rot_res + rot_global, key=lambda x: (x[0], x[1]))
    rotation_lines = [item[2] for item in all_rotations_sorted]
    if rotation_lines:
        shown_lines = rotation_lines[:max_rot_show]
        extra_note = (
            f"\n-# ...另外尚有 {len(rotation_lines) - max_rot_show} 檔跨象限變動（明細見下方 ⭐ 標記）"
            if len(rotation_lines) > max_rot_show
            else ""
        )
        rotation_section = "### 🔄 跨象限轉倉快訊（轉強優先）\n" + "\n".join(shown_lines) + extra_note
    else:
        rotation_section = "### 🔄 跨象限轉倉快訊\n-# 今日暫無板塊突破緩衝區發生轉倉"

    quad_counts = df['quadrant'].value_counts()
    market_breadth_summary = (
        f"### 📈 象限分佈（共 {len(df)} 檔）\n"
        f"🟢 領先 `{quad_counts.get('Leading', 0)}` "
        f"🔵 改善 `{quad_counts.get('Improving', 0)}` "
        f"🟡 轉弱 `{quad_counts.get('Weakening', 0)}` "
        f"🔴 落後 `{quad_counts.get('Lagging', 0)}`"
    )

    spy_benchmark_section = build_spy_benchmark_summary(df, rsp_info)
    early_ignition_section = build_early_ignition_summary(df)
    rs_streak_section = build_rs_streak_summary(df)
    top_leading_section = build_top_leading_summary(df, is_bull_market, regime_level=regime_level)
    system_legend_section = build_system_legend()
    current_time_iso = datetime.now(timezone.utc).isoformat()

    session_label = get_session_label()
    footer_prefix = f"{session_label} • " if session_label else ""

    summary_sections = [
        f"{market_regime}\n",
        f"{spy_benchmark_section}\n",
        f"{market_breadth_summary}\n",
        f"{early_ignition_section}\n",
        f"{rs_streak_section}\n",
        f"{rotation_section}\n",
        top_leading_section
    ]
    summary_desc, summary_fields = pack_cards_into_embed(summary_sections)

    core_desc, core_fields = pack_cards_into_embed(cards_core)
    sub_desc, sub_fields = pack_cards_into_embed(cards_sub)
    res_desc, res_fields = pack_cards_into_embed(cards_res)
    global_desc, global_fields = pack_cards_into_embed(cards_global)

    embed_summary = {
        "title": f"🧭 [1/5] 全市場 {len(df)} 檔輪動總結｜大局與強勢榜",
        "description": summary_desc,
        "color": 5793266
    }
    if summary_fields:
        embed_summary["fields"] = summary_fields

    embed_core = {
        "title": f"📊 [2/5] 核心板塊與權重行業 ({len(df_core)} 檔)",
        "description": core_desc,
        "color": 3066993
    }
    if core_fields:
        embed_core["fields"] = core_fields

    embed_sub = {
        "title": f"🚀 [3/5] 前沿科技與細分賽道 ({len(df_sub)} 檔)",
        "description": sub_desc,
        "color": 3447003
    }
    if sub_fields:
        embed_sub["fields"] = sub_fields

    embed_res = {
        "title": f"⛏️ [4/5] 大宗資源與週期產業 ({len(df_res)} 檔)",
        "description": res_desc,
        "color": 15105570
    }
    if res_fields:
        embed_res["fields"] = res_fields

    embed_global = {
        "title": f"🌍 [5/5] 全球區域、風格與宏觀輪動 ({len(df_global)} 檔)",
        "description": global_desc,
        "fields": global_fields + [
            {
                "name": "📖 系統圖示與指標說明",
                "value": system_legend_section,
                "inline": False
            }
        ],
        "color": 15844367,
        "footer": {
            "text": f"{footer_prefix}美股數據日：{trade_date} • 波段RS(1/3/6/12M) • EMA標準化RRG (±{RRG_DEADBAND_SIGMA:.2f}σ)"
        },
        "timestamp": current_time_iso
    }

    embeds = [
        ("Embed 1/5 全市場總覽看板", enforce_embed_total_limit(embed_summary)),
        ("Embed 2/5 核心板塊", enforce_embed_total_limit(embed_core)),
        ("Embed 3/5 前沿科技賽道", enforce_embed_total_limit(embed_sub)),
        ("Embed 4/5 大宗資源與週期產業", enforce_embed_total_limit(embed_res)),
        ("Embed 5/5 全球區域與宏觀輪動", enforce_embed_total_limit(embed_global))
    ]

    errors = []
    multi = len(webhook_urls) > 1
    for w_idx, webhook_url in enumerate(webhook_urls, start=1):
        prefix = f"[Webhook #{w_idx}] " if multi else ""
        try:
            for idx, (label, embed) in enumerate(embeds):
                send_single_embed(webhook_url, embed, f"{prefix}{label}")
                if idx < len(embeds) - 1:
                    time.sleep(0.8)
        except Exception as e:
            print(str(e))
            errors.append(str(e))
        if w_idx < len(webhook_urls):
            time.sleep(0.5)

    if errors:
        raise RuntimeError("\n".join(errors))


# ==========================================
# 5. 主程式入口
# ==========================================
if __name__ == "__main__":
    prev_history = load_previous_history()
    df_result, market_regime, trade_date, is_bull_market, rsp_info, vix_info, regime_level = calculate_rrg_and_rs(prev_history)
    send_to_discord(df_result, prev_history, market_regime, trade_date, is_bull_market, rsp_info, vix_info, regime_level=regime_level)
    save_current_history(df_result, trade_date)
