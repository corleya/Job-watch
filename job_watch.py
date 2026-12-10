"""
Check career pages, find new postings, screen them, and email a digest.

Run it locally without sending anything:
    python job_watch.py --dry-run

Run it for real (what GitHub Actions does):
    python job_watch.py
"""

# --- Imports ----------------------------------------------------------------
# Like library() in R. Most of these come with Python; "requests" (used in
# fetchers.py) is the one outside package, installed from requirements.txt.
import html
import json
import os
import re
import smtplib
import sys
import time
from datetime import date
from email.message import EmailMessage
from pathlib import Path

import config     # our settings, config.py
import fetchers   # our job-board readers, fetchers.py

SEEN_FILE = Path(__file__).parent / "seen.json"


# =============================================================================
# 1. Screening and scoring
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


def check_title(title):
    """First screen, using only the title. Returns a reason to drop, or None."""
    if not matches(config.ROLE_TERMS, title):
        return "not a research/MEL/analytics title"
    if matches(config.EXCLUDE_TITLE, title):
        return "excluded role type"
    return None


def screen(job):
    """
    Decide whether a posting fits. Returns (True, details) for a fit, or
    (False, reason) when it's screened out. Returning two values at once
    is a "tuple", a bit like returning list(ok, info) in R.
    """
    title, desc, loc = job["title"], job["description"], job["location"]

    reason = check_title(title)
    if reason:
        return False, reason
    if matches(config.EXCLUDE_DESCRIPTION, desc):
        return False, "needs security clearance"

    in_colorado = bool(matches(config.COLORADO_TERMS, loc))
    in_us = bool(matches(config.US_TERMS, loc))
    remote = bool(matches(config.REMOTE_TERMS, loc))
    remote_in_text = bool(matches(config.REMOTE_DESCRIPTION_TERMS, desc))
    if not loc.strip():
        location_note = "location not listed"
    elif in_colorado or (remote and in_us) or (remote_in_text and in_us):
        location_note = loc if len(loc) <= 120 else loc[:117] + "..."
    else:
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
        "location": location_note,
        "topic": readable(topic),
        "background": readable(bg),
        "pay": f"up to ${top_pay:,.0f}" if top_pay else "pay not listed",
    }


# =============================================================================
# 2. Remembering what we've already seen
# =============================================================================

def load_seen():
    if SEEN_FILE.exists():
        return json.loads(SEEN_FILE.read_text())
    return {}


def save_seen(seen):
    SEEN_FILE.write_text(json.dumps(seen, indent=1, sort_keys=True) + "\n")


# =============================================================================
# 3. Building and sending the digest
# =============================================================================

def build_digest(fits, watch_alerts, new_count, screened_out, errors):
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

    # Orgs without a job system: their careers page changed, so take a look
    if watch_alerts:
        lines.append("\nCareers pages that changed (check by hand):")
        rows.append("<p><b>Careers pages that changed</b> (check by hand):</p><ul>")
        for w in watch_alerts:
            lines.append(f"  {w['org']}: {w['url']}")
            rows.append(f"<li><a href=\"{html.escape(w['url'])}\">{html.escape(w['org'])}</a></li>")
        rows.append("</ul>")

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
# 4. Main: tie it all together
# =============================================================================

def main(dry_run=False):
    seen = load_seen()
    today = date.today().isoformat()
    fits, watch_alerts, screened_out, errors = [], [], [], []
    new_count = 0

    for org in config.ORGS:
        try:
            jobs = fetchers.READERS[org["ats"]](org)
        except Exception as e:  # like tryCatch() in R: note the error, keep going
            errors.append((org["name"], f"{type(e).__name__}: {str(e)[:150]}"))
            print(f"{org['name']}: ERROR {e}")
            continue
        print(f"{org['name']}: {len(jobs)} postings")

        for job in jobs:
            key = f"{org['name']}:{job['id']}"
            if key in seen:
                continue
            seen[key] = today

            if job.get("watch"):          # a page-watch note, not a real posting
                watch_alerts.append({**job, "org": org["name"]})
                continue
            new_count += 1

            # Cheap check first: skip the extra request if the title is wrong
            reason = check_title(job["title"])
            if reason:
                screened_out.append(reason)
                continue
            # Also skip the extra request if the listed location is clearly
            # abroad (names a place, no US or remote mention, not Colorado)
            loc = job["location"]
            if loc and not re.search(r"\d+ Locations", loc) and not (
                    matches(config.US_TERMS, loc) or matches(config.REMOTE_TERMS, loc)
                    or matches(config.COLORADO_TERMS, loc)):
                screened_out.append("location")
                continue
            if "details" in job:
                try:
                    extra = job["details"]()   # fetch the full description now
                    # keep the old value if the new one is empty
                    job.update({k: v for k, v in extra.items() if v})
                except Exception as e:
                    print(f"  could not get details for {job['title']}: {e}")
                time.sleep(fetchers.PAUSE)

            ok, info = screen(job)
            if ok:
                # merge dicts; for job-alert emails, show the employer named in the email
                employer = f"{job['company']} (via {org['name']})" if job.get("company") else org["name"]
                fits.append({**job, **info, "org": employer})
            else:
                screened_out.append(info)

    subject, text, body = build_digest(fits, watch_alerts, new_count, screened_out, errors)
    print("\n" + subject + "\n\n" + text)

    if dry_run:
        Path("digest_preview.html").write_text(body)
        print("\nDry run: no email sent, seen.json not updated. Preview: digest_preview.html")
        return

    if fits or watch_alerts or errors or config.SEND_WHEN_EMPTY:
        send_email(subject, text, body)
    # Save only after the email goes out, so a failed send gets retried tomorrow
    save_seen(seen)


# This block runs only when you run the file directly (python job_watch.py),
# not when another script imports it. sys.argv holds the command-line words.
if __name__ == "__main__":
    main(dry_run="--dry-run" in sys.argv)
