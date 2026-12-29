"""The one place that talks to an AI.

DocuMind never calls Groq or Gemini itself. It asks Sentinel, our AI gateway, which
picks the model, switches to a backup, hides email addresses and bank account numbers, and
refuses attacks: https://github.com/suyogkadam1996/sentinel-llm-gateway

An AI answers in free text, but our code needs exact fields. So we
  1. ask for JSON (data in a fixed shape),
  2. check it with a Pydantic model,
  3. if it is wrong, say what was wrong and ask ONE more time,
  4. if it is still wrong, stop with a clear error. We never continue with a guess.
"""

import base64
import json
import os
import time
from typing import TypeVar

import openai
from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

Shape = TypeVar("Shape", bound=BaseModel)


LONGEST_WAIT = 65  # seconds; free plans count their limits per minute


class AIUnavailable(Exception):
    """No usable answer: Sentinel is off, every AI failed, or the answer had the wrong shape."""


class MessageRefused(Exception):
    """Sentinel thinks the text is an attack. Never ask again: a person must look at it."""


def connect() -> openai.OpenAI:
    """Open the connection to Sentinel. The address and key come from .env."""
    load_dotenv()
    url, key = os.environ.get("SENTINEL_URL"), os.environ.get("SENTINEL_API_KEY")
    if not url or not key:
        raise AIUnavailable("Sentinel is not set up. Run:  bash scripts/start_sentinel.sh")
    # max_retries=0: Sentinel already tries the backup models.
    return openai.OpenAI(base_url=url, api_key=key, timeout=90, max_retries=0)


def ask_for_data(client, instructions: str, text: str, shape: type[Shape],
                 pictures: list[bytes] = ()) -> Shape:
    """Ask the AI to turn a text, or pictures, into data. Returns a checked object of the given shape."""
    content = text
    if pictures:
        content = [{"type": "text", "text": text}]
        content += [{"type": "image_url", "image_url": {
            "url": "data:image/jpeg;base64," + base64.b64encode(picture).decode()}} for picture in pictures]
    messages = [
        {"role": "system", "content": instructions},
        # The document stays in its own message, apart from our instructions, so Sentinel's
        # attack check reads exactly what a stranger wrote.
        {"role": "user", "content": content},
    ]
    # "see" is Sentinel's name for models that understand pictures. Sentinel's attack detector can't
    # look into pictures, and the text next to them is our own, so its few free calls are saved.
    model, skip_check = ("see", True) if pictures else ("auto", False)
    problem = ""
    for _ in range(2):
        try:
            answer = _send(client, model, messages, skip_check)
        except _NoJson:
            problem = "the AI could not write valid JSON"
            continue
        try:
            return shape.model_validate(json.loads(answer))
        except json.JSONDecodeError:
            problem = "it was not valid JSON"
        except ValidationError as error:
            # Only the field names and reasons, not the values: those came from a stranger.
            problem = "; ".join(
                f"{'.'.join(map(str, e['loc'])) or 'answer'}: {e['type']}" for e in error.errors()
            )
        messages += [
            {"role": "assistant", "content": answer},
            {"role": "user", "content": f"Problem with your answer: {problem}. Send the corrected JSON only."},
        ]
        skip_check = True  # the document was checked the first time; the new message is our own
    raise AIUnavailable(f"The AI's answer was not usable twice ({problem}).")


class _NoJson(Exception):
    pass


def _send(client, model: str, messages: list[dict], skip_check: bool, waits: int = 3) -> str:
    """One question. When every model is over its limit for this minute, wait and ask again."""
    try:
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            response_format={"type": "json_object"},
            temperature=0,  # reading should give the same result every time
            extra_headers={"x-sentinel-attack-check": "skip"} if skip_check else {},
        )
    except openai.BadRequestError as error:
        if error.code == "attack_blocked":
            raise MessageRefused("Sentinel refused this text as a possible attack.") from error
        raise _NoJson from error
    except openai.AuthenticationError as error:
        raise AIUnavailable("Sentinel does not know our key. Check .env.") from error
    except openai.APIConnectionError as error:  # also covers "took too long"
        raise AIUnavailable("Can't reach Sentinel. Is it running?") from error
    except openai.APIStatusError as error:
        wait = float(error.response.headers.get("retry-after", 0))
        if error.status_code == 503 and waits and 0 < wait <= LONGEST_WAIT:
            time.sleep(wait + 1)
            return _send(client, model, messages, skip_check, waits - 1)
        raise AIUnavailable(f"Sentinel could not answer: {error.message}") from error
    return response.choices[0].message.content or ""
