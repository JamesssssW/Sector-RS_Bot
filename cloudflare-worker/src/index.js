const HKT_CRON = "7 10 * * mon-fri";

const NY_TARGET_SLOTS = {
  9: "美股開市",
  11: "美股午盤",
  15: "美股尾盤",
  16: "收市定稿",
};

function getZonedParts(date, timeZone) {
  const formatter = new Intl.DateTimeFormat("en-US", {
    timeZone,
    weekday: "short",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  });
  const parts = {};
  for (const part of formatter.formatToParts(date)) {
    if (part.type !== "literal") {
      parts[part.type] = part.value;
    }
  }
  return {
    weekday: parts.weekday,
    hour: Number(parts.hour),
    minute: Number(parts.minute),
  };
}

/**
 * 根據觸發的 Cron 與當前時間判斷是否應執行，並回傳對應的 session_label。
 * 若非目標時段（例如冬／夏令切換後多餘的小時），回傳 null 略過。
 */
export function resolveSessionLabel(cron, now = new Date()) {
  const normalizedCron = (cron || "").trim();

  if (normalizedCron === HKT_CRON) {
    const hkt = getZonedParts(now, "Asia/Hong_Kong");
    if (hkt.weekday === "Sat" || hkt.weekday === "Sun") {
      return null;
    }
    return "18:07 覆盤";
  }

  const ny = getZonedParts(now, "America/New_York");
  if (ny.weekday === "Sat" || ny.weekday === "Sun") {
    return null;
  }

  // Cron 固定於 :37 觸發，保留 30~45 分容錯窗口以應對偶發秒級飄移
  if (ny.minute < 30 || ny.minute > 45) {
    return null;
  }

  return NY_TARGET_SLOTS[ny.hour] || null;
}

async function notifyDiscordError(env, message) {
  const webhookUrl = (env.DISCORD_WEBHOOK_URL || "").trim();
  if (!webhookUrl) {
    return;
  }

  try {
    await fetch(webhookUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ content: message }),
    });
  } catch (err) {
    console.error("Failed to send Discord error alert:", err);
  }
}

async function dispatchGitHubWorkflow(env, sessionLabel) {
  const owner = env.GITHUB_OWNER || "JamesssssW";
  const repo = env.GITHUB_REPO || "Sector-RS_Bot";
  const workflow = env.GITHUB_WORKFLOW || "sector_rs.yml";
  const ref = env.GITHUB_REF || "main";
  const token = (env.GITHUB_TOKEN || "").trim();

  if (!token) {
    throw new Error("Missing GITHUB_TOKEN secret in Cloudflare Worker.");
  }

  const url = `https://api.github.com/repos/${owner}/${repo}/actions/workflows/${workflow}/dispatches`;
  const resp = await fetch(url, {
    method: "POST",
    headers: {
      "Accept": "application/vnd.github+json",
      "Authorization": `Bearer ${token}`,
      "User-Agent": "Sector-RS-Bot-Cloudflare-Scheduler",
      "X-GitHub-Api-Version": "2022-11-28",
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      ref,
      inputs: {
        session_label: sessionLabel,
      },
    }),
  });

  if (!resp.ok) {
    const body = (await resp.text()).slice(0, 400);
    throw new Error(`GitHub API HTTP ${resp.status}: ${body}`);
  }
}

export default {
  async fetch() {
    return new Response(
      JSON.stringify({ ok: true, service: "sector-rs-scheduler" }),
      {
        status: 200,
        headers: { "Content-Type": "application/json; charset=utf-8" },
      }
    );
  },

  async scheduled(controller, env) {
    const now = new Date(controller.scheduledTime || Date.now());
    const sessionLabel = resolveSessionLabel(controller.cron, now);

    if (!sessionLabel) {
      console.log(`Skipped cron="${controller.cron}" at ${now.toISOString()} (outside NY target slots).`);
      return;
    }

    console.log(`Dispatching workflow for "${sessionLabel}" (cron="${controller.cron}") at ${now.toISOString()}`);

    try {
      await dispatchGitHubWorkflow(env, sessionLabel);
      console.log(`Successfully dispatched GitHub workflow for "${sessionLabel}".`);
    } catch (err) {
      console.error("Workflow dispatch failed:", err);
      const alertText = [
        "🚨 **Sector-RS_Bot 外部排程觸發失敗**",
        `時段：\`${sessionLabel}\`（Cron：\`${controller.cron}\`）`,
        `錯誤：\`${err.message}\``,
        "請檢查 Cloudflare Worker 的 `GITHUB_TOKEN` 權限或有效期。",
      ].join("\n");
      await notifyDiscordError(env, alertText);
      throw err;
    }
  },
};
