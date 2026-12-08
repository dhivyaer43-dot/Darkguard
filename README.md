# Darkguard

**AI-powered dark pattern detection and CCPA compliance audit platform.**

DarkGuard detects manipulative interface design ("dark patterns") on shopping and subscription websites and
maps every finding to the **13 dark patterns specified in India's CCPA *Guidelines for Prevention and Regulation
of Dark Patterns, 2023*** (notified 30 Nov 2023). It serves two kinds of users:

- **Consumers** use a Chrome extension that flags manipulative text on the page they are browsing.
- **Companies and auditors** use a web dashboard and a site-audit scanner to get a **Trust Score (0 to 100)**,
  a per-pattern report and a PDF.

> DarkGuard is an automated **screening aid**, not legal advice or a finding of violation. Only audit sites you
> own or have permission to test.

| Login | Report | Leaderboard |
|---|---|---|
| ![Login](docs/screenshots/login.png) | ![Report](docs/screenshots/report.png) | ![Leaderboard](docs/screenshots/leaderboard.png) |

## Features

| Module | What it does |
|---|---|
| Chrome extension | Reads visible page text, highlights flagged elements, calls the API (`extension/`) |
| Detection engine | 18 regex rules mapped to the 13 CCPA patterns, plus optional scikit-learn text classifier |
| ML comparison | Trains and compares Naive Bayes, Logistic Regression, SVM and Random Forest (accuracy, precision, recall, F1, confusion matrix) |
| Web dashboard | Register / login, scan history, charts, per-site report, PDF export, leaderboard |
| Site audit scanner | Crawls up to 5 relevant pages, checks text plus pre-ticked boxes and countdown elements, returns a Trust Score |
| Feedback loop | Users mark findings as real or false positive; verdicts are stored and used for retraining |

## Architecture

```mermaid
flowchart LR
    EXT[Chrome extension] -->|POST /api/scan| API[Flask REST API]
    SCAN[Audit scanner<br/>requests + BeautifulSoup] --> API
    API --> ENG[Detection engine<br/>rules + ML model]
    ENG --> DB[(SQLite)]
    DB --> DASH[Web dashboard<br/>charts, reports, PDF]
    DASH -->|review: false positive| DB
    DB -->|train.py --use-feedback| ML[ML training]
    ML -->|best_model.joblib| ENG
```

```mermaid
sequenceDiagram
    participant U as Browser
    participant X as Extension
    participant A as Flask API
    participant D as Detector
    participant S as SQLite
    U->>X: open page
    X->>A: POST /api/scan (url, texts)
    A->>D: detect(texts)
    D-->>A: findings (CCPA pattern, severity)
    A->>A: Trust Score
    A->>S: save scan + findings
    A-->>X: score, findings with ids
    X-->>U: highlights, feedback buttons
```

## The 13 CCPA specified dark patterns

| # | Pattern | Evidence used | Coverage |
|---|---|---|---|
| 1 | False urgency | scarcity / time-pressure text, countdown format, countdown elements | good |
| 2 | Basket sneaking | auto-added item wording, pre-ticked add-on checkboxes | partial |
| 3 | Confirm shaming | guilt-trip wording on decline options | good |
| 4 | Forced action | "sign up to continue" | partial |
| 5 | Subscription trap | auto-renewal, trial conversion, call-to-cancel wording | good |
| 6 | Interface interference | prominence cues ("most popular") | limited |
| 7 | Bait and switch | "price may change", unavailable offer wording | limited |
| 8 | Drip pricing | convenience / handling / service fees, "plus taxes" | good |
| 9 | Disguised advertisement | "sponsored" / "promoted" labels for disclosure review | partial |
| 10 | Nagging | notification, app-download and rating prompts | partial |
| 11 | Trick question | confusing opt-in / opt-out wording | partial |
| 12 | SaaS billing | automatic recurring or usage-based charges | partial |
| 13 | Rogue malwares | scareware messages | good |

"limited" and "partial" mean a clean result does **not** prove compliance; every report says so.

## Quick start

Requires Python 3.10+.

```bash
git clone https://github.com/dhivyaer43-dot/Darkguard.git
cd Darkguard
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

cd backend
python app.py                     # http://127.0.0.1:5000
```

Open the address, create an account (consumer or auditor) and log in.

### Train the models (optional)

Without a trained model DarkGuard runs on rules alone. To train and compare the four classifiers:

```bash
cd backend/ml
python make_sample_data.py                        # tiny synthetic file: pipeline test only
python train.py --data data/sample_synthetic.csv

# real analysis: download the dark pattern dataset (Yada et al., IEEE BigData 2022), then
python train.py --data path/to/dataset.csv --text-col <text column> --label-col <label column> --positive <dark label>
```

