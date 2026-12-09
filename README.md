# Detect AI

**Detect AI** is a local-first, multi-agent work intelligence system for managers. It turns authorized Gmail, GitHub, Slack, and document updates into traceable work activity, task status, blockers, and evidence-backed answers.

It is designed to reduce repetitive status follow-ups - not to monitor employees or score productivity.

## Why this project was built

Managers often need answers such as "What did the team complete?", "Which project is blocked?", or "Is this work actually verified?" The usual approach is manual: ask people on Slack, search Gmail, inspect GitHub, and build a status report by hand.

Detect AI brings those authorized work signals into one local workspace. Instead of trusting a message as proof, it keeps the original source reference and applies an evidence policy:

- A message can report work, but it is not automatically independent completion proof.
- A GitHub commit or merged pull request is stronger repository evidence.
- Missing or uncertain context is flagged for review instead of silently guessed.
- A Manager Agent can produce a cautious decision and an approval-gated follow-up draft.

The result is a transparent manager-assistance tool: faster visibility, evidence behind claims, and fewer repetitive status meetings.

## What it does

- Shows a live dashboard for people, projects, verified work, blockers, and recent evidence.
- Imports only manager-authorized sources using read-only access.
- Answers work questions in English, Hindi, or Hinglish from local evidence.
- Verifies whether a work claim has independent proof before confirming it.
- Produces clean, manager-ready PDF and CSV reports.
- Runs a local 7-agent workflow and stores an audit trail for formal manager reviews.

## Seven-agent architecture

| Agent | Responsibility |
| --- | --- |
| 1. Activity Extraction | Extracts structured work activity from an authorized source record. |
| 2. Context Linking | Links activity to an employee and project, or flags uncertain mappings. |
| 3. Task Status | Classifies work as completed, in progress, blocked, pending, or unknown. |
| 4. Evidence Verification | Marks GitHub commits/merged PRs as stronger evidence and messages as claims. |
| 5. Blocker Detection | Detects explicit dependencies, delays, and blockers. |
| 6. Reporting | Builds activity, project, evidence, and blocker summaries. |
| 7. Manager Agent | Plans, retrieves evidence, makes a policy decision, creates an approval-gated follow-up draft, and saves an audit record. |

## How it works

```mermaid
flowchart LR
    A[Authorized Gmail / GitHub / Slack / Documents] --> B[Read-only local ingestion]
    B --> C[Activity Extraction]
    C --> D[Context Linking]
    D --> E[Task Status]
    E --> F[Evidence Verification]
    F --> G[Blocker Detection]
    G --> H[(Local SQLite evidence store)]
    H --> I[Detect AI Assistant]
    H --> J[Manager Agent]
    H --> K[Dashboard and Reports]
```

## End-to-end workflow

1. A manager connects an authorized source such as a work Gmail account, GitHub repository, Slack channel, or document.
2. Detect AI reads the selected source in read-only mode and saves only unseen records locally.
3. The ingestion workflow extracts activity, links context, updates task status, verifies evidence, and detects blockers.
4. The dashboard refreshes from the local evidence store.
5. A manager asks the Assistant a normal question or starts a formal Manager Review.
6. The answer includes task status and source-level evidence. Weak proof is never promoted to a confirmed result.
7. The manager can download a structured report or inspect the audit trail.

## Example manager questions

- `What did Dilraj complete this week?`
- `Which projects are blocked right now?`
- `Kis project mein pending work sabse zyada hai?`
- `Verify whether Dilraj completed API validation.`
- `Rahul ne kya update diya hai?`


## Screens and workflows

- **Dashboard** - live project pulse, evidence signals, risk radar, and a people-directory shortcut.
- **Detect AI Assistant** - direct evidence-backed answers. Repeated questions are cached locally for faster response.
- **Manager Review** - formal verification with plan, evidence, decision, audit trail, and optional draft follow-up.
- **Activity Timeline** - filter local records by person, project, source, and live/demo data scope.
- **Reports** - structured PDF/CSV task register, evidence register, blocker list, and summary.
- **Integrations** - Gmail, GitHub, Slack, and documents.

## Security and guardrails

- Gmail uses the `gmail.readonly` OAuth scope.
- GitHub and Slack connectors are read-only.
- Detect AI never sends, deletes, archives, or edits Gmail/Slack messages.
- Manager follow-ups are drafts only. Even an approved draft is recorded as `APPROVED_NOT_SENT`.
- API tokens, OAuth secrets, local tokens, uploads, and the local SQLite database are excluded from Git using `.gitignore`.
- Guardrail validation blocks prompt-injection patterns, secret-access requests, unsafe external write requests, malformed records, and uncited/fake-link AI output.
- All records and evidence stay on the local machine. Optional Ollama inference runs on localhost; no cloud LLM is required.
- Uncertain employee/project mappings are flagged for review instead of silently treated as fact.

## Requirements

