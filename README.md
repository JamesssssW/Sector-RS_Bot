# Sector-RS_Bot

美股全市場板塊相對強弱（Relative Strength, RS）與相對輪動圖（RRG）自動化量化監測及 Discord 推播系統。

系統透過 Yahoo Finance 定期抓取全市場 **85 檔板塊／主題／大宗資源／全球宏觀 ETF** 及 **6 項基準與宏觀指標** 數據，計算多週期波段強弱排名、EMA 標準化 RRG 四象限與起漲突破訊號，並以適合手機直向閱讀的 5 張 Discord Embed 卡片格式推播至指定頻道。

---

## 核心功能與量化邏輯

### 1. 波段輪動平衡版 RS 評分（`1–99`）
- **計算基準**：以 `SPY` 為基準計算各標的之超額報酬（板塊漲跌幅 − `SPY` 漲跌幅），並按以下權重加權排序：
  - **1 個月（21 交易日）**：`25%`
  - **3 個月（63 交易日）**：`35%`
  - **6 個月（126 交易日）**：`25%`
  - **12 個月（252 交易日）**：`15%`
- **動態權重歸一化**：上市未滿 252 個交易日的新 ETF 會自動按已有的有效週期權重歸一化，不會因缺少長週期數據而扣分。
- **橫向百分位評分**：依綜合分數 `rs_score` 由高至低排名，映射為 `RS 01–99`（第 1 名為 `99`、最後一名為 `01`），並同步計算 `SPY` 與等權重基準 `RSP` 在 85 檔標的中的落點與跑贏廣度。

### 2. EMA 標準化 RRG 四象限、5 日方向與防假轉倉緩衝區
- **雙軸標準化（`±σ`）**：以 `資產 / SPY` 的 `10/40` EMA 比值計算原始 RS-Ratio、以 `5/15` EMA 比值計算原始 RS-Momentum，並除以 60 日滾動標準差，轉化為相對 100 基準軸的標準差倍數（`σ`），同時追蹤近 5 日變化方向箭咀（`↗️`、`↘️`、`⬆️`、`⬇️`）。
- **四象限劃分**：
  - 🟢 **領先（Leading）**：強勢主升
  - 🔵 **改善（Improving）**：築底反轉
  - 🟡 **轉弱（Weakening）**：高位減速
  - 🔴 **落後（Lagging）**：弱勢迴避
- **防假轉倉遲滯緩衝區（`±0.35σ`）**：指標在 0 軸附近 `±0.35σ` 區間內震盪時沿用上一交易日象限（卡片標記 `🛡️`），避免頻繁誤報跨象限轉倉（`⭐`）。

### 3. 雙級啟動與突破偵測（含成交量確認）
- **🌱 早期啟動雷達（Early Ignition）**：針對尚未進入高檔區（`RS < 65`）、5 日 RS 升幅達 `+4` 分且未轉弱、RRG 處於 `Improving`/`Leading` 且動能向上的標的，捕捉 **`板塊/SPY` 相對強弱線創 20 日新高** 或 **Mansfield RS（對 50 日均線）由負翻正**，並結合 `5D/20D` 相對成交量（`≥ 1.05x`，無量能數據的標的自動略過濾網）確認真放量。
- **🔥 主升突破單次邊緣觸發**：以 `5` 個交易日回看視窗偵測曾低於 `60`、當日剛站上 `60` 或以上且 5 日 RS 淨升幅 `≥ +6` 分的標的（容忍盤整持平、過濾微升雜訊），並僅於突破當日提示一次。

### 4. 大市環境、純股票廣度與手機版 5 張 Discord Embed
- **混合均線五態與風險溫度計**：`SPY` 採用機構常用之 **`EMA21 / SMA50 / SMA200`** 劃分五種環境狀態（強勢多頭／多頭回調／中期警戒／空頭反彈／空頭警戒），並同步追蹤 `HYG/IEF`（信用利差）與 `XLY/XLP`（風險偏好）對比 `EMA21/SMA50`、以及 `SESSION_LABEL` 執行時段標籤。
- **純股票板塊廣度**：跑贏 `SPY` 廣度與 `> SMA50` 比例剔除 10 檔債券／大宗商品／BTC 宏觀溫度計，避免避險資產掩蓋真實股市強弱。
- **嚴格 5 張獨立 Embed 輸出**（含單卡內隱藏標題 `field` 自動續接與 `6,000` 字元總上限防禦護欄，避免超過 Discord 限制）：
  1. **🧭 `[1/5]` 全市場 85 檔輪動總結**：大市環境（`SPY` 五態、`RSP`、`VIX` 與 `VIX/VIX3M` 期限結構 `⚡`、`DXY`、`US10Y`、`HYG/IEF`、`XLY/XLP`）、純股票基準與廣度、四象限分佈、早期啟動雷達 `🌱`、主升突破提示 `🔥`、跨象限轉倉快訊 `⭐`、Top 5 強勢領先板塊。
  2. **📊 `[2/5]` 核心板塊與權重行業（25 檔）**
  3. **🚀 `[3/5]` 前沿科技與細分賽道（25 檔）**
  4. **⛏️ `[4/5]` 大宗資源與週期產業（17 檔）**
  5. **🌍 `[5/5]` 全球區域、風格與宏觀輪動（18 檔）＋ 📖 系統圖示與指標說明**
