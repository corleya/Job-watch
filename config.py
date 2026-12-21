"""
Settings for job_watch.py. This is the file to edit.

Python note: a list is written [a, b, c], like c(a, b, c) in R.
A dict is written {"key": value}, like a named list in R.
"""

# ---------------------------------------------------------------------------
# Organizations to check
# ---------------------------------------------------------------------------
# Each entry says which job-board system the org uses ("ats") plus the
# details that system needs to find the org's jobs. The readers for each
# system are in fetchers.py. To pause an org, put a # in front of its line.
ORGS = [
    # Public job-board feeds
    {"name": "GiveWell",           "ats": "greenhouse", "board": "givewell"},
    {"name": "IDinsight",          "ats": "ashby",      "board": "idinsight"},
    {"name": "Coefficient Giving", "ats": "ashby",      "board": "coefficientgiving"},
    {"name": "CIFF",               "ats": "workable",   "board": "ciff"},
    {"name": "RTI",                "ats": "jibe",       "host": "careers.rti.org"},

    # Workday: paused. Workday refuses automated requests from cloud servers,
    # so these orgs are covered by LinkedIn job alerts instead (see below).
    # {"name": "PATH",             "ats": "workday", "host": "path.wd1.myworkdayjobs.com",
    #  "tenant": "path", "site": "External"},
    # {"name": "FHI 360",          "ats": "workday", "host": "fhi.wd1.myworkdayjobs.com",
    #  "tenant": "fhi", "site": "FHI_360_External_Career_Portal"},
    # {"name": "Ipas",             "ats": "workday", "host": "ipas.wd5.myworkdayjobs.com",
    #  "tenant": "ipas", "site": "Ipas"},
    # {"name": "Gates Foundation", "ats": "workday", "host": "gatesfoundation.wd1.myworkdayjobs.com",
    #  "tenant": "gatesfoundation", "site": "Gates"},

    # iCIMS
    {"name": "Jhpiego", "ats": "icims", "host": "jobs-jhpiego.icims.com"},
    {"name": "PSI",     "ats": "icims", "host": "careers-psi.icims.com"},
    {"name": "CHAI",    "ats": "icims", "host": "careers-chai.icims.com"},

    # Oracle Recruiting Cloud
    {"name": "Abt",   "ats": "oracle", "host": "egpy.fa.us2.oraclecloud.com", "site": "JoinAbt"},
    {"name": "UNFPA", "ats": "oracle", "host": "estm.fa.em2.oraclecloud.com", "site": "CX_2003"},

    # Other job systems
    {"name": "Pathfinder", "ats": "ukg", "tenant": "PAT1012PATH",
     "board": "39cd1fd5-010e-4cba-b70e-a30ea3163220"},
    {"name": "Population Council", "ats": "paylocity",
     "board": "a3ae206d-912c-4e52-84fe-af37e02f929e"},

    # Plain web pages
    {"name": "Packard", "ats": "html_links", "url": "https://www.packard.org/about/careers/",
     "link_pattern": r"packard\.org/job/",
     # remove standard "about the foundation" text so it doesn't affect scoring
     "strip": [r"championed reproductive health and rights"]},
    {"name": "Hewlett", "ats": "page_watch", "url": "https://hewlett.org/careers/",
     "start": "Open positions", "end": "Get Updates"},
    {"name": "FP2030",  "ats": "page_watch", "url": "https://fp2030.org/about/careers-internships/",
     "start": "Opportunities"},

    # Job-alert emails: LinkedIn alerts, labeled in Gmail (see README)
    {"name": "LinkedIn alerts", "ats": "linkedin_email", "label": "job-alerts", "days": 5},

    # --- Added December 2026 -------------------------------------------------
    {"name": "AIR",               "ats": "greenhouse", "board": "americaninstitutesforresearch"},
    {"name": "Dimagi",            "ats": "greenhouse", "board": "dimagi"},
    {"name": "Upstream USA",      "ats": "greenhouse", "board": "upstreamusa"},
    {"name": "Power to Decide",   "ats": "greenhouse", "board": "powertodecide"},
    {"name": "GiveDirectly",      "ats": "greenhouse", "board": "givedirectly"},
    {"name": "Evidence Action",   "ats": "workable",   "board": "554848"},
    {"name": "NORC",              "ats": "norc",       "host": "careers.norc.org"},
    {"name": "ICF",               "ats": "phenom",     "host": "careers.icf.com"},
    {"name": "PRB",               "ats": "adp",        "cid": "3b058da1-5b89-4866-bbed-359a80d36366"},
    # Guttmacher paused (Dec 2026): its site now blocks automated requests (403).
    # Covered by LinkedIn job alerts instead.
    # {"name": "Guttmacher", "ats": "html_links",
    #  "url": "https://www.guttmacher.org/about/job-opportunities",
    #  "link_pattern": r'href="/about/job-opportunities/[a-z]'},
    {"name": "J-PAL", "ats": "html_links", "url": "https://www.povertyactionlab.org/careers",
     "link_pattern": r'href="/careers/[^"]*-job-\d+'},
    {"name": "IPA", "ats": "html_links", "url": "https://poverty-action.org/current-opportunities",
     "link_pattern": r'class="link-stnd"'},
    {"name": "Fraym", "ats": "html_links", "url": "https://fraym.applytojob.com/apply",
     "link_pattern": r"applytojob\.com/apply/[A-Za-z0-9]{6,}/"},
    {"name": "EngenderHealth", "ats": "html_links",
     "url": "https://fs-3701.my.salesforce-sites.com/careers/fRecruit__ApplyJobList?portal=Careers",
     "link_pattern": r"fRecruit__ApplyJob\?vacancyNo"},
    {"name": "Vital Strategies", "ats": "html_links",
     "url": "https://phg.tbe.taleo.net/phg01/ats/careers/v2/searchResults?org=VITASTRA&cws=37",
     "link_pattern": r'class="viewJobLink"'},
    {"name": "IHME", "ats": "page_watch", "url": "https://www.healthdata.org/about/careers/job-openings"},

    # Not automated yet:
    # MSH (Workday, blocked like PATH), Westat (BrassRing), UNICEF and WHO
    # (sites refuse or need a full browser), R4D (blocks automated requests),
    # Avenir Health, Ibis, DKT (no job list found on their sites).
    # JSI (careers site needs a full browser), MSI (Dayforce), IntraHealth
    # (job board link is broken), Mathematica (site blocks automated requests)
]

