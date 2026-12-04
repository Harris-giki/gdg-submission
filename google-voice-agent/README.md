# Rahbar on Google's Gemini Live API

This folder is an alternative voice pipeline for Rahbar, built on **Google's Gemini Live API** instead of LiveKit + OpenAI. It is self-contained: the original LiveKit agent in [`../backend`](../backend) and the web app in [`../frontend`](../frontend) are unchanged and still work as before.

Use it when you want Rahbar's whole voice stack on Google:

- **Gemini API** with a Google AI Studio key, or
- **Vertex AI** on a Google Cloud project, billed to your Google Cloud credits.

## Why Gemini Live instead of LiveKit

The LiveKit version chains four separate pieces: a LiveKit room, OpenAI speech-to-text, an OpenAI LLM and OpenAI text-to-speech, plus a Silero VAD model for turn-taking. Gemini Live replaces all of them with **one native-audio model over one WebSocket**:

| | LiveKit pipeline (`backend/`) | Gemini Live pipeline (this folder) |
|---|---|---|
| Transport | LiveKit Cloud room (WebRTC) | One WebSocket: browser ↔ this server ↔ Gemini Live |
| Speech-to-text | `gpt-4o-transcribe` | Native audio input to Gemini |
| Reasoning and tools | `gpt-5.4-mini` | Gemini, with function calling |
| Text-to-speech | `gpt-4o-mini-tts` | Native audio output from Gemini (prebuilt voice `Charon`) |
| Turn-taking and barge-in | Silero VAD | Gemini's built-in voice activity detection |
| Captions | LiveKit transcription | Gemini input and output audio transcription |
| Accounts needed | LiveKit Cloud + OpenAI | One Google key or Google Cloud project |

Because the model hears the user's audio directly, nothing is lost converting speech to text first. Tone, hesitation and mixed Urdu/English amounts ("ایک لاکھ بیس ہزار", "1,20,000") all reach the model as spoken.

## What stays the same

- **Same interview.** `prompt.py` is the system prompt from `backend/src/agent_utils/default_agent.py`: Urdu first, Pashto fallback, and the same questions in IRIS form order.
- **Same tools.** `rahbar_tools.py` declares `check_wealth_reconciliation`, `trigger_tax_automation_with_user_data` and `trigger_tax_automation_with_prefilled_data` with the same parameters, and runs the same IRIS wealth-reconciliation formula.
- **Same hand-off.** A filing tool produces the same `tax_data` and sends the same `automation_trigger` message that the LiveKit agent publishes on its data channel. It can then start the existing **IRIS automation server** (`backend/src/run_automation_server.py`) directly. CAPTCHA, live screenshots, review, and Submit or Keep as draft all work as before.

## Architecture

```
┌──────────────────────────┐  PCM16 16 kHz mic audio   ┌────────────────────────────┐   Live API   ┌──────────────────────┐
│ Browser (static/)        │ ─────────── ws ─────────▶ │ server.py (FastAPI)        │ ───────────▶ │ Gemini Live          │
│ - mic → AudioWorklet     │                           │ - one Live session a call  │              │ native-audio model:  │
│ - speaker (24 kHz)       │ ◀──── PCM16 24 kHz ────── │ - runs the tool calls      │ ◀─────────── │ hears, reasons,      │
│ - live RTL captions      │ ◀── captions / events ─── │   (rahbar_tools.py)        │  audio,      │ calls tools, speaks  │
│ - IRIS progress, CAPTCHA │                           │                            │  captions,   └──────────────────────┘
│   and Submit/Draft       │ ── /api/automation/* ───▶ │ - relays to automation ────┼──┐ tool calls
└──────────────────────────┘                           └────────────────────────────┘  │
                                                                                        ▼
                                                        backend/src/automation (FastAPI + Playwright) ──▶ FBR IRIS
```

### Files

