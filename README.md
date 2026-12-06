# Rahbar (رہبر): File your Pakistani tax return by talking

> **DevFest Pakistan 2026 Buildathon, theme: *Agents of Change***
> A voice AI agent that turns filing an FBR income tax return from a slow, English-only, error-prone form into a short conversation in **Urdu or Pashto**. The agent checks your numbers and then fills the return on the official **FBR IRIS** portal for you.

| | |
|---|---|
| **Demo video** | _add link_ |
| **Live app** | **https://rahbar.vercel.app** |
| **Category fit** | Agents of Change · **Best Local Solution** · **Accessibility & Inclusion** |
| **Agent type** | Single tool-using **voice agent** (speech in, speech out) that drives a browser-automation executor, with a human approval step before anything is submitted |
| **Google AI** | Callers can pick **Google voice** (Gemini Live) instead of OpenAI. See [Google voice (Gemini Live)](#google-voice-gemini-live) |

---

## The problem: a process that is slow, manual and error-prone

Every year millions of Pakistanis need to file an income tax return to become an *active taxpayer*. Being on the **Active Taxpayer List** affects withholding tax on banking, property, vehicles and mobile usage. Filing today means:

- **An English-only portal.** FBR IRIS is a dense web form in English, full of tax jargon and field codes. A large share of the people who must file are more comfortable in Urdu, Pashto or another regional language.
- **Hidden validation rules.** IRIS rejects a return unless the wealth statement reconciles: *inflows − outflows − increase in net assets = 0*. Most people only find out after they submit, and then don't know which figure to fix.
- **Paying a middleman.** Many salaried people pay a tax consultant just to type their numbers into IRIS. The consultant also needs their portal password.
- **Accessibility barriers.** People with limited literacy, low vision or little experience with computers are effectively locked out.

## The agent-powered version

Rahbar replaces the form, the jargon and the middleman with an agent you can **talk to**.

| | Today (manual IRIS filing) | With Rahbar |
|---|---|---|
| Interface | English web form with field codes | Natural voice conversation in **Urdu**, with automatic switch to **Pashto** |
| Who can do it | Computer-literate, English-reading users or a paid consultant | Anyone who can speak. No typing beyond a one-time sign-up and a CAPTCHA |
| Error checking | IRIS rejects the return after you submit | The agent runs IRIS's **wealth reconciliation** check *during* the call and helps you fix the gap |
| Data entry | Manual, field by field | The agent hands structured data to a browser executor that fills the 114(1) return on IRIS |
| Control | The consultant holds your password and submits | You see live screenshots, review IRIS's own tax calculation, and only **you** press Submit |

### How it works end to end

1. **Sign up and call.** The user signs up, presses **File Tax Returns**, picks OpenAI or Google voice, and starts a voice call in the browser.
2. **Interview.** The agent greets the user in Urdu and asks for income sources, salary components, Zakat and tuition deductions, assets, liabilities, last year's net assets, remittances and expenses. It asks one question at a time, in the same order as the IRIS form, and confirms each answer back. If the user speaks Pashto, the agent replies entirely in Pashto.
3. **Validate.** The agent calls its `check_wealth_reconciliation` tool. If the wealth statement does not balance, it explains the gap in plain Urdu, asks which figure to correct, and checks again until the gap is zero.
4. **Confirm.** The agent reads back a spoken summary and asks for explicit confirmation.
5. **Act.** The agent calls `trigger_tax_automation_with_user_data`. This sends structured return data over the LiveKit data channel and ends the call.
6. **File.** A Playwright executor opens FBR IRIS, logs in with the user's IRIS credentials, fills the return and saves a draft. Live screenshots and progress stream to the user's screen.
7. **Human approval.** The user types the IRIS CAPTCHA inside Rahbar, reviews IRIS's own tax computation and unreconciled amount, and chooses **Submit** or **Keep as draft**.

---

## Why agents, and not just a better form

- **The agent does the reasoning a consultant would do.** It decides which questions apply, skips the ones that don't, maps loose spoken answers ("ایک لاکھ بیس ہزار", "1,20,000", "none") to clean whole-rupee amounts, and resolves validation failures by asking follow-up questions.
- **Tools put it in charge of real work.** The agent decides *when* the data is complete and valid, then calls tools to check and file the return. The browser executor is the agent's hands on a government portal that has no public API.
- **Voice removes the literacy and language barrier,** which no redesign of a web form can do.
- **One well-built agent, not a pile of them.** The buildathon notes that some problems are best solved by a single good agent. Rahbar uses one conversational agent with focused tools and a strict human approval step.

## Judging criteria at a glance

| Criterion | How Rahbar addresses it |
|---|---|
| **Idea & Uniqueness** | Brings agents to a real, recurring, nationwide chore that today depends on paid intermediaries. Voice-first filing in Urdu and Pashto on the official FBR portal. |
| **End-to-End Functionality** | Covers the whole path from sign-up through the voice interview, reconciliation check, IRIS login, form filling and draft save, to user-approved submission. Nothing stops at a mock-up. |
| **UI/UX** | Speak instead of type. Live on-screen captions of the conversation, a progress screen with real IRIS screenshots, an in-app CAPTCHA box, a clear tax review, and Submit / Keep as draft buttons. Light and dark themes. |
| **Shippability** | Live at [rahbar.vercel.app](https://rahbar.vercel.app). Next.js frontend, Python voice agent on LiveKit Cloud, Dockerised FastAPI + Playwright automation server, MongoDB for users and automation stats. Deployment configs (Dockerfiles, `railway.json`) are in the repo. |
| **Use of Agents** | A multimodal **voice agent** (speech-to-text, LLM with tool calling, text-to-speech) that validates data with tools and triggers a browser-automation executor. Human in the loop before any irreversible action. |
| **Local Solution award** | Built specifically for Pakistan's FBR IRIS 114(1) return and wealth statement, in Urdu and Pashto. |
| **Accessibility & Inclusion award** | Usable by people who cannot read English, have limited literacy, or find dense web forms hard to use. Live captions (right-to-left for Urdu and Pashto, announced to screen readers) support users who are hard of hearing. |

## Safety and trust by design

- **Nothing is submitted without the user.** Real filings pause at a review step and are submitted only after the user presses **Submit**. With no answer within 15 minutes, the return stays a draft.
- **Demo mode only ever saves a draft.**
- **The user sees what the agent does,** through live screenshots of the IRIS browser.
- **No tax data in logs.** Server logs record method, path and status only, never request bodies.
- **Credentials protected at rest.** Login passwords are stored only as salted scrypt hashes. IRIS passwords are encrypted with AES-256-GCM and decrypted only by the automation server at login time.
- **Scoped automation.** Items that IRIS needs extra identifiers for (bank IBAN, vehicle registration, property details, inheritance, gifts) are collected but flagged for the user to add on IRIS. The agent never guesses them.

---

## Architecture

```
┌────────────────────────┐   voice (WebRTC)   ┌──────────────────────────┐
│  frontend/  (Next.js)  │◀──────────────────▶│  LiveKit Cloud room      │
│  - login / signup      │                    │                          │
│  - voice call UI       │                    │  backend/src/agent.py    │
│  - automation progress │◀── data message ───│  voice agent: STT + LLM  │
│  - API routes          │  "automation_      │  with tools + TTS        │
└──────────┬─────────────┘   trigger"         └──────────────────────────┘
           │ /api/automation (relay)
           ▼
┌────────────────────────────────┐        ┌───────────────────────────┐
│ backend/src/automation/        │──────▶ │ FBR IRIS portal           │
│ FastAPI + Playwright (Chromium)│        │ iris.fbr.gov.pk           │
└──────────┬─────────────────────┘        └───────────────────────────┘
           │
           ▼
      MongoDB (users: login + IRIS credentials, automation stats)
```

The system runs as three processes:

| Process | Folder | Command | Port |
|---|---|---|---|
| Web app | `frontend/` | `pnpm dev` | 3000 |
| Voice agent | `backend/` | `python src/agent.py dev` | (connects out to LiveKit) |
| Automation server | `backend/` | `python src/run_automation_server.py` | 8000 |

### The agent's tools

| Tool | File | What it does |
|---|---|---|
| `check_wealth_reconciliation` | `backend/src/agent_utils/automation_trigger.py` | Runs IRIS's reconciliation formula on the collected figures and returns the gap for the agent to resolve with the user |
| `trigger_tax_automation_with_user_data` | same | Structures the answers into the IRIS 114(1) sections and starts filing |
| `trigger_tax_automation_with_prefilled_data` | same | Demo path that uses sample figures and saves a draft only |

### How the pieces talk

- **Voice → automation:** the trigger tools send an `automation_trigger` message over the LiveKit data channel (topic `automation`) and end the call.
- **Frontend → automation server:** `frontend/app/api/automation/route.ts` relays `start`, `captcha_answer` and `decision` to FastAPI. The UI polls `GET /api/automation?sessionId=…` for progress, the CAPTCHA, the review and screenshots.
- **Automation → IRIS:** `backend/src/automation/iris_portal.py` holds every IRIS URL, selector and field code. If FBR changes the form, update it there.

## Folder layout

```
Rahbar-gdg-hackathon/
├── README.md
├── google-voice-agent/       Standalone Gemini Live experiment (the main app's Google voice is in backend/)
├── frontend/                 Next.js 16 + React 19 + Tailwind 4 web app
│   ├── app/api/              server routes: auth, LiveKit token, automation relay
│   ├── components/           UI (login, signup, voice session, automation progress)
│   ├── lib/                  MongoDB client, tax-data types, demo data
│   └── .env.example          frontend env template
└── backend/                  Python 3.11–3.13
    ├── src/agent.py          LiveKit voice agent entry point
    ├── src/agent_utils/      agent prompt (default_agent.py), tools, demo tax data
    ├── src/automation/       FastAPI server + IRIS Playwright automation
    ├── src/db.py             MongoDB access
    ├── Dockerfile            container for the voice agent (LiveKit Cloud)
    ├── Dockerfile.automation container for the automation server (Railway/Render)
    └── .env.example          backend env template
```

---

## Google voice (Gemini Live)

When the user presses **File Tax Returns**, Rahbar asks which voice to use:

- **OpenAI voice:** three models in a row: `gpt-4o-transcribe` (speech-to-text), `gpt-5.4-mini` (LLM) and `gpt-4o-mini-tts` (voice).
- **Google voice:** one **Gemini Live** native-audio model (`gemini-3.1-flash-live-preview`) hears the caller, reasons, calls Rahbar's tools and speaks back in Urdu or Pashto.

Both run inside the same LiveKit agent (`backend/src/agent.py`), with the same interview, the same tools (`check_wealth_reconciliation`, `trigger_tax_automation_with_user_data`) and the same hand-off to the IRIS automation server. The choice travels with the call as the LiveKit participant attribute `voice_provider`, and the agent builds the matching session. The Google path lives in `backend/src/agent_utils/google_voice.py` and uses `livekit-plugins-google`.

- **Credentials:** Rahbar runs Google voice on the **Gemini API** with a key from Google AI Studio (`GOOGLE_API_KEY`). The code also supports **Vertex AI** (`GOOGLE_CLOUD_PROJECT` plus a service-account key in `GOOGLE_CREDENTIALS_JSON`) for a project with billing enabled. No Google Cloud credits were spent: the credit we had expired before we could use it.
- **Fallback:** if no Google credentials are set, a caller who picks Google voice is served by OpenAI instead, so the call still works.

[`google-voice-agent/`](google-voice-agent/README.md) is an earlier standalone experiment: a Gemini Live server with its own web page and a Dockerfile for **Cloud Run**, without LiveKit. The main app uses the integrated option above.

---

## Run it locally

### Prerequisites

| Tool | Version | Notes |
|---|---|---|
| Node.js | 20+ | |
| pnpm | 9 | `corepack enable` installs it (the version is pinned in `package.json`) |
| Python | **3.11–3.13** | 3.13 recommended (the Dockerfiles use it). Python 3.14+ is not tested. |
| MongoDB | any | Local via Docker, or a free MongoDB Atlas cluster |

You also need:

- A **LiveKit Cloud** project (free tier): `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`. Create one at https://cloud.livekit.io.
- An **OpenAI API key**. The voice agent uses `gpt-4o-transcribe` (speech-to-text), `gpt-5.4-mini` (LLM) and `gpt-4o-mini-tts` (voice). Models are configured in `backend/src/agent_utils/default_agent.py`.
- *(Optional)* A **Gemini API key** from https://aistudio.google.com/apikey for the Google voice option. Without it, Google voice falls back to OpenAI.
- *(Optional)* An **FBR IRIS account** (CNIC + password), only if you want the automation to log in to the real portal.

### 1. MongoDB

```bash
docker run -d --name rahbar-mongo -p 27017:27017 mongo:7
```

The connection string is then `mongodb://localhost:27017`. With Atlas, use your `mongodb+srv://...` string instead. Collections and indexes are created automatically.

### 2. Backend (voice agent + automation server)

```bash
cd backend
python3.13 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium          # browser used for IRIS automation

cp .env.example .env                 # then fill in the values (see table below)
python src/agent.py download-files   # one-time: downloads VAD / noise-cancellation models
```

Start the two backend processes in **two terminals**, both from `backend/` with the venv active:

```bash
# Terminal A: voice agent (registers with your LiveKit project and waits for calls)
python src/agent.py dev

# Terminal B: automation server (http://localhost:8000, docs at /docs, health at /health)
python src/run_automation_server.py
```

### 3. Frontend

```bash
cd frontend
pnpm install                         # exact versions from pnpm-lock.yaml
cp .env.example .env.local           # then fill in the values
pnpm dev                             # http://localhost:3000
```

### 4. Try it

1. Open http://localhost:3000 and **Sign up**. Enter a name, email, a 13-digit CNIC, phone and password. The IRIS email and password fields are the credentials the automation uses to log in to FBR IRIS. Then **log in**.
2. Click **Start call** and allow microphone access. Rahbar greets you in Urdu.
3. Pick a path:
   - **Fast demo:** say *"پہلے سے محفوظ معلومات استعمال کریں"* or *"use the default data"*. The agent uses the sample figures in `backend/src/agent_utils/tax_filing_data.json`, and the automation saves a **draft only**.
   - **Full flow:** answer the questions. The agent checks the wealth reconciliation, reads back a summary and asks for confirmation.
4. The call ends and the **automation progress** screen opens. It shows live screenshots of the IRIS browser and a CAPTCHA box, followed by a review of IRIS's tax computation with *Submit* / *Keep as draft* buttons.

> **No IRIS account?** You can still demo the full voice conversation and the progress UI. The automation will stop at the IRIS login step and report an error.

## Environment variables

The repository ships with **no credentials**. Copy the `.env.example` templates and add your own keys.

### `frontend/.env.local`

| Variable | Required | Description |
|---|---|---|
| `LIVEKIT_URL` | yes | `wss://<project>.livekit.cloud` |
| `LIVEKIT_API_KEY` / `LIVEKIT_API_SECRET` | yes | Used to mint room tokens in `app/api/connection-details` |
| `MONGODB_CONNECTION_STRING` | yes | Used for login and signup |
| `MONGODB_DATABASE_NAME` | no | Default `users_auth` |
| `BACKEND_AUTOMATION_URL` | yes | Automation server URL; default `http://localhost:8000` |
| `AUTOMATION_API_KEY` | no | Shared secret sent to the automation server; must match the backend value |
| `IRIS_ENCRYPTION_KEY` | in production | Base64 of 32 bytes. Encrypts IRIS passwords at signup; must match the backend value. Without it, local development stores them unencrypted with a warning. |

### `backend/.env`

| Variable | Used by | Description |
|---|---|---|
| `OPENAI_API_KEY` | voice agent | STT, LLM and TTS (OpenAI voice) |
| `GOOGLE_API_KEY` | voice agent | Gemini Live for the Google voice option (optional) |
| `LIVEKIT_URL` / `LIVEKIT_API_KEY` / `LIVEKIT_API_SECRET` | voice agent | Same project as the frontend |
| `MONGODB_CONNECTION_STRING` | automation | Reads the user's IRIS credentials and records automation stats |
| `MONGODB_DATABASE_NAME` | automation | Default `users_auth` |
| `ALLOWED_ORIGINS` | automation | CORS origins, comma-separated |
| `FRONTEND_URL` | automation | Default `http://localhost:3000` |
| `AUTOMATION_API_KEY` | automation | If set, every `/api/automation/*` call must send the matching `X-Rahbar-Key` header |
| `IRIS_ENCRYPTION_KEY` | automation | Base64 of 32 bytes. Decrypts IRIS passwords; must match the frontend value. Generate with `python -c "import os,base64;print(base64.b64encode(os.urandom(32)).decode())"` |
| `IRIS_HEADLESS` | automation | Keep `false`, because FBR blocks headless Chromium |

## Deploying

- **Frontend:** Vercel, with the root directory set to `frontend/`. Add the variables from `frontend/.env.example`.
- **Automation server:** Railway or Render, with the root directory set to `backend/`. These use `Dockerfile.automation` and `railway.json`. The container starts Xvfb so Chromium runs headed, which IRIS requires. Health check: `/health`.
- **Voice agent:** LiveKit Cloud. From `backend/`, run `lk agent create`, which generates a `livekit.toml` for your project and builds from `Dockerfile`. Then set the secrets with `lk agent secret set --from-file .env`.

Point `BACKEND_AUTOMATION_URL` on the frontend at the deployed automation server, and set the same `AUTOMATION_API_KEY` and `IRIS_ENCRYPTION_KEY` on both.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Call connects but the agent never speaks | Is `python src/agent.py dev` running, with the **same** LiveKit project and keys as the frontend? Is `OPENAI_API_KEY` set? |
| `Missing MONGODB_CONNECTION_STRING` | Create `backend/.env` / `frontend/.env.local` from the `.env.example` files |
| Automation never starts / 502 from `/api/automation` | Is the automation server running on `BACKEND_AUTOMATION_URL`? Check `curl localhost:8000/health` |
| IRIS shows "Web Page Blocked" | FBR blocks headless browsers and some datacenter IPs. Run the automation server on a machine with a display and keep `IRIS_HEADLESS=false`. Test with `GET /api/automation/iris-check`. |
| `pip install` fails building wheels | Use Python 3.11–3.13, not 3.14+ |
| 401 `Invalid or missing X-Rahbar-Key` | `AUTOMATION_API_KEY` must be identical in both `.env` files (or empty in both) |

## Known limitations

This is a buildathon build, and these are next on the list before handling real taxpayers at scale:

- Sessions are kept in the browser after login; server-side sessions or JWTs are next.
- Only the salaried-individual path of the 114(1) return is automated. Business income and rental schedules are collected as income sources but not filled.
- Automation depends on IRIS's current page structure. All selectors live in one file so they are quick to update.

## Tech stack

Next.js 16 · React 19 · Tailwind CSS 4 · LiveKit Agents 1.8 (Python) · OpenAI (gpt-4o-transcribe, gpt-5.4-mini, gpt-4o-mini-tts) · Google Gemini Live · Silero VAD · FastAPI · Playwright · MongoDB · Docker

## Team

Built by **Muhammad Haris** for the DevFest Pakistan 2026 Buildathon by Google Developer Group Live Pakistan.