- Windows 10/11
- Python 3.11 or 3.12
- Optional: [Ollama](https://ollama.com/) with a local model for richer natural-language summaries

## Quick start

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\setup_windows.ps1
.\run_windows.ps1
```

Open `http://localhost:8501`.

### First run, step by step

1. Open PowerShell in the project folder.
2. Run the setup command once:

   ```powershell
   Set-ExecutionPolicy -Scope Process Bypass
   .\setup_windows.ps1
   ```

3. Start the application:

   ```powershell
   .\run_windows.ps1
   ```

4. Open `http://localhost:8501` in your browser.
5. Add people and projects from the Dashboard/People directory and Projects screen.
6. Open **Integrations** to connect an authorized data source.
7. Check **Activity Timeline** with **Live connected data** selected.
8. Use **Detect AI Assistant** to ask a question or run a formal Manager Review.

### Run without setup scripts

If dependencies are already installed, run:

```powershell
C:\Users\Dilra\anaconda3\python.exe -m streamlit run app.py
```

To stop the app, press `Ctrl + C` in the PowerShell window.

Run tests:

```powershell
python -m pytest -q
```

## Configuration

Copy `.env.example` to `.env` and add only the integrations you choose to authorize.

```env
WORKPULSE_DATABASE_URL=sqlite:///workpulse.db
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=

# Gmail read-only OAuth client path. Do not commit this file.
GOOGLE_CLIENT_SECRETS=client_secret.json

# Optional GitHub read-only token and explicitly authorized repositories.
GITHUB_TOKEN=
GITHUB_REPOSITORIES=owner/repository

# Optional Slack read-only bot token and manager-authorized channels.
SLACK_BOT_TOKEN=
SLACK_CHANNEL_IDS=

# Automatic polling is local and read-only. Gmail requires a narrow work filter.
WORKPULSE_AUTO_SYNC_ENABLED=true
WORKPULSE_AUTO_SYNC_MINUTES=15
WORKPULSE_GMAIL_SENDER=
WORKPULSE_GMAIL_SUBJECT=WorkPulse

# Keep false for real-company use. Enable only when you explicitly want synthetic records.
WORKPULSE_SEED_DEMO=false
```

> Never commit `.env`, `client_secret.json`, `tokens/`, `workpulse.db`, or real uploads.

## Connecting real data safely

1. Add employees in the People directory using their work email addresses.
2. Add relevant projects.
3. Connect Gmail, GitHub, Slack, or documents from **Integrations**.
4. Use a narrow Gmail sender/subject filter for work mail.
5. Review imported data in **Activity Timeline** using **Live connected data**.
6. Ask a normal Assistant question or run a formal Manager Review.

Gmail/Slack messages are treated as work claims. A GitHub commit or merged pull request is stronger completion evidence. If proof is weak, Detect AI returns a cautious result instead of inventing confirmation.

### Real-data test checklist

1. Add your own work email in the People directory.
2. Create a real project with the same words used in your commits or work updates.
3. Import a narrowly filtered work email or an authorized GitHub repository.
4. Confirm the record appears in **Activity Timeline** under **Live connected data**.
5. Ask the Assistant for the latest work update.
6. Run a formal verification question.
7. For a `CONFIRMED` completion result, use a real GitHub commit or merged PR as supporting evidence.

## Demo video outline

Suggested duration: 2-3 minutes.

1. Introduce Detect AI as a multi-agent work-intelligence system.
2. Show the live dashboard and risk radar.
3. Show read-only authorized integrations.
4. Open the activity timeline and source-level evidence.
5. Ask the Detect AI Assistant a work question.
6. Run a Manager Review and show the seven-agent plan, evidence, and decision.
7. Download the structured PDF report.
8. Close with local-first privacy, guardrails, and no auto-send policy.

Use only synthetic or explicitly authorized work data in recordings. Do not show personal email contents, OAuth files, tokens, or local database files.

## Demo video publishing

Demo videos are intentionally kept out of the source repository so the codebase stays lightweight. Publish the privacy-reviewed recording as a GitHub Release asset, YouTube video, or Google Drive link, then add its public URL here.

**Watch the Detect AI demo:** [Google Drive video](https://drive.google.com/file/d/1Oga9V_9gCjBDTRKpLmpnAn7ytPzVkAFb/view?usp=sharing)

Before publishing a recording, verify that it does not show:

- Gmail inbox content or personal email addresses
- OAuth files, API tokens, `.env`, or local database files
- VS Code Explorer folders containing secret filenames
- Unauthorized employee, customer, or project information

## Project structure

```text
workpulse/
  agents/
    roles/                 # Agents 1-6
    graphs/                # LangGraph workflows
    manager.py             # Agent 7 policy and audit flow
  connectors/              # Gmail, GitHub, Slack, documents
  auto_sync.py             # Read-only scheduled polling
  guardrails.py            # Input, record, and output validation
  reports.py               # Structured PDF/CSV reporting
  sync.py                  # Deduplicated ingestion pipeline
app.py                     # Streamlit application
tests/                     # Automated test suite
```

## Current limitations

- This is a local application; it does not yet include company SSO, RBAC, or an encrypted production token vault.
- Auto-sync runs while the local application/browser session is active.
- Project mapping depends on source text containing enough project context.
- A real production rollout should add access controls, retention rules, monitoring, and a secrets manager.

## License

Choose and add a license before publishing publicly.