| File | What it does |
|---|---|
| `server.py` | FastAPI app. `/ws` bridges one voice call to a Gemini Live session, runs the tools and starts the automation. `/api/automation/*` relays progress, CAPTCHA and decision to the automation server. `/` serves the test client. |
| `prompt.py` | Rahbar's system instruction and the greeting kickoff |
| `rahbar_tools.py` | Gemini function declarations, plus the code that runs them (reconciliation check, IRIS data shaping) |
| `static/` | A small browser client: mic capture, playback, captions, the IRIS progress panel |
| `tax_filing_data.json` | Demo figures for "use the default data" (saves a draft only) |
| `tests/` | Offline tests: tools, declarations, and a full WebSocket call against a fake Gemini session |
| `Dockerfile` | Container for **Cloud Run** |

## Run it locally

Requires Python 3.11–3.13.

```bash
cd google-voice-agent
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then fill in ONE of the two options below
python server.py              # http://localhost:8080
```

Open http://localhost:8080, click **Start call**, allow the microphone, and Rahbar greets you in Urdu. Say *"پہلے سے محفوظ معلومات استعمال کریں"* (use the saved data) for the quick demo, or answer the questions for the full flow. To test without a microphone, use the text box that appears during the call.

### Option A: Gemini API key (quickest)

1. Create a key at https://aistudio.google.com/apikey.
2. In `.env`, set `GEMINI_API_KEY=...`

The default model is `gemini-3.1-flash-live-preview`.

### Option B: Vertex AI (Google Cloud credits)

```bash
gcloud auth application-default login
gcloud services enable aiplatform.googleapis.com --project <your-project-id>
```

In `.env`:

```
GOOGLE_GENAI_USE_VERTEXAI=true
GOOGLE_CLOUD_PROJECT=<your-project-id>
GOOGLE_CLOUD_LOCATION=us-central1
```

The default model is `gemini-live-2.5-flash-native-audio`. Live models are served from regional endpoints, so don't use `global`.

Live models differ between the Gemini API and Vertex AI. To use another one, set `GEMINI_LIVE_MODEL`. Check https://ai.google.dev/gemini-api/docs/models or the Vertex AI Model Garden for the current list.

### Connect it to the IRIS automation

1. Start the existing automation server from `backend/`, exactly as in the [main README](../README.md#2-backend-voice-agent--automation-server): `python src/run_automation_server.py`. It runs on port 8000.
2. In this folder's `.env`, set `AUTOMATION_SERVER_URL=http://localhost:8000` and the same `AUTOMATION_API_KEY` as `backend/.env`.
3. On the call page, enter the **IRIS email** of a user who signed up in the Rahbar web app. The automation server looks up that user's IRIS credentials by this email.

When Rahbar calls a filing tool, the call ends and the page shows the IRIS progress, live screenshots, the CAPTCHA box and the Submit / Keep as draft review. Without `AUTOMATION_SERVER_URL`, the call still runs end to end and the page shows the `tax_data` that would be filed.

## Deploy to Google Cloud Run

```bash
cd google-voice-agent
gcloud run deploy rahbar-gemini-voice \
  --source . --region us-central1 --allow-unauthenticated \
  --set-env-vars GOOGLE_GENAI_USE_VERTEXAI=true,GOOGLE_CLOUD_PROJECT=<project>,GOOGLE_CLOUD_LOCATION=us-central1,AUTOMATION_SERVER_URL=<automation-url> \
  --timeout 3600 --session-affinity
```

On Cloud Run the service account authenticates to Vertex AI, so no key is stored. Give it the **Vertex AI User** role. `--timeout 3600` keeps long calls open, and `--session-affinity` keeps a caller on one instance. Cloud Run serves HTTPS, which browsers require for microphone access.

## Test

```bash
pip install pytest
python -m pytest -q tests
```

The tests run offline. They check the reconciliation maths, the tool declarations and the tool outputs. They also run a full WebSocket call (greeting audio, captions, a tool call, `automation_trigger`, end of call) against a scripted stand-in for Gemini Live. A real call needs a key or a Google Cloud project, as described above.

## Keeping the LiveKit frontend instead

If you'd rather keep the existing Next.js + LiveKit frontend and only move the model to Google, LiveKit Agents has a Gemini Live plugin (`livekit-plugins-google`, `google.realtime.RealtimeModel`). It can replace the STT, LLM and TTS trio in `backend/src/agent.py` while the room and frontend stay the same. This folder takes the fully-Google route instead: no LiveKit at all.
