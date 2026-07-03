const form = document.getElementById("ask-form");
const questionEl = document.getElementById("question");
const modeEl = document.getElementById("mode");
const askBtn = document.getElementById("ask-btn");
const panels = document.getElementById("panels");
const rawOut = document.getElementById("raw-out");
const sentinelOut = document.getElementById("sentinel-out");
const citationList = document.getElementById("citation-list");
const modeLabel = document.getElementById("mode-label");

function escapeHtml(str) {
  return str.replace(/[&<>"']/g, (m) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[m]));
}

function renderSentinel(report) {
  citationList.innerHTML = "";
  modeLabel.textContent = report.mode;

  const parts = [];
  for (const s of report.sentences) {
    parts.push(
      `<span class="sentence ${s.color}" title="${s.claims.length} claim(s)">${escapeHtml(s.text)}</span>`
    );
  }
  sentinelOut.innerHTML = parts.join(" ");

  for (const c of report.citation_table) {
    const li = document.createElement("li");
    li.innerHTML = `<span class="src">${escapeHtml(c.source || "unknown")}</span> — ${escapeHtml(c.text || "")}`;
    citationList.appendChild(li);
  }
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const q = questionEl.value.trim();
  if (!q) return;
  askBtn.disabled = true;
  askBtn.textContent = "Thinking…";
  rawOut.textContent = "";
  sentinelOut.textContent = "";
  citationList.innerHTML = "";
  panels.classList.remove("hidden");
  try {
    const res = await fetch("/answer", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: q, mode: modeEl.value }),
    });
    const data = await res.json();
    rawOut.textContent = data.raw;
    renderSentinel(data.sentinel);
  } catch (err) {
    rawOut.textContent = "Request failed: " + err;
  } finally {
    askBtn.disabled = false;
    askBtn.textContent = "Ask";
  }
});
