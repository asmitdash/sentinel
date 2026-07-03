// Sentinel background service worker.
// Forwards {type: "verify", text: "..."} messages from content scripts to
// the local Sentinel /wrap endpoint and pipes the result back.
const SENTINEL_ENDPOINT =
  "http://localhost:7311/wrap"; // default from sentinel.server:main()

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg?.type !== "verify") return false;
  fetch(SENTINEL_ENDPOINT, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text: msg.text, mode: msg.mode || "ANNOTATE" }),
  })
    .then((r) => r.json())
    .then((data) => sendResponse({ ok: true, report: data }))
    .catch((err) => sendResponse({ ok: false, error: String(err) }));
  return true; // async response
});
