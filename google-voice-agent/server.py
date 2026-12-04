"""Rahbar voice agent on Google's Gemini Live API.

A drop-in alternative to the LiveKit + OpenAI pipeline in backend/. One Gemini Live session does
speech recognition, reasoning with tool calls and speech synthesis natively, so there is no LiveKit
room, no separate STT/TTS and no VAD model to run.

    browser mic (PCM16 16 kHz) ──ws──▶ this server ──Gemini Live──▶ Gemini (native audio)
    browser speaker ◀──ws── PCM16 24 kHz ◀───────────────┘
    tool calls run here; a filing tool sends `automation_trigger` (same payload as the LiveKit data channel)
    and, if AUTOMATION_SERVER_URL is set, starts the existing IRIS automation server directly.

Run:  uvicorn server:app --port 8080   then open http://localhost:8080
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
import uuid
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from google import genai
from google.genai import types

from prompt import KICKOFF, SYSTEM_INSTRUCTION
from rahbar_tools import TOOLS, run_tool

load_dotenv()
log = logging.getLogger("rahbar.gemini")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

USE_VERTEX = os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "").lower() in ("1", "true", "yes")
# Live models are backend-specific: the Gemini API (AI Studio key) and Vertex AI serve different ones
DEFAULT_MODEL = "gemini-live-2.5-flash-native-audio" if USE_VERTEX else "gemini-3.1-flash-live-preview"
MODEL = os.getenv("GEMINI_LIVE_MODEL", DEFAULT_MODEL)
VOICE = os.getenv("GEMINI_VOICE", "Charon")  # a male prebuilt voice
AUTOMATION_URL = os.getenv("AUTOMATION_SERVER_URL", "").rstrip("/")
AUTOMATION_KEY = os.getenv("AUTOMATION_API_KEY", "")
IN_RATE, OUT_RATE = 16000, 24000

app = FastAPI(title="Rahbar · Gemini Live voice agent")
STATIC = Path(__file__).with_name("static")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

_client: genai.Client | None = None


def client() -> genai.Client:
    """Reads GEMINI_API_KEY / GOOGLE_API_KEY, or GOOGLE_GENAI_USE_VERTEXAI + GOOGLE_CLOUD_PROJECT + GOOGLE_CLOUD_LOCATION."""
    global _client
    if _client is None:
        _client = genai.Client()
    return _client


def live_config() -> types.LiveConnectConfig:
    return types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        system_instruction=SYSTEM_INSTRUCTION,
        tools=TOOLS,
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=VOICE))),
        # Captions for both sides of the call (shown on screen, right-to-left for Urdu and Pashto)
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        # Gemini's own voice activity detection handles turn-taking and barge-in
        realtime_input_config=types.RealtimeInputConfig(
            automatic_activity_detection=types.AutomaticActivityDetection(silence_duration_ms=700)),
        # Long interviews: let Gemini compress old context instead of ending the session
        context_window_compression=types.ContextWindowCompressionConfig(sliding_window=types.SlidingWindow()),
    )


async def start_automation(session_id: str, tax_data: dict, email: str, seconds: int) -> dict:
    """Hand the return to the existing IRIS automation server (backend/src/automation/server.py)."""
    async with httpx.AsyncClient(timeout=30) as http:
        r = await http.post(f"{AUTOMATION_URL}/api/automation/start", headers={"X-Rahbar-Key": AUTOMATION_KEY},
                            json={"sessionId": session_id, "taxData": tax_data, "userEmail": email,
                                  "timeToAutomation": seconds})
        return {"status": r.status_code, **(r.json() if r.content else {})}


@app.websocket("/ws")
async def call(ws: WebSocket):
    """One voice call. Binary frames are audio; text frames are JSON control/events."""
    await ws.accept()
    hello = json.loads(await ws.receive_text())  # {"type": "start", "email": "..."} (email optional)
    email = (hello.get("email") or "").strip()
    session_id = f"gemini-{uuid.uuid4()}"
    started = time.time()
    trigger: dict = {}
    done = asyncio.Event()

    async def send(event: dict):
        try:
            await ws.send_text(json.dumps(event, ensure_ascii=False))
        except Exception:
            pass

    try:
        async with client().aio.live.connect(model=MODEL, config=live_config()) as session:
            await send({"type": "ready", "sessionId": session_id, "model": MODEL})
            await session.send_client_content(
                turns=types.Content(role="user", parts=[types.Part(text=KICKOFF)]), turn_complete=True)

            async def upstream():
                while not done.is_set():
                    msg = await ws.receive()
                    if msg["type"] == "websocket.disconnect":
                        break
                    if msg.get("bytes"):
                        await session.send_realtime_input(
                            audio=types.Blob(data=msg["bytes"], mime_type=f"audio/pcm;rate={IN_RATE}"))
                    elif msg.get("text"):
                        ev = json.loads(msg["text"])
                        if ev.get("type") == "stop":
                            break
                        if ev.get("type") == "text":  # typed input, handy for testing without a mic
                            await session.send_realtime_input(text=ev["text"])
                done.set()

            async def downstream():
                while not done.is_set():
                    async for m in session.receive():
                        if m.tool_call:
                            responses = []
                            for fc in m.tool_call.function_calls or []:
                                result, tax_data = run_tool(fc.name, dict(fc.args or {}))
                                await send({"type": "tool", "name": fc.name, "result": result})
                                if tax_data:
                                    trigger["tax_data"] = tax_data
                                responses.append(types.FunctionResponse(id=fc.id, name=fc.name, response=result))
                            await session.send_tool_response(function_responses=responses)
                        sc = m.server_content
                        if not sc:
                            continue
                        if sc.model_turn:
                            for part in sc.model_turn.parts or []:
                                if part.inline_data and part.inline_data.data:
                                    await ws.send_bytes(part.inline_data.data)
                        if sc.input_transcription and sc.input_transcription.text:
                            await send({"type": "caption", "who": "user", "text": sc.input_transcription.text})
                        if sc.output_transcription and sc.output_transcription.text:
                            await send({"type": "caption", "who": "agent", "text": sc.output_transcription.text})
                        if sc.interrupted:
                            await send({"type": "interrupted"})  # user spoke over Rahbar: drop queued audio
                        if sc.turn_complete:
                            await send({"type": "turn_complete"})
                            if trigger:  # the goodbye after a filing tool has been spoken
                                done.set()
                                return

            up, down = asyncio.create_task(upstream()), asyncio.create_task(downstream())
            await asyncio.wait({up, down}, return_when=asyncio.FIRST_COMPLETED)
            for t in (up, down):
                t.cancel()
    except WebSocketDisconnect:
        return
    except Exception as e:  # bad key, unknown model, quota...
        log.exception("live session failed")
        await send({"type": "error", "message": str(e)})

    if trigger:
        tax_data = trigger["tax_data"]
        # Same message the LiveKit agent publishes on its data channel, so either frontend can consume it
        await send({"type": "automation_trigger", "tax_data": tax_data, "sessionId": session_id})
        if AUTOMATION_URL and email:
            try:
                res = await start_automation(session_id, tax_data, email, int(time.time() - started))
                await send({"type": "automation_started", "sessionId": session_id, "response": res})
            except Exception as e:
                await send({"type": "error", "message": f"automation server: {e}"})
    await send({"type": "ended"})
    try:
        await ws.close()
    except Exception:
        pass


# ------------------------------------------------------------------ relay to the automation server
async def _relay(method: str, path: str, body: dict | None = None):
    if not AUTOMATION_URL:
        return JSONResponse({"error": "AUTOMATION_SERVER_URL is not set"}, status_code=503)
    async with httpx.AsyncClient(timeout=30) as http:
        r = await http.request(method, f"{AUTOMATION_URL}{path}", json=body, headers={"X-Rahbar-Key": AUTOMATION_KEY})
    return JSONResponse(r.json() if r.content else {}, status_code=r.status_code)


@app.get("/api/automation/state/{sid}")
async def state(sid: str, have: int = -1):
    return await _relay("GET", f"/api/automation/state/{sid}?have={have}")


@app.post("/api/automation/{action}/{sid}")
async def act(action: str, sid: str, request: Request):
    if action not in ("captcha", "decision"):
        return JSONResponse({"error": "unknown action"}, status_code=404)
    return await _relay("POST", f"/api/automation/{action}/{sid}", await request.json())


@app.get("/health")
async def health():
    return {"ok": True, "model": MODEL, "backend": "vertex" if USE_VERTEX else "gemini-api",
            "automation": bool(AUTOMATION_URL)}


@app.get("/")
async def index():
    return FileResponse(STATIC / "index.html")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8080")))
