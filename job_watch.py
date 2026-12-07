"""
Check career pages, find new postings, screen them, and email a digest.

Run it locally without sending anything:
    python job_watch.py --dry-run

Run it for real (what GitHub Actions does):
    python job_watch.py
"""

# --- Imports ----------------------------------------------------------------
# Like library() in R. Most of these come with Python; "requests" is the one
# outside package (installed from requirements.txt).
import html
import json
import os
import re
import smtplib
import sys
from datetime import date
from email.message import EmailMessage
from pathlib import Path

import requests

import config  # our own settings file, config.py

SEEN_FILE = Path(__file__).parent / "seen.json"
TIMEOUT = 30  # seconds to wait for a job board before giving up


# =============================================================================
# 1. Fetching postings
# =============================================================================
# Each job board returns postings in its own format. These functions turn
# them into one common shape: a dict with the same keys for every org.
# Think of each dict as one row of a data frame.

def fetch_greenhouse(board):
    url = f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true"
    jobs = requests.get(url, timeout=TIMEOUT).json()["jobs"]
    return [
        {
            "id": str(j["id"]),
            "title": j["title"],
            "location": j["location"]["name"],
            "url": j["absolute_url"],
            # Greenhouse sends the description as escaped HTML
            "description": html_to_text(html.unescape(j.get("content") or "")),
            "pay_text": "",
        }
        for j in jobs
    ]
    # The [... for j in jobs] form is a "list comprehension": it builds a new
    # list by doing something to each item, like lapply()/purrr::map() in R.


def fetch_ashby(board):
    url = f"https://api.ashbyhq.com/posting-api/job-board/{board}?includeCompensation=true"
    jobs = requests.get(url, timeout=TIMEOUT).json()["jobs"]
    out = []
    for j in jobs:
        locations = [j.get("location") or ""]
        locations += [s.get("location", "") for s in j.get("secondaryLocations") or []]
        if j.get("isRemote"):
            locations.append("Remote")
        comp = j.get("compensation") or {}
        out.append({
            "id": j["id"],
            "title": j["title"],
            "location": " / ".join(loc for loc in locations if loc),
            "url": j["jobUrl"],
            "description": j.get("descriptionPlain") or "",
            "pay_text": comp.get("compensationTierSummary") or "",
        })
    return out


def fetch_lever(board):
    url = f"https://api.lever.co/v0/postings/{board}?mode=json"
    jobs = requests.get(url, timeout=TIMEOUT).json()
    out = []
    for j in jobs:
        cats = j.get("categories") or {}
        locations = [cats.get("location") or ""] + (cats.get("allLocations") or [])
        if j.get("workplaceType") == "remote":
            locations.append("Remote")
        salary = j.get("salaryRange") or {}
        pay = f"${salary['min']:,} - ${salary['max']:,}" if salary.get("max") else ""
        out.append({
            "id": j["id"],
            "title": j["text"],
            "location": " / ".join(dict.fromkeys(loc for loc in locations if loc)),
            "url": j["hostedUrl"],
            "description": j.get("descriptionPlain", "") + " " + j.get("additionalPlain", ""),
            "pay_text": pay,
        })
    return out


# A dict that maps the "ats" name in config.py to the function that reads it.
# In Python, functions can be stored in variables just like in R.
FETCHERS = {"greenhouse": fetch_greenhouse, "ashby": fetch_ashby, "lever": fetch_lever}


def html_to_text(s):
    """Strip HTML tags so keyword matching sees plain text."""
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


# =============================================================================
# 2. Screening and scoring
# =============================================================================

def matches(patterns, text):
    """Return the patterns that appear in text (case-insensitive)."""
    return [p for p in patterns if re.search(p, text, re.IGNORECASE)]


def readable(patterns):
    """Turn regex patterns into plain words for the email, e.g. r'\\bMEL\\b' -> 'MEL'."""
    words = []
    for p in patterns:
        p = p.replace(r"\b", "").replace(r"\s*", " ").replace("|", "/")
        words.append(re.sub(r"[\\?()^$]", "", p))
    return words


def find_max_salary(text):
    """
    Find dollar amounts like $120,000, $145K or $150k and return the largest
    one that looks like an annual salary. Returns None if there isn't one.
    """
    amounts = []
    for number, k in re.findall(r"\$\s?(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s?([kK])?", text):
        value = float(number.replace(",", ""))
        if k:
            value *= 1000
        if 30_000 <= value <= 1_000_000:   # skip hourly rates and big budgets
            amounts.append(value)
    return max(amounts) if amounts else None


