# Sector-RS_Bot

美股全市場板塊相對強弱（Relative Strength, RS）與相對輪動圖（RRG）自動化量化監測及 Discord 推播系統。

系統透過 Yahoo Finance 定期抓取全市場 **84 檔板塊／主題／大宗資源／全球宏觀 ETF** 及 **6 項基準與宏觀指標** 數據，計算多週期波段強弱排名、EMA 標準化 RRG 四象限、起漲突破訊號與動態 ATR 止損參考位，並以適合手機直向閱讀的 5 張 Discord Embed 卡片格式推播至指定頻道。

---

## 核心功能與量化邏輯

### 1. 波段輪動平衡版 RS 評分（`1–99`）
- **計算基準**：以 `SPY` 為基準計算各標的之超額報酬（板塊漲跌幅 − `SPY` 漲跌幅），並按以下權重加權排序：
  - **1 個月（21 交易日）**：`25%`
  - **3 個月（63 交易日）**：`35%`
  - **6 個月（126 交易日）**：`25%`
  - **12 個月（252 交易日）**：`15%`
- **動態權重歸一化**：上市未滿 252 個交易日的新 ETF 會自動按已有的有效週期權重歸一化，不會因缺少長週期數據而扣分。
- **橫向百分位評分**：依綜合分數 `rs_score` 由高至低排名，映射為 `RS 01–99`（第 1 名為 `99`、最後一名為 `01`），並同步計算 `SPY` 與等權重基準 `RSP` 在 84 檔標的中的落點與跑贏廣度。

### 2. EMA 標準化 RRG 四象限與防假轉倉緩衝區
- **雙軸標準化（`±σ`）**：以 `資產 / SPY` 的 `10/40` EMA 比值計算原始 RS-Ratio、以 `5/15` EMA 比值計算原始 RS-Momentum，並除以 60 日滾動標準差，轉化為相對 100 基準軸的標準差倍數（`σ`）。
- **四象限劃分**：
  - 🟢 **領先（Leading）**：強勢主升
  - 🔵 **改善（Improving）**：築底反轉
  - 🟡 **轉弱（Weakening）**：高位減速
  - 🔴 **落後（Lagging）**：弱勢迴避
- **防假轉倉遲滯緩衝區（`±0.35σ`）**：指標在 0 軸附近 `±0.35σ` 區間內震盪時沿用上一交易日象限（卡片標記 `🛡️`），避免頻繁誤報跨象限轉倉（`⭐`）。

### 3. 起漲突破偵測與風險參考
- **起漲突破單次邊緣觸發（`🔥`）**：偵測連續 `3` 個交易日 RS 評分嚴格上升、且剛由低於 `60` 升穿至 `60` 或以上的標的；僅於突破當日提示一次，避免連續多日重複洗版。
- **動態追蹤止損參考**：計算 20 日年化波動率，以及 14 日 Wilder ATR 搭配 `2.0x` 倍數的追蹤止損參考價位與回撤幅度（顯示於 Top 5 強勢領先榜）。

### 4. 手機版 5 張 Discord Embed 與互動連結
- **嚴格 5 張獨立 Embed 輸出**（含單卡內隱藏標題 `field` 自動續接與 `6,000` 字元總上限防禦護欄，避免超過 Discord 限制）：
  1. **🧭 `[1/5]` 全市場 84 檔輪動總結**：大市環境（`SPY`/`RSP` SMA200 多空狀態、`VIX` 與 `VIX/VIX3M` 期限結構 `⚡`、`DXY`、`US10Y`）、大市基準與廣度、四象限分佈、起漲突破提示 `🔥`、跨象限轉倉快訊 `⭐`、Top 5 強勢領先板塊與 `2xATR` 止損。
  2. **📊 `[2/5]` 核心板塊與權重行業（25 檔）**
  3. **🚀 `[3/5]` 前沿科技與細分賽道（25 檔）**
  4. **⛏️ `[4/5]` 大宗資源與週期產業（17 檔）**
  5. **🌍 `[5/5]` 全球區域、風格與宏觀輪動（17 檔）＋ 📖 系統圖示與指標說明**
- **TradingView 雙超連結**：
  - 點擊**粗體英文代號**：開啟原價 K 線圖。
  - 點擊**中文板塊名稱**：開啟「`板塊/SPY`」相對強弱走勢圖。
- **歷史紀錄去重追蹤**：[history.json](history.json) 依美股交易日期（`YYYY-MM-DD`）自動去重覆蓋當日紀錄，嚴格保留最近 `30` 個交易日。

---

## 追蹤標的清單（共 84 檔 + 6 項宏觀基準）

