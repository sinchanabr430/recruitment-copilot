# Recruitment Copilot
AI-driven smart hiring platform: resume parsing, job analysis, candidate matching, hiring score and skill-gap reports.

## Run
```powershell
cd recruitment-copilot
venv\Scripts\activate
pip install -r requirements.txt
python scripts/seed_demo.py          # optional: demo accounts, jobs and resumes (password Demo@12345)
streamlit run app/main.py
```
Create your own administrator: `python scripts/create_admin.py`
Tests: `python -m pytest -q`  ·  Parser accuracy: `python scripts/evaluate.py`

Demo logins (after `seed_demo.py`): `admin@demo.com`, `recruiter@demo.com`, `candidate@demo.com`, all with password `Demo@12345`.
Each portal on the sign-in page has a "Use demo account" link that fills these in.

## Roles
| Role | What they can do |
|---|---|
| **Candidate** | Sign up, upload a resume, review the parsed profile, see ranked job matches, apply, view a skill-gap report with a learning path |
| **Admin** | Created with `scripts/create_admin.py` (no public sign-up). Overview dashboard, manage users (disable / enable / delete), candidates (review / delete) and job postings (close / reopen / delete); every action is recorded in an audit log |
| **Recruiter / HR** | Sign up, post jobs (select skills or paste a job description), see applicants/talent pool ranked by hiring score, download reports, upload resumes of candidates |

Note: Streamlit keeps the login in the browser tab's session, so refreshing the page signs you out.

## Flow
```
Candidate: sign up -> upload resume -> profile saved -> job matches (score) -> apply / skill-gap report
Recruiter: sign up -> post job (skills) -> rank candidates (score, gaps) -> download CSV / report
```

## How the hiring score works (explainable, rule-based)
Score = weighted average of the criteria that apply to the job (weights are re-normalised if a criterion is not set).

| Criterion | Weight | How it is computed |
|---|---|---|
| Required skills | 50 % | matched / required. A related skill (e.g. PyTorch for TensorFlow) earns 50 % credit; a more specific skill satisfies a general one (scikit-learn -> Machine Learning) |
| Preferred skills | 10 % | same, over the preferred list |
| Experience | 15 % | candidate years / required years (capped at 100 %) |
| Education | 10 % | candidate level vs required level (Diploma < Bachelor's < Master's < PhD) |
| Skills shown in projects / work | 15 % | required skills that also appear in projects, work experience or certifications |

Bands: **80+ Strong match**, 65-79 Good, 50-64 Partial, below 50 Low. Rules live in `src/matching/engine.py`; skill relations in `src/matching/relations.py`.

## Skill-gap analysis and learning path
`src/matching/learning.py` lists missing required skills first, then preferred ones, ordered from foundations to advanced topics, with
estimated hours, steps, resources and a practice project. Knowing a related skill halves the estimate. Data: `data/learning_resources.json` (add more skills freely).

## Project structure
```
app/            Streamlit UI (main.py = navigation, views/ = pages)
src/auth/       sign-up / sign-in (PBKDF2 password hashing)
src/admin/      administrator actions with safety rules + audit log
src/parsing/    resume parsing (PDF/DOCX -> structured profile)
src/jobs/       job-description analysis, job validation
src/matching/   engine (score + ranking), relations, learning path, reports
src/models/     CandidateProfile, Job
src/storage/    SQLite (users, candidates, jobs, applications)
data/           skills taxonomy, learning resources, sample resumes
tests/          automated tests
```

## Extend
* New skills / aliases: `data/skills_taxonomy.json`
* Learning resources: `data/learning_resources.json`
* Scoring weights: `WEIGHTS` in `src/matching/engine.py`

## Known limitations
* Scanned (image-only) PDFs are not supported; two-column PDFs may interleave text.
* Sign-in is suitable for a project demo: no e-mail verification, password reset or brute-force protection.
* Anyone can register as a recruiter (add an access code before real use). Administrators cannot self-register.
* Matching is rule-based; semantic/AI matching can be added in a later milestone.

## Moderator workspace (administrator)
The administrator portal is a moderator workspace: **Dashboard · Approval queue · Manage jobs · Candidate reviews ·
Candidates & matching · Applications · Interview studio · Screening tools · Hiring reports · Data removal**, plus
**Users & access** and **ATS integration** under Settings.

* New candidate profiles (self sign-up, ATS import) are *Pending review* and invisible to recruiters until approved
  (`MODERATION_ENFORCED`). Recruiter uploads are auto-approved. Profiles that existed before the upgrade are approved once.
* Recruiter-posted jobs wait in the *Approval queue* (`REQUIRE_JOB_APPROVAL`); candidates only see open jobs.
* *Data removal* deletes or anonymises a person and records the request; ATS-imported people are never re-imported.

## ATS integration (Greenhouse Harvest v3)
Settings live in environment variables / `.env` (see `.env.example`) - secrets are never stored in the database.
```
python scripts/ats_sync.py --check     # test credentials and scopes
python scripts/ats_sync.py             # incremental sync (schedule with cron / Task Scheduler)
python scripts/ats_sync.py --full      # re-read everything
```
`src/ats/base.py` defines the provider contract; add another ATS by implementing `ATSProvider` and registering it in
`src/ats/registry.py`. Greenhouse retired Harvest v1/v2 (API key) on 31 Aug 2026, so only v3 OAuth is supported.


## Screenshots

### Login
![Login](screenshots/1-login.png)

### Dashboard
![Dashboard](screenshots/2-dashboard.png)

### Matching
![Matching](screenshots/3-matching.png)

### Interview
![Interview](screenshots/4-interview.png)

### Result
![Result](screenshots/5-result.png)
