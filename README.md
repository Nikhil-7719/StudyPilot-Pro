# StudyPilot Pro — Project 42 / CSE276

An adaptive personal study-planning agent with separate SQLite-backed accounts, a seven-day study calendar, prerequisite graph, practice questions, progress analytics and a reproducible comparison to a static scheduler.

## Quick start (Windows / Linux / macOS)
Python 3.10 or later. Open this folder (the one containing requirements.txt) in your terminal.

```bash
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000. Create an account with any valid-format email and an eight-character password. There is no email verification or email sending. Leave “Start with example CS / AI subjects” selected to explore eight topics and 24 questions. Uncheck it to begin with your own syllabus. All personal data remains in the SQLite file `study.sqlite3`; stop the server before backing it up. Do not commit it to GitHub.

## Student workflow
1. Register and sign in. Every account has a separate dataset; demo seeds are copied into each account, not shared.
2. Subjects & topics: add a topic under a subject, set difficulty from 1 to 10, exam deadline and prerequisite topics. Rename/delete subjects or edit/delete topics. Deletion removes associated practice and session history and removes dependency links. Subjects are groups of topics; a subject cannot exist without a topic.
3. Study timetable: set seven independent weekday hour limits and a preferred daily start time. The agent plans up to seven days, respecting local time, midnight, daily budget, exam cutoff, prerequisite gates and at most two difficult sessions per day. Completed time is deducted. Future plans are projections and may change.
4. Start a session: use the elapsed timer or enter actual minutes, rate your understanding and save. The planner immediately recalculates. Actual time is self-reported and may exceed the configured budget; subsequent planned time becomes zero.
5. AI practice: choose the AI-selected question or a topic, answer and rate confidence. Response latency is recorded automatically. The critic displays prediction error; the learning element updates the student state and retrains the Ridge regression after five observations. Use + Question to create questions for custom subjects. This is adaptive selection from a question bank, not generative text AI.
6. Enable Reminders. Browser permission may be required. In-app and browser notifications trigger near session start while the signed-in tab remains open and active enough to run timers. Closed tabs, suspended browsers, OS sleep and denied permissions prevent reliable notifications. No server push or SMS service is included.
7. Progress analytics: inspect logged hours, quiz accuracy, rolling MAE/RMSE, topic mastery, forgetting curves and a synthetic review projection. Run the 30-day benchmark. Export data under Agent internals.

## Architecture / viva

```mermaid
flowchart TD
    E[Student: goals, hours, deadlines, quizzes] --> P[Performance element]
    M[Student model / SQLite] --> P
    D[Prerequisite DAG] --> P
    R[Retention curve + Ridge regression] --> P
    P --> S[Constraint-aware schedule]
    S --> E
    M --> G[Problem generator]
    G --> E
    E --> C[Critic: predicted vs observed]
    C --> L[Learning element]
    L --> M
    L --> R
```

| Module | Actual implementation |
| --- | --- |
| Student model | Topic-level mastery, forgetting rate, ease, accuracy, latency, confidence, observations and streak. |
| Topic dependency graph | Topological validation, prerequisite mastery gates at 0.55, downstream impact. |
| Performance element | Weighted recall risk, deadline urgency, difficulty, unlock impact, elapsed time, recent-review penalty. |
| Critic | Pre-answer prediction compared to binary observed correctness; MAE, RMSE, Brier, reward. |
| Learning element | Updates mastery/ease/forgetting using outcome, confidence and latency; trains Ridge on prior observations. |
| Problem generator | Selects uncertain, under-observed, appropriately difficult and less frequently used bank questions. |
| Spaced repetition | Predicts next interval to a recall threshold; risk and elapsed time drive review priority. |
| Retention prediction | Mastery-scaled exponential curve blended with Ridge predictions (eight input features). |
| Constraints | Seven independent daily limits, local start time, prerequisite readiness, exam dates, hard-topic cap. |
| Evaluation | Reproducible 30-day synthetic learner, 180 equal review opportunities per policy, prequential errors. |
| Dashboard | Seven sections, Plotly charts, dependency DAG, CRUD, timer, account-specific history. |
| Deployment | FastAPI, Uvicorn, requirements, Dockerfile, persistent storage instructions. |

The hybrid retention estimate uses R = mastery × exp(-lambda × elapsed/ease), blended with a Ridge regression trained only on preceding quiz features and outcomes. Features: curve, mastery, difficulty, accuracy, latency, confidence, elapsed time and forgetting rate. Cold-start estimates are priors, not measured accuracy. Correctness is a noisy proxy for recall. Study-session ratings are separate self-reported evidence and do not train the binary recall model.

The planner uses a greedy heuristic, not a mathematically optimal solver. It cannot guarantee exam scores. The review projection in the dashboard is illustrative, not a measured outcome.

## Verification

```bash
python verify.py
```

See `verification.txt` for actual observed results. The benchmark is synthetic and is not evidence of human learning efficacy. On the default seed the adaptive policy obtains higher final retention/mastery than round-robin and its own MAE decreases, but its final MAE is higher than the static policy. Additional seeds show mixed relative prediction accuracy. Both policies have the same number of review opportunities; this is not a full real-time schedule-efficiency trial. Plotly.js is bundled locally. Optional web fonts require internet; system fonts work offline.

Browser end-to-end verification was attempted but blocked by a managed Chromium policy. No visual browser test is claimed. `node --check app/static/app.js` checks JavaScript syntax if Node is installed.

## Deployment / GitHub

```bash
git init
git add .
git commit -m "StudyPilot Pro"
```

Create a GitHub repository and push using its displayed commands. For a local Docker deployment:

```bash
docker build -t studypilot-pro .
docker run --rm -p 8000:8000 -v studypilot-data:/data studypilot-pro
```

On a cloud host, mount persistent storage at `/data`, set `STUDY_DB=/data/study.sqlite3`, and enable HTTPS plus `SECURE_COOKIE=1`. For a shared university demo, restrict access to trusted users. Authentication uses PBKDF2 salted hashes, random hashed session tokens, HttpOnly SameSite cookies and seven-day session expiry. This is not a security-audited production service: no password reset, email verification, login rate limiting, automated backup, monitoring or load testing. Public hosting and Docker build have not been verified. Do not use this for sensitive student records without further hardening.
