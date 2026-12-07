"""
Settings for job_watch.py. This is the file to edit.

Python note: a list is written [a, b, c], like c(a, b, c) in R.
A dict is written {"key": value}, like a named list in R.
"""

# ---------------------------------------------------------------------------
# Organizations to check
# ---------------------------------------------------------------------------
# Each entry says which job-board system the org uses ("ats") and the org's
# name on that system ("board"). You can find the board name in the URL of
# the org's careers page, e.g. jobs.ashbyhq.com/idinsight -> "idinsight".
ORGS = [
    {"name": "GiveWell",           "ats": "greenhouse", "board": "givewell"},
    {"name": "IDinsight",          "ats": "ashby",      "board": "idinsight"},
    {"name": "Coefficient Giving", "ats": "ashby",      "board": "coefficientgiving"},
    # Coming in step 2 (Workday and custom career sites):
    # PATH, Jhpiego, JSI, FHI 360, PSI, Pathfinder, IntraHealth, Ipas, MSI,
    # Population Council, Mathematica, RTI, Abt, Gates Foundation, CIFF,
    # Hewlett, Packard, UNFPA, FP2030, CHAI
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
]

# 2. Dropped if the TITLE contains any of these.
EXCLUDE_TITLE = [
    r"clinical trial", r"clinical research (associate|coordinator)",
    r"regulatory", r"pharmacovigilance", r"\bsales\b", r"account (manager|executive)",
    r"business development", r"recruit", r"talent acquisition",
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
            r"americas", r"global", r"anywhere", r"worldwide"]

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
    r"abortion", r"fertility", r"\bFP\b",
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
