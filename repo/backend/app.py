import io
import os
import secrets
from functools import wraps
from urllib.parse import urlparse
from flask import Flask, request, jsonify, render_template, redirect, url_for, session, send_file, abort, flash, g
from werkzeug.security import generate_password_hash, check_password_hash

import db
from db import conn
from detector import detect, trust_score, grade
from audit import audit_site
from ccpa import CCPA, COVERAGE

app = Flask(__name__)
os.makedirs(os.path.join(os.path.dirname(__file__), "instance"), exist_ok=True)
_key = os.path.join(os.path.dirname(__file__), "instance", "secret.key")
if not os.path.exists(_key):
    open(_key, "w").write(secrets.token_hex(32))
app.secret_key = os.environ.get("DG_SECRET") or open(_key).read()
app.config.update(SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_HTTPONLY=True)
db.init_db()


# ---------- helpers ----------
@app.after_request
def cors(resp):  # the Chrome extension calls /api/* from other origins
    if request.path.startswith("/api/"):
        resp.headers["Access-Control-Allow-Origin"] = "*"
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type, X-API-Key"
        resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return resp


def current_user():
    if "uid" not in session:
        return None
    if not hasattr(g, "user"):
        with conn() as c:
            g.user = c.execute("SELECT * FROM users WHERE id=?", (session["uid"],)).fetchone()
    return g.user


def login_required(fn):
    @wraps(fn)
    def w(*a, **k):
        if not current_user():
            return redirect(url_for("login", next=request.path))
        return fn(*a, **k)
    return w


def api_user_id():
    key = request.headers.get("X-API-Key")
    if not key:
        u = current_user()
        return u["id"] if u else None
    with conn() as c:
        r = c.execute("SELECT id FROM users WHERE api_key=?", (key,)).fetchone()
    return r["id"] if r else None


def domain_of(url):
    return urlparse(url).netloc.lower().removeprefix("www.") or "unknown"


@app.context_processor
def inject():
    return {"user": current_user(), "CCPA": CCPA}


# ---------- auth ----------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        pw = request.form["password"]
        role = "auditor" if request.form.get("role") == "auditor" else "consumer"
        if "@" not in email or len(pw) < 8:
            flash("Enter a valid email and a password of at least 8 characters.")
        else:
            try:
                with conn() as c:
                    c.execute("INSERT INTO users(email,pw_hash,role,api_key,created_at) VALUES(?,?,?,?,?)",
                              (email, generate_password_hash(pw), role, db.new_api_key(), db.now()))
                flash("Account created. Log in to continue.")
                return redirect(url_for("login"))
            except Exception:
                flash("That email is already registered.")
    return render_template("auth.html", mode="register")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        with conn() as c:
            u = c.execute("SELECT * FROM users WHERE email=?", (request.form["email"].strip().lower(),)).fetchone()
        if u and check_password_hash(u["pw_hash"], request.form["password"]):
            session.clear()
            session["uid"] = u["id"]
            nxt = request.args.get("next", "")
            return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else url_for("dashboard"))
        flash("Email or password is incorrect.")
    return render_template("auth.html", mode="login")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------- extension / public API ----------
@app.route("/api/scan", methods=["POST", "OPTIONS"])
def api_scan():
    if request.method == "OPTIONS":
        return ("", 204)
    data = request.get_json(silent=True) or {}
    texts = [t for t in data.get("texts", []) if isinstance(t, str)][:2000]
    url = str(data.get("url", ""))[:500]
    findings = detect(texts)
    score = trust_score(findings)
    sid = db.save_scan(api_user_id(), url, domain_of(url), "extension", score, findings)
    return jsonify(scan_id=sid, score=score, grade=grade(score), total=len(findings), findings=findings)


@app.route("/api/feedback", methods=["POST", "OPTIONS"])
def api_feedback():
    if request.method == "OPTIONS":
        return ("", 204)
    data = request.get_json(silent=True) or {}
    fid = data.get("finding_id")
    with conn() as c:
        f = c.execute("SELECT * FROM findings WHERE id=?", (fid,)).fetchone()
        if not f:
            return jsonify(error="finding not found"), 404
        c.execute("INSERT INTO feedback(finding_id,user_id,text,ccpa_id,is_false_positive,created_at) VALUES(?,?,?,?,?,?)",
                  (fid, api_user_id(), f["text"], f["ccpa_id"], 1 if data.get("is_false_positive") else 0, db.now()))
    return jsonify(ok=True)


@app.route("/api/audit", methods=["POST", "OPTIONS"])
def api_audit():
    if request.method == "OPTIONS":
        return ("", 204)
    uid = api_user_id()
    if not uid:
        return jsonify(error="login or X-API-Key required"), 401
    data = request.get_json(silent=True) or {}
    try:
        res = audit_site(str(data.get("url", "")), max_pages=min(int(data.get("max_pages", 5)), 8), js=bool(data.get("js")))
    except Exception as e:
        return jsonify(error=str(e)), 400
    res["scan_id"] = db.save_scan(uid, res["url"], domain_of(res["url"]), "audit", res["score"], res["findings"], res["pages"])
    return jsonify(res)


@app.route("/api/leaderboard")
def api_leaderboard():
    return jsonify(leaderboard())


def leaderboard(limit=20):
    with conn() as c:
        rows = c.execute("""SELECT domain, ROUND(AVG(score)) AS avg_score, COUNT(*) AS scans, SUM(total) AS findings
                            FROM scans GROUP BY domain HAVING scans>=1 ORDER BY avg_score ASC, findings DESC LIMIT ?""", (limit,)).fetchall()
    return [dict(r) for r in rows]