Outputs go to `backend/ml/results/` (metrics table, confusion matrices, comparison chart) and the best model by
F1 is saved to `backend/ml/models/best_model.joblib`; the API reloads it automatically.

> The synthetic sample is intentionally easy (every model scores 1.0). It only proves the pipeline runs. Report
> results from the real dataset.

To learn from reviewed feedback as well: `python train.py --data <dataset.csv> --use-feedback`.

### Connect the Chrome extension

Copy your extension into `extension/` (see [extension/README.md](extension/README.md)), then:

1. Add `"host_permissions": ["http://127.0.0.1:5000/*"]` to `manifest.json`.
2. Load `darkguard-api.js` and call `DarkGuard.scan(location.href, texts)` from your content script.
3. Paste the API key shown on the dashboard into the extension (`chrome.storage.local`, key `dgKey`).

### Configuration

| Variable | Purpose |
|---|---|
| `DG_DB` | SQLite file path (default `backend/instance/darkguard.db`) |
| `DG_SECRET` | Flask session secret (random one is created once if unset) |
| `DG_ALLOW_PRIVATE=1` | Allow the audit scanner to fetch private/local addresses (local testing only) |
| `DG_DEBUG=1` | Flask debug mode |

## Trust Score

```
TS = max(0, 100 - sum over CCPA patterns of  min(20, 3 x sum of severities in that pattern))
```

Severity is 1 (low) to 3 (high). 80 and above is low risk, 50 to 79 moderate, below 50 high.

## API

| Route | Method | Auth | Purpose |
|---|---|---|---|
| `/api/scan` | POST | optional `X-API-Key` | body `{url, texts[]}` -> findings, Trust Score, finding ids |
| `/api/feedback` | POST | optional `X-API-Key` | body `{finding_id, is_false_positive}` |
| `/api/audit` | POST | login or API key | body `{url, max_pages?, js?}` -> crawl and score a site |
| `/api/leaderboard` | GET | none | sites ranked by lowest average Trust Score |
| `/api/stats` | GET | login | category counts and score trend for the user |

Dashboard pages: `/register`, `/login`, `/dashboard`, `/report/<id>`, `/report/<id>.pdf`, `/audit`, `/leaderboard`, `/feedback`.

## Project structure

```
backend/
  app.py            Flask app: auth, API, dashboard, PDF export
  detector.py       hybrid detector (rules + ML) and Trust Score
  rules.py          18 regex rules mapped to the CCPA patterns
  ccpa.py           names and detection coverage of the 13 patterns
  audit.py          site audit scanner with SSRF protection
  db.py             SQLite schema and helpers
  ml/               make_sample_data.py, train.py (model comparison)
  templates/        dashboard pages        static/  CSS and chart script
extension/          Chrome extension client (add your extension here)
tests/              unit and end-to-end tests
docs/screenshots/   README images
```

## Tests

```bash
python -m unittest discover -s tests -v
```

14 tests cover all 13 patterns plus negative lines, Trust Score and its cap, scan / feedback / stats /
leaderboard APIs, dashboard pages, PDF export, SSRF blocking, anonymous access rules and report ownership.

## Security notes

- Passwords are stored as salted hashes; sessions use HttpOnly, SameSite=Lax cookies.
- The audit scanner accepts only public http(s) hosts, re-checks every redirect, caps download size and pages.
- Each user can open only their own reports.
- Before public deployment add CSRF tokens, rate limiting and HTTPS, and move to PostgreSQL.

## Limitations

Detection uses text and simple page structure only: tactics based on colour, size, position or behaviour are not
detected, English only, no login or multi-step flows in the scanner, and regular expressions can give false
positives. The classifier must be evaluated on the full dataset before any accuracy claim.

## Roadmap

Final results on the Yada et al. dataset, Tamil and Hindi text, screenshot-based analysis, multi-step checkout
testing, CSRF and rate limiting, scheduled re-audits, cloud deployment.

## References

- A. Mathur et al., "Dark Patterns at Scale", Proc. ACM HCI 3(CSCW), 2019.
- Y. Yada et al., "Dark patterns in e-commerce: a dataset and its baseline evaluations", IEEE BigData 2022.
- J. Chen et al., "Unveiling the Tricks: Automated Detection of Dark Patterns in Mobile Applications", ACM UIST 2023.
- Central Consumer Protection Authority, *Guidelines for Prevention and Regulation of Dark Patterns, 2023*.

## License

MIT, see [LICENSE](LICENSE).

## Authors

Dhivyabharathi A and Akshayadharshini M, Department of Artificial Intelligence and Data Science,
V.S.B. College of Engineering Technical Campus, Coimbatore.
