import os
import uuid

from livekit import agents
from dotenv import load_dotenv
from livekit.agents import (
    Agent, AgentSession, RoomInputOptions, WorkerOptions)
from livekit.agents.llm import RawFunctionTool, FunctionTool
from livekit.plugins import (noise_cancellation, silero)
# Note: EnglishModel removed - doesn't support Urdu, using VAD-only turn detection instead  

from agent_utils.default_agent import default_bp
from agent_utils.agent_tools import build_raw_tools
from agent_utils.background_audio import play_background_audio
from agent_utils.first_message_config import first_message_mode
from agent_utils.system_messages import setup_agent_context
from agent_utils.provider_instances import create_provider_instances
from agent_utils.agent_blueprint_loader import load_agent_metadata
from agent_utils.google_voice import (
    VOICE_PROVIDERS,
    create_google_realtime_model,
    google_voice_available,
)
from agent_utils.automation_trigger import (
    check_wealth_reconciliation,
    trigger_tax_automation_with_user_data,
    trigger_tax_automation_with_prefilled_data,
)


load_dotenv()



def system_prompt(metadata: dict) -> str:
    return "\n\n".join(
        m["content"] for m in metadata["model"]["messages"]
        if m.get("role") == "system" and isinstance(m.get("content"), str)
    )


class Assistant(Agent):
    def __init__(
        self,
        metadata: dict = None,
        tools: list[FunctionTool | RawFunctionTool] | None = None,
        voice_provider: str = "openai",
    ) -> None:
        # Add tax filing tools to any existing tools
        base_tools = [
            check_wealth_reconciliation,
            trigger_tax_automation_with_user_data,
            trigger_tax_automation_with_prefilled_data,
        ]
        all_tools = base_tools + (tools or [])
        self.metadata = metadata or {}
        self.voice_provider = voice_provider
        if voice_provider == "google":
            # Gemini Live takes the whole prompt as its system instruction
            instructions = system_prompt(self.metadata)
        else:
            # The full question flow lives in the system prompt (agent_utils/default_agent.py)
            instructions = "You are Rahbar, a voice tax-filing assistant. Follow the system prompt."
        super().__init__(instructions=instructions, tools=all_tools)

    async def on_enter(self) -> None:
        # OpenAI: add the system prompt to the chat context (Google already has it as instructions)
        if self.voice_provider != "google":
            await setup_agent_context(self, self.metadata)
        # Execute first message behavior
        await first_message_mode(self.session, self.metadata)


def prewarm(proc: agents.JobProcess):
    proc.userdata["vad"] = silero.VAD.load()
    proc.userdata["metadata"] = default_bp
    # Generate a conversation id
    proc.userdata["conversation_id"] = str(uuid.uuid4())

async def entrypoint(ctx: agents.JobContext):

    metadata = load_agent_metadata()
    # Connect to the room
    await ctx.connect()

    # Wait for the user to join the room
    participant = await ctx.wait_for_participant()

    # The web app sets this attribute from the "OpenAI or Google voice" choice before the call
    voice_provider = participant.attributes.get("voice_provider", "openai")
    if voice_provider not in VOICE_PROVIDERS:
        voice_provider = "openai"
    if voice_provider == "google" and not google_voice_available():
        print("[Rahbar] Google voice requested but no Google credentials are set; using OpenAI")
        voice_provider = "openai"
    print(f"[Rahbar] Voice provider: {voice_provider}")

    if voice_provider == "google":
        # One Gemini Live native-audio model replaces STT + LLM + TTS; its own VAD handles turns
        session = AgentSession(
            llm=create_google_realtime_model(system_prompt(metadata)),
        )
    else:
        # Create provider instances
        Providers = create_provider_instances(metadata)
        if not Providers:
            raise RuntimeError(
                "[Rahbar] Failed to create provider instances")

        # Note: EnglishModel() doesn't support Urdu, so we use VAD-only turn detection
        # VAD (Voice Activity Detection) works for any language
        session = AgentSession(
            stt=Providers['stt'],
            llm=Providers['llm'],
            tts=Providers['tts'],
            turn_detection=None,  # Disable language-specific turn detection, use VAD instead
            vad=ctx.proc.userdata["vad"],
            preemptive_generation=True,
        )
    # Start agent session
    await session.start(
        room=ctx.room,
        agent=Assistant(
            metadata=metadata,
            tools=build_raw_tools(metadata.get('tools', [])),
            voice_provider=voice_provider,
        ),
        room_input_options=RoomInputOptions(
            noise_cancellation=noise_cancellation.BVC(),
        ),
    )
     # Play background audio
    await play_background_audio(session)
# Worker options
options = WorkerOptions(
    prewarm_fnc=prewarm,
    entrypoint_fnc=entrypoint,
    # Empty = automatic dispatch (the deployed agent); set AGENT_NAME to test a local copy in isolation
    agent_name=os.getenv("AGENT_NAME", ""),
)
if __name__ == "__main__":
    agents.cli.run_app(options)