@app.route("/api/stats")
@login_required
def api_stats():
    uid = current_user()["id"]
    with conn() as c:
        cats = c.execute("""SELECT COALESCE(f.category,'Unclassified') AS category, COUNT(*) n FROM findings f
                            JOIN scans s ON s.id=f.scan_id WHERE s.user_id=? GROUP BY 1 ORDER BY n DESC""", (uid,)).fetchall()
        trend = c.execute("""SELECT substr(created_at,1,10) AS day, ROUND(AVG(score)) AS avg_score, COUNT(*) AS scans
                             FROM scans WHERE user_id=? GROUP BY 1 ORDER BY 1""", (uid,)).fetchall()
    return jsonify(categories=[dict(r) for r in cats], trend=[dict(r) for r in trend])


# ---------- dashboard ----------
@app.route("/")
def home():
    return redirect(url_for("dashboard"))


@app.route("/dashboard")
@login_required
def dashboard():
    with conn() as c:
        scans = c.execute("SELECT * FROM scans WHERE user_id=? ORDER BY id DESC LIMIT 50", (current_user()["id"],)).fetchall()
    return render_template("dashboard.html", scans=scans, grade=grade)


def load_report(scan_id):
    with conn() as c:
        s = c.execute("SELECT * FROM scans WHERE id=?", (scan_id,)).fetchone()
        if not s or s["user_id"] != current_user()["id"]:
            abort(404)
        fs = [dict(r) for r in c.execute("SELECT * FROM findings WHERE scan_id=? ORDER BY severity DESC, id", (scan_id,))]
    table = []
    for cid, name in CCPA.items():
        hits = [f for f in fs if f["ccpa_id"] == cid]
        table.append({"id": cid, "name": name, "count": len(hits), "coverage": COVERAGE[cid],
                      "max_severity": max([h["severity"] for h in hits], default=0)})
    return dict(s), fs, table


@app.route("/report/<int:scan_id>")
@login_required
def report(scan_id):
    s, fs, table = load_report(scan_id)
    return render_template("report.html", s=s, findings=fs, table=table, grade=grade(s["score"]))


@app.route("/report/<int:scan_id>.pdf")
@login_required
def report_pdf(scan_id):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from xml.sax.saxutils import escape
    s, fs, table = load_report(scan_id)
    st = getSampleStyleSheet()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title=f"DarkGuard report - {s['domain']}")
    el = [Paragraph("DarkGuard compliance report", st["Title"]),
          Paragraph(f"Site: {escape(s['domain'])} &nbsp; | &nbsp; Scanned: {s['created_at']} UTC &nbsp; | &nbsp; Source: {s['source']}", st["Normal"]),
          Spacer(1, 8),
          Paragraph(f"Trust Score: <b>{s['score']}/100</b> ({grade(s['score'])}) &mdash; {s['total']} findings across {s['pages']} page(s)", st["Heading2"]),
          Paragraph("Mapped to Annexure 1 of the CCPA Guidelines for Prevention and Regulation of Dark Patterns, 2023 (13 specified dark patterns). "
                    "This is an automated screening aid, not legal advice or a determination of violation.", st["Italic"]),
          Spacer(1, 10)]
    data = [["#", "CCPA specified dark pattern", "Findings", "Auto-detect coverage"]] + \
           [[t["id"], t["name"], t["count"], t["coverage"]] for t in table]
    tb = Table(data, colWidths=[24, 220, 60, 120])
    tb.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1B1F24")),
                            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                            ("FONTSIZE", (0, 0), (-1, -1), 9)]))
    el += [tb, Spacer(1, 12), Paragraph("Top findings", st["Heading2"])]
    for f in fs[:40]:
        el.append(Paragraph(f"<b>[{escape(f['category'])}]</b> severity {f['severity']} - {escape(f['text'][:200])}", st["BodyText"]))
    doc.build(el)
    buf.seek(0)
    return send_file(buf, mimetype="application/pdf", download_name=f"darkguard-{s['domain']}-{scan_id}.pdf")


@app.route("/audit", methods=["GET", "POST"])
@login_required
def audit_page():
    if request.method == "POST":
        try:
            res = audit_site(request.form["url"].strip(), max_pages=5, js=bool(request.form.get("js")))
            sid = db.save_scan(current_user()["id"], res["url"], domain_of(res["url"]), "audit", res["score"], res["findings"], res["pages"])
            return redirect(url_for("report", scan_id=sid))
        except Exception as e:
            flash(f"Audit failed: {e}")
    return render_template("audit.html")


@app.route("/leaderboard")
@login_required
def leaderboard_page():
    return render_template("leaderboard.html", rows=leaderboard(), grade=grade)


@app.route("/feedback")
@login_required
def feedback_page():
    uid = current_user()["id"]
    with conn() as c:
        rows = c.execute("""SELECT f.id, f.category, f.text, s.domain FROM findings f JOIN scans s ON s.id=f.scan_id
                            WHERE s.user_id=? AND f.id NOT IN (SELECT finding_id FROM feedback WHERE user_id=?)
                            ORDER BY f.id DESC LIMIT 30""", (uid, uid)).fetchall()
        stats = c.execute("SELECT SUM(is_false_positive) fp, COUNT(*) n FROM feedback").fetchone()
    return render_template("feedback.html", rows=rows, stats=stats)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=os.environ.get("DG_DEBUG") == "1")
