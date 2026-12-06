"""Google voice option: one Gemini Live native-audio model hears, reasons, calls tools and speaks.

Credentials, in order of preference:
1. Vertex AI (billed to the Google Cloud project, so it uses our Google Cloud credits):
   GOOGLE_CLOUD_PROJECT plus either GOOGLE_CREDENTIALS_JSON (the service-account key JSON pasted as
   one value, which suits LiveKit Cloud secrets) or GOOGLE_APPLICATION_CREDENTIALS (path to that file).
2. Gemini API key from Google AI Studio: GOOGLE_API_KEY.
"""

import json
import logging
import os

from livekit.plugins import google

logger = logging.getLogger("rahbar.google_voice")

VOICE_PROVIDERS = ("openai", "google")
# Live models are regional on Vertex, so never use the "global" location
VERTEX_DEFAULT_MODEL = "gemini-live-2.5-flash-native-audio"
GEMINI_API_DEFAULT_MODEL = "gemini-3.1-flash-live-preview"
# Prebuilt male voice, matching the OpenAI "ash" voice
DEFAULT_VOICE = "Charon"


def _service_account_credentials():
    raw = os.getenv("GOOGLE_CREDENTIALS_JSON")
    if not raw:
        return None
    from google.oauth2 import service_account

    return service_account.Credentials.from_service_account_info(
        json.loads(raw), scopes=["https://www.googleapis.com/auth/cloud-platform"]
    )


def google_voice_available() -> bool:
    vertex = os.getenv("GOOGLE_CLOUD_PROJECT") and (
        os.getenv("GOOGLE_CREDENTIALS_JSON") or os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    )
    return bool(vertex or os.getenv("GOOGLE_API_KEY"))


def create_google_realtime_model(instructions: str) -> google.realtime.RealtimeModel:
    voice = os.getenv("GEMINI_VOICE", DEFAULT_VOICE)
    project = os.getenv("GOOGLE_CLOUD_PROJECT")
    if project and (os.getenv("GOOGLE_CREDENTIALS_JSON") or os.getenv("GOOGLE_APPLICATION_CREDENTIALS")):
        location = os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1")
        model = os.getenv("GEMINI_LIVE_MODEL", VERTEX_DEFAULT_MODEL)
        logger.info("Google voice via Vertex AI: project=%s location=%s model=%s", project, location, model)
        return google.realtime.RealtimeModel(
            vertexai=True,
            project=project,
            location=location,
            credentials=_service_account_credentials(),
            model=model,
            voice=voice,
            instructions=instructions,
        )
    model = os.getenv("GEMINI_LIVE_MODEL", GEMINI_API_DEFAULT_MODEL)
    logger.info("Google voice via Gemini API key: model=%s", model)
    return google.realtime.RealtimeModel(
        api_key=os.environ["GOOGLE_API_KEY"],
        # Newer AI Studio keys ("AQ." prefix) get HTTP 404 on the Live socket unless the version is explicit
        api_version="v1beta",
        model=model,
        voice=voice,
        instructions=instructions,
    )