def screen(job):
    """
    Decide whether a posting fits. Returns (True, details) for a fit, or
    (False, reason) when it's screened out. Returning two values at once
    is a "tuple", a bit like returning list(ok, info) in R.
    """
    title, desc, loc = job["title"], job["description"], job["location"]

    if not matches(config.ROLE_TERMS, title):
        return False, "not a research/MEL/analytics title"
    if matches(config.EXCLUDE_TITLE, title):
        return False, "excluded role type"
    if matches(config.EXCLUDE_DESCRIPTION, desc):
        return False, "needs security clearance"

    in_colorado = bool(matches(config.COLORADO_TERMS, loc))
    us_remote = bool(matches(config.REMOTE_TERMS, loc)) and bool(matches(config.US_TERMS, loc))
    if not (in_colorado or us_remote):
        return False, "location"

    top_pay = find_max_salary(job["pay_text"] + " " + desc)
    if top_pay is not None and top_pay < config.MIN_SALARY:
        return False, "pay below floor"

    # Score the fit
    text = title + " " + desc
    topic = matches(config.TOPIC_TERMS, text)
    gh = matches(config.GLOBAL_HEALTH_TERMS, text)
    bg = matches(config.BACKGROUND_TERMS, text)
    score = min(2 * len(topic), 6) + min(len(gh), 2) + min(len(bg), 5)

    return True, {
        "score": score,
        "topic": readable(topic),
        "background": readable(bg),
        "pay": f"up to ${top_pay:,.0f}" if top_pay else "pay not listed",
    }


# =============================================================================
# 3. Remembering what we've already seen
# =============================================================================

def load_seen():
    if SEEN_FILE.exists():
        return json.loads(SEEN_FILE.read_text())
    return {}


def save_seen(seen):
    SEEN_FILE.write_text(json.dumps(seen, indent=1, sort_keys=True) + "\n")


# =============================================================================
# 4. Building and sending the digest
# =============================================================================

def build_digest(fits, new_count, screened_out, errors):
    """Return (subject, plain_text, html) for the email."""
    fits = sorted(fits, key=lambda f: f["score"], reverse=True)
    today = date.today().strftime("%a %b %d")
    subject = f"Job digest {today}: {len(fits)} match{'es' if len(fits) != 1 else ''}"

    lines, rows = [], []
    for f in fits:
        label = "Strong fit" if f["score"] >= config.STRONG_FIT_SCORE else "Possible fit"
        why = ", ".join(f["topic"] + f["background"]) or "role title only"
        lines.append(f"[{label}, {f['score']}] {f['org']}: {f['title']}\n"
                     f"  {f['location']} | {f['pay']}\n  Matched: {why}\n  {f['url']}\n")
        rows.append(
            f"<p><b>{html.escape(f['org'])}</b>: "
            f"<a href=\"{html.escape(f['url'])}\">{html.escape(f['title'])}</a><br>"
            f"<small>{label} (score {f['score']}) &middot; {html.escape(f['location'])} "
            f"&middot; {f['pay']}<br>Matched: {html.escape(why)}</small></p>"
        )
    if not fits:
        lines.append("No new postings matched today.")
        rows.append("<p>No new postings matched today.</p>")

    # Footer: counts, so you can tell whether the screens are too strict
    reasons = {}
    for r in screened_out:
        reasons[r] = reasons.get(r, 0) + 1
    summary = f"{new_count} new posting(s) checked; {len(screened_out)} screened out"
    if reasons:
        summary += " (" + ", ".join(f"{n} {r}" for r, n in sorted(reasons.items())) + ")"
    footer = [summary]
    for org, err in errors:
        footer.append(f"Could not check {org}: {err}")

    text = "\n".join(lines) + "\n---\n" + "\n".join(footer)
    body = "".join(rows) + "<hr><small>" + "<br>".join(html.escape(x) for x in footer) + "</small>"
    return subject, text, body


def send_email(subject, text, body):
    # os.environ is like Sys.getenv() in R. These are set from GitHub secrets.
    sender = os.environ["GMAIL_ADDRESS"]
    password = os.environ["GMAIL_APP_PASSWORD"]
    to = os.environ.get("DIGEST_TO") or sender

    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, sender, to
    msg.set_content(text)                      # plain-text version
    msg.add_alternative(body, subtype="html")  # nicer version for most mail apps

    # "with" opens the connection and closes it automatically when done
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(sender, password)
        server.send_message(msg)


# =============================================================================
# 5. Main: tie it all together
# =============================================================================

def main(dry_run=False):
    seen = load_seen()
    today = date.today().isoformat()
    fits, screened_out, errors = [], [], []
    new_count = 0

    for org in config.ORGS:
        try:
            jobs = FETCHERS[org["ats"]](org["board"])
        except Exception as e:  # like tryCatch() in R: note the error, keep going
            errors.append((org["name"], str(e)[:200]))
            continue
        print(f"{org['name']}: {len(jobs)} postings")

        for job in jobs:
            key = f"{org['name']}:{job['id']}"
            if key in seen:
                continue
            seen[key] = today
            new_count += 1
            ok, info = screen(job)
            if ok:
                fits.append({**job, **info, "org": org["name"]})  # merge two dicts
            else:
                screened_out.append(info)

    subject, text, body = build_digest(fits, new_count, screened_out, errors)
    print("\n" + subject + "\n\n" + text)

    if dry_run:
        Path("digest_preview.html").write_text(body)
        print("\nDry run: no email sent, seen.json not updated. Preview: digest_preview.html")
        return

    if fits or errors or config.SEND_WHEN_EMPTY:
        send_email(subject, text, body)
    # Save only after the email goes out, so a failed send gets retried tomorrow
    save_seen(seen)


# This block runs only when you run the file directly (python job_watch.py),
# not when another script imports it. sys.argv holds the command-line words.
if __name__ == "__main__":
    main(dry_run="--dry-run" in sys.argv)