- **TradingView 雙超連結**：
  - 點擊**粗體英文代號**：開啟原價 K 線圖。
  - 點擊**中文板塊名稱**：開啟「`板塊/SPY`」相對強弱走勢圖。
- **歷史紀錄去重與防遺失**：[history.json](history.json) 依美股交易日期（`YYYY-MM-DD`）自動去重覆蓋當日紀錄，嚴格保留最近 `30` 個交易日；若單次執行漏抓個別標的，將自動保留其原有歷史紀錄。

---

## 追蹤標的清單（共 85 檔 + 6 項宏觀基準）

| 分組矩陣 | 數量 | 追蹤標的（含對應分類） |
| :--- | :---: | :--- |
| **核心板塊 (`CORE_SECTORS`)** | 25 檔 | `XLK` 科技、`XLF` 金融、`XLV` 大型醫療、`RSPH` 等權醫療、`XLY` 非必需消費、`XLP` 必需消費、`XLE` 能源、`XLI` 工業、`XLU` 公用事業、`XLB` 原材料、`XLRE` 房地產、`XLC` 通訊服務、`SMH` 半導體、`IBB` 生技產業、`XBI` 等權生技、`IGV` 軟體應用、`KRE` 地區銀行、`XHB` 房屋建築、`XRT` 零售、`IYT` 運輸、`ITA` 國防航天、`XME` 金屬礦業、`KBWB` 大型銀行、`IYZ` 電訊通訊、`PEJ` 休閒娛樂 |
| **前沿科技 (`SUB_THEMATIC_SECTORS`)** | 25 檔 | `CIBR` 網絡安全、`DRAM` 記憶體、`UFO` 太空探索、`LYTE` 光通信、`WGMI` 加密挖礦、`ICLN` 清潔能源、`TAN` 太陽能、`BOTZ` 機械人AI、`SOCL` 社交媒體、`FINX` 金融科技、`IHI` 醫療器材、`XHE` 等權醫材、`SKYY` 雲端運算、`PAVE` 基礎設施、`JETS` 航空旅遊、`DTCR` 數據中心、`GRID` 智能電網、`QTUM` 量子計算、`FDN` 互聯網、`ESPO` 電競遊戲、`PPH` 大型製藥、`XPH` 製藥產業、`INDS` 物流地產、`BOAT` 航運海運、`DRIV` 電動自駕 |
| **大宗資源 (`RESOURCE_SECTORS`)** | 17 檔 | `COPX` 銅礦金屬、`GDX` 金礦開採、`SIL` 銀礦開採、`URA` 鈾礦核電、`SLX` 鋼鐵產業、`REMX` 稀土戰略、`LIT` 鋰電儲能、`MOO` 農業食品、`PHO` 水資源、`XOP` 油氣開採、`OIH` 油田服務、`KIE` 保險行業、`IAI` 券商投行、`IHF` 醫療服務、`AMLP` 能源管道、`WOOD` 木材林業、`CPER` 銅期貨 |
| **全球宏觀 (`GLOBAL_MACRO_SECTORS`)** | 18 檔 | `IWM` 羅素小盤、`MDY` 標普中盤、`MAGS` 七大巨頭、`IWF` 大盤成長、`IWD` 大盤價值、`EEM` 新興市場、`KWEB` 中概互聯、`EWJ` 日本市場、`VGK` 歐洲市場、`GLD` 黃金現貨、`SLV` 白銀現貨、`USO` 原油期貨、`DBA` 農產期貨、`TLT` 長期美債、`IEF` 中期美債、`LQD` 投資級債、`HYG` 高收益債、`IBIT` 比特幣 |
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