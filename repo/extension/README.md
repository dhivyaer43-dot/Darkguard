# Chrome extension

Place the extension files here (`manifest.json`, `content.js`, `rules.js`, popup files, icons).

`darkguard-api.js` is the client that connects the extension to the Flask backend:

```js
// content.js, after collecting visible text with a TreeWalker into `texts`
const result = await DarkGuard.scan(location.href, texts);   // {scan_id, score, grade, findings:[{id, ...}]}
await DarkGuard.feedback(result.findings[0].id, true);        // mark a finding as a false positive
```

`manifest.json` needs:

```json
"host_permissions": ["http://127.0.0.1:5000/*"]
```

The API key (shown on the dashboard) is read from `chrome.storage.local` under the key `dgKey`.
If the server is not running, keep using the local `rules.js` so the extension still works offline.
