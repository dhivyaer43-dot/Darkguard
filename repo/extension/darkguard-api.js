// Add to your extension (load before content.js, or import in the service worker).
// 1) manifest.json -> "host_permissions": ["http://127.0.0.1:5000/*"]
// 2) In content.js, after your TreeWalker collects visible text nodes into `texts`:
//      const result = await DarkGuard.scan(location.href, texts);
//      // result.findings each have an `id`; use it for the "false positive" button
const DarkGuard = {
  API: "http://127.0.0.1:5000",
  async key() {
    const { dgKey } = await chrome.storage.local.get("dgKey"); // paste the key from the dashboard
    return dgKey || "";
  },
  async scan(url, texts) {
    const r = await fetch(this.API + "/api/scan", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-API-Key": await this.key() },
      body: JSON.stringify({ url, texts: texts.slice(0, 2000) }),
    });
    return r.json(); // {scan_id, score, grade, total, findings:[{id,ccpa_id,category,label,severity,text}]}
  },
  async feedback(findingId, isFalsePositive) {
    await fetch(this.API + "/api/feedback", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-API-Key": await this.key() },
      body: JSON.stringify({ finding_id: findingId, is_false_positive: isFalsePositive }),
    });
  },
};
// Fallback: if the API is down, keep using your local rules.js so the extension still works offline.