| 分組矩陣 | 數量 | 追蹤標的（含對應分類） |
| :--- | :---: | :--- |
| **核心板塊 (`CORE_SECTORS`)** | 25 檔 | `XLK` 科技、`XLF` 金融、`XLV` 大型醫療、`RSPH` 等權醫療、`XLY` 非必需消費、`XLP` 必需消費、`XLE` 能源、`XLI` 工業、`XLU` 公用事業、`XLB` 原材料、`XLRE` 房地產、`XLC` 通訊服務、`SMH` 半導體、`IBB` 生技產業、`XBI` 等權生技、`IGV` 軟體應用、`KRE` 地區銀行、`XHB` 房屋建築、`XRT` 零售、`IYT` 運輸、`ITA` 國防航天、`XME` 金屬礦業、`KBWB` 大型銀行、`IYZ` 電訊通訊、`PEJ` 休閒娛樂 |
| **前沿科技 (`SUB_THEMATIC_SECTORS`)** | 25 檔 | `CIBR` 網絡安全、`DRAM` 記憶體、`UFO` 太空探索、`LYTE` 光通信、`WGMI` 加密挖礦、`ICLN` 清潔能源、`TAN` 太陽能、`BOTZ` 機械人AI、`SOCL` 社交媒體、`FINX` 金融科技、`IHI` 醫療器材、`XHE` 等權醫材、`SKYY` 雲端運算、`PAVE` 基礎設施、`JETS` 航空旅遊、`DTCR` 數據中心、`GRID` 智能電網、`QTUM` 量子計算、`FDN` 互聯網、`ESPO` 電競遊戲、`PPH` 大型製藥、`XPH` 製藥產業、`INDS` 物流地產、`BOAT` 航運海運、`DRIV` 電動自駕 |
| **大宗資源 (`RESOURCE_SECTORS`)** | 17 檔 | `COPX` 銅礦金屬、`GDX` 金礦開採、`SIL` 銀礦開採、`URA` 鈾礦核電、`SLX` 鋼鐵產業、`REMX` 稀土戰略、`LIT` 鋰電儲能、`MOO` 農業食品、`PHO` 水資源、`XOP` 油氣開採、`OIH` 油田服務、`KIE` 保險行業、`IAI` 券商投行、`IHF` 醫療服務、`AMLP` 能源管道、`WOOD` 木材林業、`CPER` 銅期貨 |
| **全球宏觀 (`GLOBAL_MACRO_SECTORS`)** | 17 檔 | `IWM` 羅素小盤、`MDY` 標普中盤、`IWF` 大盤成長、`IWD` 大盤價值、`EEM` 新興市場、`KWEB` 中概互聯、`EWJ` 日本市場、`VGK` 歐洲市場、`GLD` 黃金現貨、`SLV` 白銀現貨、`USO` 原油期貨、`DBA` 農產期貨、`TLT` 長期美債、`IEF` 中期美債、`LQD` 投資級債、`HYG` 高收益債、`IBIT` 比特幣 |
| **基準與宏觀儀表板** | 6 項 | `SPY`（大市基準）、`RSP`（等權平均參考）、`^VIX`、`^VIX3M`、`DX-Y.NYB`（美元指數）、`^TNX`（10 年期美債殖利率） |

> 註：`TLT`、`IEF`、`LQD`、`HYG`、`GLD`、`SLV`、`CPER`、`USO`、`DBA`、`IBIT` 共 10 檔設定為**宏觀溫度計（`🌡️`）**，僅供風險偏好參考，不列入 Top 5 股票強勢榜。

---

## 專案結構

```text
.
├── main.py                           # 核心運算、指標計算、卡片生成與 Discord 多 Webhook 推送
├── history.json                      # 近 30 個美股交易日排名與 RRG 象限歷史紀錄
├── requirements.txt                  # Python 依賴套件
├── .github/workflows/sector_rs.yml   # GitHub Actions 工作流程（執行分析、回寫 history.json、失敗告警）
└── cloudflare-worker/                # 外部精準定時排程器（透過 workflow_dispatch 觸發 GitHub Actions）
    ├── src/index.js
    ├── wrangler.toml
    └── README.md
```

---

## 自動化排程架構

本專案採用 **Cloudflare Worker Cron Trigger + GitHub Actions `workflow_dispatch`** 的混合排程架構，避免 GitHub 原生 `schedule` 在整點前後排隊延遲的問題，並全年自動適配美東冬／夏令時區：

- **觸發時段（星期一至五，單一 Cron `40,50 9,13-16,20,21 * * mon-fri`）**：
  - 🇲🇴 **港澳時間**：`17:50` 覆盤報告（全年固定）
  - 🇺🇸 **紐約時間**：`09:40` 美股開市（冬令港澳 `22:40`／夏令 `21:40`）、`11:40` 美股午盤（冬令 `00:40`／夏令 `23:40`）、`16:40` 收市定稿（冬令 `05:40`／夏令 `04:40`）
- Worker 詳細部署教學請參閱 [cloudflare-worker/README.md](cloudflare-worker/README.md)。

---

## 環境變數與 Secrets 設定

在 **GitHub Repository → Settings → Secrets and variables → Actions** 設定以下機密變數：

| Secret 名稱 | 必填 | 說明 |
| :--- | :---: | :--- |
| `DISCORD_WEBHOOK_URL` | ✅ | 主要 Discord 頻道 Webhook URL（接收報告與失敗告警） |
| `DISCORD_WEBHOOK_URL_2` | ❌ | 選填，第 2 個 Discord 頻道 Webhook URL（同步接收完整 5 張報告與失敗告警） |

> 本機或自訂環境亦可直接於 `DISCORD_WEBHOOK_URL` 使用逗號或換行分隔多個 Webhook URL，系統會自動去重並逐一發送。

---

## 本機執行

```bash
pip install -r requirements.txt
export DISCORD_WEBHOOK_URL="https://discord.com/api/webhooks/..."
# 選填：第二個頻道 Webhook
# export DISCORD_WEBHOOK_URL_2="https://discord.com/api/webhooks/..."
python main.py
```