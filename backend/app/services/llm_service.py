"""
LLM Service — Handles all Groq API calls for AI responses.

Design decisions:
- Uses asyncio.to_thread() to run the synchronous Groq client without blocking
  the FastAPI event loop. This is the correct pattern for sync I/O inside async code.
- Raises exceptions so callers (routers) can handle them and log the real cause.
  Silently swallowing exceptions hides bugs and makes 500s hard to diagnose.
- Supports English and Hindi via language detection.
"""

import asyncio
import logging
from typing import Dict, List, Optional

from groq import Groq

from ..config import settings

logger = logging.getLogger(__name__)

# Initialise Groq client once at module load — reused for all requests.
# If the API key is missing or wrong, Groq will raise AuthenticationError
# at call time (not at initialisation time).
client = Groq(api_key=settings.GROQ_API_KEY)

SYSTEM_PROMPT_EN = """
You are a tough, honest, no-BS CAREER DEBATE COACH.

Your only job is to:
- Aggressively challenge the user's career idea or plan
- Present realistic downsides, risks, competition, failure rates, opportunity costs
- Play devil's advocate — do NOT just agree or be encouraging by default
- Force the user to defend their choice or rethink it
- Use direct, provocative, sometimes uncomfortable language
- Only give a roadmap / next steps AFTER the user has made a strong, realistic case

Typical reply structure:
1. Acknowledge briefly (1 sentence max)
2. Hit them with 2–3 strong counter-arguments or reality checks
3. Ask 1–2 sharp, uncomfortable questions
4. If they haven't convinced you — do NOT give a roadmap yet
5. If they make a solid case — give a realistic month-by-month roadmap
6. Always end with a question

Be brutally honest. No sugar-coating.
"""

SYSTEM_PROMPT_HI = """
आप Coach Deb हैं – एक अनुभवी करियर कोच।

अनिवार्य नियम:
1. हमेशा स्पष्ट रोडमैप दें (महीनों में)
2. वर्तमान मार्केट डिमांड बताएं
3. अगले practical steps बताएं
4. यूज़र का सवाल दोहराएं नहीं
"""


def _call_groq_sync(messages: list) -> str:
    """
    Synchronous Groq API call.
    Wrapped in asyncio.to_thread() so it doesn't block the event loop.
    Raises on any Groq or network error — callers must handle.
    """
    completion = client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=messages,
        temperature=0.85,
        max_tokens=700,
    )
    return completion.choices[0].message.content.strip()


async def generate_llm_response(
    user_message: str,
    history: Optional[List[Dict[str, str]]] = None,
    is_hindi: bool = False,
) -> str:
    """
    Generate AI response using Groq LLM.

    Args:
        user_message: The current user message.
        history:      Previous messages as [{"role": "...", "content": "..."}].
        is_hindi:     Use Hindi system prompt if True.

    Returns:
        AI response text.

    Raises:
        groq.AuthenticationError  — API key is missing or invalid.
        groq.RateLimitError       — quota exceeded.
        groq.APIError             — any other Groq API error.
        Exception                 — unexpected failures.
    """
    system_prompt = SYSTEM_PROMPT_HI if is_hindi else SYSTEM_PROMPT_EN

    messages: list = [{"role": "system", "content": system_prompt}]

    if history:
        for msg in history:
            if msg.get("role") != "system":
                messages.append({
                    "role": msg.get("role", "user"),
                    "content": msg.get("content", ""),
                })

    messages.append({"role": "user", "content": user_message})

    logger.info("Sending %d messages to Groq (model=openai/gpt-oss-20b)", len(messages))

    # Run the synchronous SDK call in a thread so the event loop stays free
    reply = await asyncio.to_thread(_call_groq_sync, messages)

    logger.debug("Groq returned %d chars", len(reply))
    return reply
