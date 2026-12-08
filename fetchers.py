"""
Readers for each job-board system.

Every reader takes one org's settings from config.ORGS and returns a list of
postings. Each posting is a dict with the same keys, like one row of a data
frame:

    id, title, location, url, description, pay_text

Some systems only list titles and locations. For those, the posting also gets
a "details" key holding a function that fetches the full description. The
main script calls it only for postings whose title already looks relevant,
which keeps the number of requests small. (A function stored to be run later
is a bit like a promise in R.)
"""

import hashlib
import html
import json
import re
import time

import requests

TIMEOUT = 30   # seconds to wait for a site before giving up
PAUSE = 1      # seconds to wait between pages, to be polite to the site


# =============================================================================
# Helpers
# =============================================================================

def html_to_text(s):
    """Strip HTML tags so keyword matching sees plain text."""
    s = re.sub(r"<(script|style)\b.*?</\1>", " ", s or "", flags=re.S | re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def main_text(url):
    """Fetch a web page and return the text of its main content area,
    skipping menus and footers where possible."""
    page = requests.get(url, timeout=TIMEOUT).text
    for tag in ("main", "article"):
        m = re.search(rf"<{tag}\b.*?</{tag}>", page, re.S | re.I)
        if m:
            return html_to_text(m.group(0))
    return html_to_text(page)


def remove_phrases(text, patterns):
    """Delete boilerplate (like an org's standard "about us" text) before screening."""
    for p in patterns:
        text = re.sub(p, " ", text, flags=re.I)
    return text


def join_locations(*parts):
    """Combine location pieces into one string, dropping blanks and repeats."""
    seen = []
    for p in parts:
        p = (p or "").strip()
        if p and p not in seen:
            seen.append(p)
    return " / ".join(seen)


# =============================================================================
# Systems with full public feeds
# =============================================================================

def greenhouse(org):
    url = f"https://boards-api.greenhouse.io/v1/boards/{org['board']}/jobs?content=true"
    jobs = requests.get(url, timeout=TIMEOUT).json()["jobs"]
    return [{
        "id": str(j["id"]),
        "title": j["title"],
        "location": j["location"]["name"],
        "url": j["absolute_url"],
        "description": html_to_text(html.unescape(j.get("content") or "")),
        "pay_text": "",
    } for j in jobs]


def ashby(org):
    url = f"https://api.ashbyhq.com/posting-api/job-board/{org['board']}?includeCompensation=true"
    jobs = requests.get(url, timeout=TIMEOUT).json()["jobs"]
    out = []
    for j in jobs:
        locs = [j.get("location")] + [s.get("location") for s in j.get("secondaryLocations") or []]
        if j.get("isRemote"):
            locs.append("Remote")
        out.append({
            "id": j["id"],
            "title": j["title"],
            "location": join_locations(*locs),
            "url": j["jobUrl"],
            "description": j.get("descriptionPlain") or "",
            "pay_text": (j.get("compensation") or {}).get("compensationTierSummary") or "",
        })
    return out


def lever(org):
    jobs = requests.get(f"https://api.lever.co/v0/postings/{org['board']}?mode=json",
                        timeout=TIMEOUT).json()
    out = []
    for j in jobs:
        cats = j.get("categories") or {}
        locs = [cats.get("location")] + (cats.get("allLocations") or [])
        if j.get("workplaceType") == "remote":
            locs.append("Remote")
        salary = j.get("salaryRange") or {}
        out.append({
            "id": j["id"],
            "title": j["text"],
            "location": join_locations(*locs),
            "url": j["hostedUrl"],
            "description": j.get("descriptionPlain", "") + " " + j.get("additionalPlain", ""),
            "pay_text": f"${salary['max']:,}" if salary.get("max") else "",
        })
    return out


def workable(org):
    url = f"https://apply.workable.com/api/v1/widget/accounts/{org['board']}?details=true"
    jobs = requests.get(url, timeout=TIMEOUT).json()["jobs"]
    out = []
    for j in jobs:
        locs = [", ".join(x for x in (l.get("city"), l.get("country")) if x)
                for l in j.get("locations") or []]
        if j.get("telecommuting"):
            locs.append("Remote")
        out.append({
            "id": j["shortcode"],
            "title": j["title"],
            "location": join_locations(*locs),
            "url": j["url"],
            "description": html_to_text(j.get("description")),
            "pay_text": "",
        })
    return out


def jibe(org):
    """Jibe career sites (RTI). Has a JSON API with full descriptions."""
    out, page = [], 1
    while True:
        data = requests.get(f"https://{org['host']}/api/jobs?page={page}&limit=100",
                            timeout=TIMEOUT).json()
        for item in data["jobs"]:
            j = item["data"]
            extra = [x.get("location_name") if isinstance(x, dict) else str(x)
                     for x in j.get("additional_locations") or []]
            out.append({
                "id": j["req_id"],
                "title": j["title"],
                "location": join_locations(j.get("location_name"), j.get("full_location"), *extra),
                "url": f"https://{org['host']}/jobs/{j['slug']}",
                "description": html_to_text(" ".join(
                    j.get(k) or "" for k in ("description", "responsibilities", "qualifications"))),
                "pay_text": f"${j['salary_max_value']:,}" if j.get("salary_max_value") else "",
            })
        if page * 100 >= data.get("totalCount", 0):
            return out
        page += 1
        time.sleep(PAUSE)


# =============================================================================
# Systems that list jobs first, with details fetched separately
# =============================================================================

def workday(org):
    """
    Workday career sites. The list gives titles and short location text;
    the full description comes from a second request per job.
    """
    base = f"https://{org['host']}/wday/cxs/{org['tenant']}/{org['site']}"
    out, offset, total = [], 0, None
    while total is None or offset < total:
        resp = requests.post(f"{base}/jobs", timeout=TIMEOUT, json={
            "appliedFacets": {}, "limit": 20, "offset": offset, "searchText": ""})
        resp.raise_for_status()   # turn an HTTP error (like 429) into a Python error
        data = resp.json()
        if total is None:
            total = data.get("total", 0)   # only the first page reports the total
        postings = data.get("jobPostings") or []
        if not postings:
            break
        for j in postings:
            path = j["externalPath"]
            out.append({
                "id": path,
                "title": j["title"],
                "location": j.get("locationsText") or "",
                "url": f"https://{org['host']}/{org['site']}{path}",
                "description": "",
                "pay_text": "",
                "details": lambda path=path: workday_details(base, path),
            })
        offset += 20
        time.sleep(PAUSE)
    return out


def workday_details(base, path):
    info = requests.get(base + path, timeout=TIMEOUT).json().get("jobPostingInfo", {})
    return {
        "description": html_to_text(info.get("jobDescription")),
        "location": join_locations(info.get("location"), *(info.get("additionalLocations") or []),
                                   info.get("remoteType")),
    }


def icims(org):
    """iCIMS career sites (Jhpiego, PSI, CHAI). Reads the plain HTML job list."""
    out = []
    for page in range(30):   # safety limit of 30 pages
        url = f"https://{org['host']}/jobs/search?ss=1&in_iframe=1&pr={page}"
        cards = requests.get(url, timeout=TIMEOUT).text.split('class="iCIMS_JobCardItem"')[1:]
        if not cards:
            break
        for card in cards:
            link = re.search(r'href="([^"]*/jobs/(\d+)/[^"]*)"', card)
            title = re.search(r"<h3[^>]*>(.*?)</h3>", card, re.S)
            if not (link and title):
                continue
            # Each card has label/value pairs; keep the ones about location
            fields = re.findall(r"<dt[^>]*>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>", card, re.S)
            locs = []
            for label, value in fields:
                label, value = html_to_text(label), html_to_text(value)
                if re.search(r"location|country|city|region|arrangement", label, re.I):
                    locs.append(value)
                elif re.search(r"telecommute|remote", label, re.I) and value.lower().startswith("y"):
                    locs.append("Remote")
            snippet = re.search(r'class="col-xs-12 description">(.*?)</div>', card, re.S)
            job_url = html.unescape(link.group(1)).replace("?in_iframe=1", "")
            out.append({
                "id": link.group(2),
                "title": html_to_text(title.group(1)),
                "location": join_locations(*locs),
                "url": job_url,
                "description": html_to_text(snippet.group(1)) if snippet else "",
                "pay_text": "",
                "details": lambda u=job_url: {
                    "description": html_to_text(requests.get(
                        u + "?in_iframe=1", timeout=TIMEOUT).text)},
            })
        time.sleep(PAUSE)
    return out


def ukg(org):
    """UKG / UltiPro job boards (Pathfinder)."""
    base = f"https://recruiting.ultipro.com/{org['tenant']}/JobBoard/{org['board']}"
    body = {
        "opportunitySearch": {"Top": 50, "Skip": 0, "QueryString": "", "OrderBy": [], "Filters": []},
        "matchCriteria": {"PreferredJobs": [], "Educations": [], "LicenseAndCertifications": [],
                          "Skills": [], "hasNoLicenses": False, "SkippedSkills": []},
    }
    out = []
    while True:
        data = requests.post(f"{base}/JobBoardView/LoadSearchResults", json=body,
                             timeout=TIMEOUT).json()
        for j in data["opportunities"]:
            locs = []
            for loc in j.get("Locations") or []:
                addr = loc.get("Address") or {}
                country = (addr.get("Country") or {}).get("Name")
                state = (addr.get("State") or {}).get("Name")
                locs.append(loc.get("LocalizedDescription") or "")
                locs.append(", ".join(x for x in (addr.get("City"), state, country) if x))
            url = f"{base}/OpportunityDetail?opportunityId={j['Id']}"
            out.append({
                "id": j["Id"],
                "title": j["Title"],
                "location": join_locations(*locs),
                "url": url,
                "description": j.get("BriefDescription") or "",
                "pay_text": "",
                "details": lambda u=url: ukg_details(u),
            })
        body["opportunitySearch"]["Skip"] += 50
        if body["opportunitySearch"]["Skip"] >= data.get("totalCount", 0):
            return out
        time.sleep(PAUSE)


def ukg_details(url):
    page = requests.get(url, timeout=TIMEOUT).text
    m = re.search(r"CandidateOpportunityDetail\((\{.*?\})\);", page, re.S)
    if not m:
        return {}
    d = json.loads(m.group(1))
    return {"description": html_to_text(d.get("Description")),
            "pay_text": json.dumps(d.get("PayRange") or "")}


def paylocity(org):
    """Paylocity job boards (Population Council). Job data is embedded in the page."""
    url = f"https://recruiting.paylocity.com/Recruiting/Jobs/All/{org['board']}"
    page = requests.get(url, timeout=TIMEOUT).text
    data = json.loads(re.search(r"window\.pageData\s*=\s*(\{.*?\});\s*</script>", page, re.S).group(1))
    out = []
    for j in data.get("Jobs") or []:
        job_url = f"https://recruiting.paylocity.com/Recruiting/Jobs/Details/{j['JobId']}"
        out.append({
            "id": str(j["JobId"]),
            "title": j["JobTitle"],
            "location": join_locations(j.get("LocationName"), "Remote" if j.get("IsRemote") else ""),
            "url": job_url,
            "description": "",
            "pay_text": "",
            "details": lambda u=job_url: {"description": main_text(u)},
        })
    return out


def oracle(org):
    """Oracle Recruiting Cloud (Abt, UNFPA)."""
    api = f"https://{org['host']}/hcmRestApi/resources/latest"
    out, offset = [], 0
    while True:
        url = (f"{api}/recruitingCEJobRequisitions?onlyData=true"
               f"&expand=requisitionList.secondaryLocations"
               f"&finder=findReqs;siteNumber={org['site']},limit=25,offset={offset},"
               f"sortBy=POSTING_DATES_DESC")
        result = requests.get(url, timeout=TIMEOUT).json()["items"][0]
        jobs = result.get("requisitionList") or []
        for j in jobs:
            locs = [j.get("PrimaryLocation")] + [s.get("Name") for s in j.get("secondaryLocations") or []]
            out.append({
                "id": j["Id"],
                "title": j["Title"],
                "location": join_locations(*locs, j.get("WorkplaceType")),
                "url": f"https://{org['host']}/hcmUI/CandidateExperience/en/sites/{org['site']}/job/{j['Id']}",
                "description": "",
                "pay_text": "",
                "details": lambda i=j["Id"]: oracle_details(api, org["site"], i),
            })
        offset += 25
        if not jobs or offset >= result.get("TotalJobsCount", 0):
            return out
        time.sleep(PAUSE)


def oracle_details(api, site, job_id):
    url = (f'{api}/recruitingCEJobRequisitionDetails?expand=all&onlyData=true'
           f'&finder=ById;Id="{job_id}",siteNumber={site}')
    d = requests.get(url, timeout=TIMEOUT).json()["items"][0]
    text = " ".join(d.get(k) or "" for k in (
        "ExternalDescriptionStr", "ExternalResponsibilitiesStr", "ExternalQualificationsStr"))
    return {"description": html_to_text(text)}


# =============================================================================
# Plain web pages
# =============================================================================

def html_links(org):
    """
    Careers pages that just link to one page per job (Packard). Any link on
    the page matching org["link_pattern"] counts as a posting.
    """
    page = requests.get(org["url"], timeout=TIMEOUT).text
    out, seen = [], set()
    for href, text in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', page, re.S):
        title = re.split(r"\s+Posted:", html_to_text(text))[0]   # drop "Posted: <date>"
        if not re.search(org["link_pattern"], href) or href in seen or not title:
            continue
        seen.add(href)
        out.append({
            "id": href, "title": title, "location": "", "url": href,
            "description": "", "pay_text": "",
            "details": lambda u=href, strip=org.get("strip", []): {
                "description": remove_phrases(main_text(u), strip)},
        })
    return out


def page_watch(org):
    """
    For orgs that post jobs rarely and without a job system (Hewlett, FP2030).
    Remembers the text of the openings section and reports when it changes.
    """
    text = main_text(org["url"])
    start = text.find(org["start"]) if org.get("start") else 0
    section = text[max(start, 0):]
    if org.get("end") and org["end"] in section:
        section = section[:section.find(org["end"])]
    section = section[:3000]
    fingerprint = hashlib.sha1(section.encode()).hexdigest()[:12]
    return [{
        "id": "page-" + fingerprint, "title": "Careers page changed", "location": "",
        "url": org["url"], "description": section[:300], "pay_text": "", "watch": True,
    }]


# Maps the "ats" name used in config.ORGS to the reader function above.
READERS = {
    "greenhouse": greenhouse, "ashby": ashby, "lever": lever, "workable": workable,
    "jibe": jibe, "workday": workday, "icims": icims, "ukg": ukg,
    "paylocity": paylocity, "oracle": oracle, "html_links": html_links,
    "page_watch": page_watch,
}
