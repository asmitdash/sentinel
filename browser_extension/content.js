// Sentinel content script.
// Watches ChatGPT.com / Claude.ai for finished assistant turns, ships the
// text to the local Sentinel /wrap endpoint, and paints a color-coded
// overlay on the message.
//
// Selectors change often. We use resilient roles + data-attrs where
// possible and fall through to broad text-block heuristics.

const HOST = location.host;
const MODE = "ANNOTATE";

const SELECTORS = {
  "chat.openai.com": '[data-message-author-role="assistant"] .markdown',
  "chatgpt.com":     '[data-message-author-role="assistant"] .markdown',
  "claude.ai":       '[data-testid="message-content"], [class*="prose"][class*="prose-neutral"]',
};

const selector = SELECTORS[HOST] || null;
if (!selector) {
  console.info("[sentinel] no selector for host", HOST);
} else {
  const observer = new MutationObserver(() => scan());
  observer.observe(document.body, { childList: true, subtree: true });
  scan();
}

function scan() {
  const nodes = document.querySelectorAll(selector);
  for (const node of nodes) {
    if (node.dataset.sentinelDone === "1") continue;
    // Wait for the message to look "finished" — text length > 50 and no
    // streaming indicator visible inside.
    const text = node.innerText || "";
    if (text.length < 50) continue;
    if (node.querySelector('[class*="cursor"], [class*="loading"], [class*="streaming"]')) continue;
    node.dataset.sentinelDone = "1";
    verify(node, text);
  }
}

function verify(node, text) {
  chrome.runtime.sendMessage({ type: "verify", text, mode: MODE }, (resp) => {
    if (!resp?.ok) {
      annotateError(node, resp?.error || "unknown error");
      return;
    }
    paint(node, resp.report);
  });
}

function annotateError(node, message) {
  const banner = document.createElement("div");
  banner.className = "sentinel-banner sentinel-error";
  banner.textContent = "Sentinel offline — " + message;
  node.prepend(banner);
}

function paint(node, report) {
  const banner = document.createElement("div");
  banner.className = "sentinel-banner";
  const grounded = report.sentences.filter((s) => s.color === "green").length;
  const partial  = report.sentences.filter((s) => s.color === "yellow").length;
  const unverif  = report.sentences.filter((s) => s.color === "red").length;
  const gray     = report.sentences.filter((s) => s.color === "gray").length;
  banner.innerHTML =
    `<span class="sentinel-pill green">${grounded} grounded</span>` +
    `<span class="sentinel-pill yellow">${partial} partial</span>` +
    `<span class="sentinel-pill red">${unverif} unverified</span>` +
    `<span class="sentinel-pill gray">${gray} non-factual</span>` +
    `<span class="sentinel-mode">mode: ${report.mode}</span>`;
  node.prepend(banner);

  // Walk paragraphs / list items and mark them based on which
  // Sentinel-sentence indices they contain. Cheap approximation: color
  // the whole paragraph by its *worst* sentence color that falls inside.
  const paragraphs = node.querySelectorAll("p, li, pre");
  const colorRank = { red: 3, yellow: 2, green: 1, gray: 0 };
  for (const p of paragraphs) {
    const pText = p.innerText;
    let worst = "gray";
    for (const s of report.sentences) {
      if (pText.includes(s.text)) {
        if (colorRank[s.color] > colorRank[worst]) worst = s.color;
      }
    }
    p.classList.add("sentinel-sentence", "sentinel-" + worst);
  }
}