# ---------------------------------------------------------------------------
# Screening rules
# ---------------------------------------------------------------------------
# All matching ignores upper/lower case. Each entry is a regular expression,
# the same pattern language as grepl() in R. \b means "word boundary", so
# r"\bMEL\b" matches "MEL" but not "Melbourne". The r before a string means
# "raw string": backslashes are kept as typed, so you don't have to double them.

# 1. Required: the job TITLE must contain at least one of these.
ROLE_TERMS = [
    r"research", r"\bMEL\b", r"\bM&E\b", r"\bMERL?\b", r"monitoring",
    r"evaluation", r"measurement", r"analytic", r"analyst", r"data",
    r"learning", r"evidence", r"impact", r"statistic", r"epidemiolog",
    r"insight", r"scientist", r"economist",
    r"programm?e? officer",   # Program/Programme Officer, incl. "Senior ..."
]

# 2. Dropped if the TITLE contains any of these.
EXCLUDE_TITLE = [
    r"clinical trial", r"clinical research (associate|coordinator)",
    r"regulatory", r"pharmacovigilance", r"\bsales\b", r"account (manager|executive)",
    r"business development", r"recruit", r"talent acquisition", r"trialist",
    r"investment", r"financ", r"business analyst", r"systems analyst",
    r"\bIT\b", r"\bHRIS\b", r"oracle", r"grants? and contracts", r"budget",
    r"data collector", r"interviewer", r"call cent", r"field (staff|supervisor)",
    r"data entry", r"intern\b", r"internship",
]

# 3. Dropped if the DESCRIPTION contains any of these.
EXCLUDE_DESCRIPTION = [
    r"security clearance", r"secret clearance", r"public trust clearance",
    r"active clearance", r"clearance is required",
]

# 4. Location. A posting passes if its location text matches a Colorado term,
#    or says remote AND mentions the US (or is open globally).
COLORADO_TERMS = [r"colorado", r"denver", r"boulder", r",\s*CO\b"]
REMOTE_TERMS = [r"remote", r"virtual", r"anywhere", r"work from home"]
US_TERMS = [r"united states", r"\bUSA?\b", r"\bU\.S\.", r"north america",
            r"americas", r"global", r"anywhere", r"worldwide",
            # "City, ST" style US locations, e.g. "Durham, NC" (case-sensitive
            # state codes would be safer, but all matching ignores case)
            r",\s*(A[KLRZ]|C[AOT]|D[CE]|FL|GA|HI|I[ADLN]|K[SY]|LA|M[ADEINOST]|N[CDEHJMVY]|"
            r"O[HKR]|PA|RI|S[CD]|T[NX]|UT|V[AT]|W[AIVY])\b"]
# Some job systems don't mark remote jobs in the location field, so these
# phrases in the DESCRIPTION also count as remote (if the location is in the US).
REMOTE_DESCRIPTION_TERMS = [
    r"(fully|100%|completely) remote", r"remote[- ](eligible|option|friendly|work)",
    r"work remotely", r"position is remote", r"can be (performed|based) remotely",
]
# If a posting has no location at all (some plain web pages), keep it and
# mark it "location not listed" rather than dropping it.

# 5. Pay floor. Only applied when a salary is listed; postings without pay
#    info are kept and marked "pay not listed".
MIN_SALARY = 138_000   # the underscore is just a thousands separator

# ---------------------------------------------------------------------------
# Fit scoring (only for postings that pass the screens above)
# ---------------------------------------------------------------------------
# Points come from matches in the title + description. The digest shows
# which terms matched, so you can see why something scored the way it did.
TOPIC_TERMS = [   # 2 points each, up to 6
    r"family planning", r"contracept", r"reproductive", r"\bSRHR?\b",
    r"maternal", r"newborn", r"adolescent", r"\bRMNCA?H\b", r"\bMNCH\b",
    r"abortion", r"fertility (rate|intention|preference)", r"\bFP\b",
]
GLOBAL_HEALTH_TERMS = [   # 1 point each, up to 2
    r"global health", r"public health", r"low- and middle-income", r"\bLMICs?\b",
    r"sub-saharan", r"africa", r"south asia",
]
BACKGROUND_TERMS = [   # 1 point each, up to 5
    r"psychometric", r"measure(ment)? development", r"scale development",
    r"validat", r"survey", r"\bDHS\b", r"\bPMA\b", r"routine (health )?data",
    r"\bHMIS\b", r"DHIS2?", r"geospatial", r"\bGIS\b", r"spatial",
    r"\bR\b", r"forecast", r"market (sizing|shaping)", r"learning agenda",
    r"mixed[- ]methods", r"nurs(e|ing)", r"implementation research",
]
STRONG_FIT_SCORE = 7   # scores at or above this are labeled "Strong fit"

# ---------------------------------------------------------------------------
# Email
# ---------------------------------------------------------------------------
# The addresses and password are NOT stored here. They come from GitHub
# secrets (see README.md) so they never appear in the code.
SEND_WHEN_EMPTY = True   # send a short "nothing new" email on quiet days,
                         # so you know the job is still running
