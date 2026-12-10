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

Automated: GiveWell, IDinsight, Coefficient Giving, CIFF, RTI,
Jhpiego, PSI, CHAI, Abt, UNFPA, Pathfinder,
Population Council, and Packard.

Via LinkedIn job alerts: PATH, FHI 360, Ipas, Gates Foundation (and any others you add).

Page watch only (the digest says when the careers page changes): Hewlett, FP2030.

Also automated (added December 2026): AIR, Dimagi, Upstream USA, Power to Decide,
GiveDirectly, Evidence Action, NORC, ICF, PRB, Guttmacher, J-PAL, IPA, Fraym,
EngenderHealth, Vital Strategies; page watch for IHME.

Not automated yet: JSI, MSI, IntraHealth, Mathematica.

If an org can't be reached, the bottom of the digest says so.

## LinkedIn job alerts

Workday sites (PATH, FHI 360, Ipas, Gates Foundation) refuse automated
requests, so those orgs come in through LinkedIn job-alert emails instead.
The script reads them from a Gmail label each morning.

1. **Create the alerts.** On LinkedIn, go to Jobs and search with the
   Company filter set to one org (for example PATH) and Location set to
   United States. Leave the keywords blank or broad: the script screens the
   results. Turn on "Set alert" and choose daily email. Repeat for each org.
2. **Label the emails.** In Gmail, create a filter for emails from
   `jobalerts-noreply@linkedin.com` that applies the label `job-alerts`.
   (Optionally have it skip the inbox too.)
3. **Check IMAP.** In Gmail, Settings > See all settings > Forwarding and
   POP/IMAP, make sure IMAP is enabled.

The script opens the label read-only and never marks, moves, or deletes mail.
LinkedIn job pages need a login, so these postings are screened on title,
location, and any pay shown in the email, and usually score lower than
postings with a full description. To use a different label name, change
`"label"` in the LinkedIn entry in `config.py`.

## Tuning

The bottom of each email says how many postings were screened out and why.
If good roles are getting dropped, loosen the matching lists in `config.py`.
If junk gets through, add a term to `EXCLUDE_TITLE`.
