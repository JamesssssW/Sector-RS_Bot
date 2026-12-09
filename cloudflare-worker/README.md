# Cloudflare Worker 準時排程設定指南

此 Worker 用於取代不穩定的 GitHub Actions 原生 `schedule`，透過每分鐘準時運作的 Cloudflare Cron Triggers 呼叫 GitHub `workflow_dispatch` API，讓報表即時啟動並推送到 Discord。

## 設計亮點
- **僅用 2 個 Cron Triggers**（免費版帳號上限為 5 個）：
  - `7 10 * * mon-fri`：固定港澳時間 星期一至五 **18:07** 覆盤。
  - `37 13-21 * * mon-fri`：每小時 `:37` 由 Worker 檢查紐約當地時間，僅於 **09:37（開市）、11:37（午盤）、15:37（尾盤）、16:37（收市定稿）** 才觸發 GitHub，**全年自動切換冬／夏令**。
- **失敗告警**：若呼叫 GitHub API 失敗（例如 Token 過期），會立即透過 `DISCORD_WEBHOOK_URL` 發送告警。

---

## 第一步：建立 GitHub Fine-grained Token
1. 前往 GitHub：**Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**。
2. 設定項目：
   - **Token name**：`sector-rs-cloudflare-scheduler`
   - **Expiration**：建議選 1 年（或自訂提醒續期）
   - **Repository access**：選 **Only select repositories** → 選擇 `JamesssssW/Sector-RS_Bot`
   - **Repository permissions**：只需將 **Actions** 設為 **Read and write**（其餘保持 No access）
3. 按 **Generate token** 並複製產生的 Token（`github_pat_...`）。

---

## 第二步：部署 Cloudflare Worker

### 方法 A：網頁介面直接建立（無需安裝任何工具）
1. 登入 [Cloudflare Dashboard](https://dash.cloudflare.com/) → 左側選 **Workers & Pages → Create → Start with Hello World!**。
2. 名稱輸入 `sector-rs-scheduler`，按 **Deploy**，然後按 **Edit code**。
3. 將 [src/index.js](./src/index.js) 的完整內容覆蓋貼上並按 **Deploy**。
4. 回到 Worker 頁面 → **Settings → Variables and Secrets → Add**：
   - 新增 Secret：`GITHUB_TOKEN` = 剛才複製的 `github_pat_...`
   - （選填）新增 Secret：`DISCORD_WEBHOOK_URL` = 你的 Discord Webhook URL（用於失敗告警）
   - 若 repo 名稱或分支不同，亦可新增 Variables：`GITHUB_OWNER`、`GITHUB_REPO`、`GITHUB_WORKFLOW`、`GITHUB_REF`
5. 切換到 **Settings → Triggers → Cron Triggers → Add Cron Trigger**，分別加入以下兩條（**注意：Cloudflare 必須用 `mon-fri`，不可用 `1-5`**）：
   - `7 10 * * mon-fri`
   - `37 13-21 * * mon-fri`

### 方法 B：使用 Wrangler CLI 部署
```bash
cd cloudflare-worker
npx wrangler login
npx wrangler deploy
npx wrangler secret put GITHUB_TOKEN
npx wrangler secret put DISCORD_WEBHOOK_URL
```

---

## 第三步：測試驗證
1. 先合併此 PR 到 `main` 分支（確保 GitHub Actions 的 `sector_rs.yml` 已包含 `session_label` 輸入參數）。
2. 在 Cloudflare Worker 頁面點 **Settings → Trigger Events**（或 **Edit code → Trigger Cron**）可測試 Cron 觸發：
   - 測試 `7 10 * * mon-fri` 會直接觸發一次「`18:07 覆盤`」並推送到 Discord。
   - 測試 `37 13-21 * * mon-fri` 若當前並非紐約 `09:37 / 11:37 / 15:37 / 16:37` 窗口，日誌會安全顯示 `Skipped ... (outside NY target slots)`，屬正常現象。
3. 之後可於 **Workers → Logs / Cron Events** 查看每次準時觸發記錄。
