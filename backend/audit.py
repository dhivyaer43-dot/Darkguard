"""Site Audit Scanner: URL -> crawl a few pages -> detect -> map to the CCPA 13 -> Trust Score."""
import os
import re
import time
import socket
import ipaddress
from urllib.parse import urlparse, urljoin
import requests
from bs4 import BeautifulSoup
from detector import detect, trust_score, grade
from ccpa import CCPA, COVERAGE

HEADERS = {"User-Agent": "DarkGuardAuditBot/1.0 (college project; compliance self-audit)"}
PRIORITY = re.compile(r"cart|checkout|pricing|plans?|subscribe|subscription|cancel|trial|signup|register|offer|deal", re.I)
SNEAK_LABEL = re.compile(r"insurance|protection|donat|newsletter|subscribe|add-?on|gift|warranty|premium|offers", re.I)
TIMER_ATTR = re.compile(r"countdown|timer|count-down", re.I)
BLOCK = ["p", "li", "button", "a", "label", "span", "h1", "h2", "h3", "h4", "h5", "td", "div"]


def is_safe_url(url):
    """Block SSRF: only public http(s) hosts (set DG_ALLOW_PRIVATE=1 to test on localhost)."""
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        return False
    if os.environ.get("DG_ALLOW_PRIVATE") == "1":
        return True
    try:
        for info in socket.getaddrinfo(p.hostname, p.port or (443 if p.scheme == "https" else 80)):
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                return False
    except socket.gaierror:
        return False
    return True


def fetch(url, js=False):
    if js:
        from selenium import webdriver
        opts = webdriver.ChromeOptions()
        opts.add_argument("--headless=new")
        drv = webdriver.Chrome(options=opts)
        try:
            drv.set_page_load_timeout(20)
            drv.get(url)
            time.sleep(2)
            return drv.page_source
        finally:
            drv.quit()
    for _ in range(4):  # follow redirects manually so every hop is checked
        if not is_safe_url(url):
            raise ValueError("URL not allowed (private or invalid host)")
        r = requests.get(url, headers=HEADERS, timeout=10, allow_redirects=False)
        if r.is_redirect and r.headers.get("Location"):
            url = urljoin(url, r.headers["Location"])
            continue
        r.raise_for_status()
        return r.text[:2_000_000]
    raise ValueError("Too many redirects")


def extract(html):
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style", "noscript", "template"]):
        t.decompose()
    dom = []
    for cb in soup.select("input[type=checkbox][checked]"):
        label = ""
        if cb.get("id"):
            lab = soup.find("label", attrs={"for": cb["id"]})
            label = lab.get_text(" ", strip=True) if lab else ""
        if not label and cb.find_parent("label"):
            label = cb.find_parent("label").get_text(" ", strip=True)
        if SNEAK_LABEL.search(label or cb.get("name", "")):
            dom.append({"ccpa_id": 2, "category": CCPA[2], "label": "Pre-ticked checkbox",
                        "severity": 3, "text": f"Pre-checked option: {label or cb.get('name')}"[:300],
                        "detected_by": "dom"})
    for el in soup.find_all(True):
        attrs = " ".join([" ".join(el.get("class", [])), el.get("id", "")])
        if TIMER_ATTR.search(attrs):
            dom.append({"ccpa_id": 1, "category": CCPA[1], "label": "Countdown element",
                        "severity": 2, "text": f"Countdown/timer element ({attrs.strip()[:60]})",
                        "detected_by": "dom"})
            break
    texts = []
    for el in soup.find_all(BLOCK):
        if el.find(BLOCK):          # leaf-ish blocks only, avoids duplicates
            continue
        s = el.get_text(" ", strip=True)
        if 4 <= len(s) <= 300:
            texts.append(s)
    return soup, texts, dom


def pick_links(soup, base, limit):
    host = urlparse(base).netloc
    out, seen = [], {base}
    for a in soup.find_all("a", href=True):
        u = urljoin(base, a["href"]).split("#")[0]
        if urlparse(u).netloc == host and u not in seen and PRIORITY.search(u + " " + a.get_text(" ")):
            seen.add(u)
            out.append(u)
        if len(out) >= limit:
            break
    return out


def audit_site(url, max_pages=5, js=False):
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    if not is_safe_url(url):
        raise ValueError("URL not allowed (private or invalid host)")
    queue, visited, findings, errors = [url], set(), [], []
    while queue and len(visited) < max_pages:
        page = queue.pop(0)
        if page in visited:
            continue
        visited.add(page)
        try:
            html = fetch(page, js)
        except Exception as e:
            errors.append(f"{page}: {e}")
            continue
        soup, texts, dom = extract(html)
        for f in detect(texts) + dom:
            f["page_url"] = page
            findings.append(f)
        if len(visited) == 1:
            queue += pick_links(soup, page, max_pages - 1)
        time.sleep(0.5)  # be polite
    if not visited or (errors and len(errors) == len(visited)):
        raise ValueError("Could not fetch the site: " + "; ".join(errors))
    score = trust_score(findings)
    return {"url": url, "domain": urlparse(url).netloc, "pages": len(visited), "score": score,
            "grade": grade(score), "findings": findings, "errors": errors,
            "ccpa_table": ccpa_table(findings)}


def ccpa_table(findings):
    rows = []
    for cid, name in CCPA.items():
        hits = [f for f in findings if f.get("ccpa_id") == cid]
        rows.append({"id": cid, "name": name, "count": len(hits), "coverage": COVERAGE[cid],
                     "max_severity": max([h["severity"] for h in hits], default=0)})
    return rows
