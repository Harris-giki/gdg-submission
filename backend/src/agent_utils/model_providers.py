"""
Centralized imports and mappings for all LiveKit providers
Static imports required by LiveKit framework (must be on main thread)
"""

# OpenAI powers the LLM, STT and TTS
from livekit.plugins import openai


class ProviderMappings:
    """Centralized mapping of provider names to their corresponding plugin modules"""

    @classmethod
    def get_provider(cls, provider_name: str):
        """Get provider module by name"""
        provider_map = {
            'openai': openai,
        }
        return provider_map.get(provider_name.lower())

    @classmethod
    def get_openai_provider(cls):
        """Get OpenAI provider for special method calls"""
        return openai
