"""Chooses the cloud AI."""

from . import config


def load_ai():
    """Return the cloud AI, or None if there is no key."""
    if not config.OPENAI_API_KEY:
        return None
    from .services.openai import OpenAIService

    return OpenAIService()
