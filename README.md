# Job watch

Checks career pages every weekday morning, screens new postings against the
rules in `config.py`, and emails a short digest.

## Files

- `config.py`: which orgs to check and what counts as a fit. Edit this one.
- `job_watch.py`: screens, scores, and emails.
- `fetchers.py`: one reader per job-board system (Workday, iCIMS, Oracle, and others).
- `seen.json`: postings already reported (created on the first run and updated
  by the workflow after each run).
- `.github/workflows/job_watch.yml`: the weekday schedule.

## One-time setup

1. **Create a private GitHub repo** and add these files to it.
2. **Make a Gmail app password.** Turn on 2-Step Verification for your Google
   account, then create an app password at
   https://myaccount.google.com/apppasswords. It's a 16-character code that
   lets the script send mail without your real password.
3. **Add three secrets** in the repo under Settings > Secrets and variables >
   Actions > New repository secret:
   - `GMAIL_ADDRESS`: the Gmail address that sends the digest
   - `GMAIL_APP_PASSWORD`: the app password from step 2
   - `DIGEST_TO`: where the digest goes (optional; defaults to `GMAIL_ADDRESS`)
4. **Test it.** Open the Actions tab, pick "Job watch", and click "Run workflow".
   You should get an email within a minute or two.

The first run treats every current posting as new, so that digest will be
longer than later ones.

## Running it on your own computer

```bash
pip install -r requirements.txt
python job_watch.py --dry-run
```

`--dry-run` prints the digest and writes `digest_preview.html` without sending
email or updating `seen.json`.

## Coverage

Automated: GiveWell, IDinsight, Coefficient Giving, CIFF, RTI, PATH, FHI 360,
Ipas, Gates Foundation, Jhpiego, PSI, CHAI, Abt, UNFPA, Pathfinder,
Population Council, and Packard.

Page watch only (the digest says when the careers page changes): Hewlett, FP2030.

Not automated yet: JSI, MSI, IntraHealth, Mathematica.

If an org can't be reached, the bottom of the digest says so.

## Tuning

The bottom of each email says how many postings were screened out and why.
If good roles are getting dropped, loosen the matching lists in `config.py`.
If junk gets through, add a term to `EXCLUDE_TITLE`.
