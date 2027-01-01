"""Sends requests to OpenAI. The key is never printed or logged."""

import http.client
import json
import logging
import urllib.error
import urllib.request
from datetime import date

from ... import config
from .. import AIError

log = logging.getLogger(__name__)
API = "https://api.openai.com/v1"
TIMEOUT = 20
# If the Pi wakes up by mistake again and again, this keeps the cost low.
MAX_REQUESTS_A_DAY = 300

_used = {"day": None, "count": 0}


def post(path, body, content_type="application/json"):
    """Send bytes to OpenAI and return the answer. Raises AIError."""
    _count()
    request = urllib.request.Request(
        f"{API}/{path}",
        data=body,
        headers={
            "Authorization": f"Bearer {config.OPENAI_API_KEY}",
            "Content-Type": content_type,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise AIError(_explain(error)) from None
    except ValueError:
        raise AIError("Sorry, OpenAI sent a strange answer.") from None
    except (OSError, http.client.HTTPException) as error:
        log.error("Could not reach OpenAI: %s", error)
        raise AIError("Sorry, I cannot reach OpenAI now.") from None


def _count():
    today = date.today()
    if _used["day"] != today:
        _used.update(day=today, count=0)
    if _used["count"] >= MAX_REQUESTS_A_DAY:
        raise AIError("I asked OpenAI too many times today. Please try tomorrow.")
    _used["count"] += 1


def _explain(error):
    try:
        details = json.load(error)["error"]
        code, kind = details.get("code") or "", details.get("type") or ""
    except (ValueError, KeyError, TypeError, AttributeError, OSError):
        code = kind = ""
    # Not the message of OpenAI, because it can show a part of the key.
    log.error("OpenAI said no: %s %s %s", error.code, kind, code)
    if error.code == 401:
        return "Sorry, my OpenAI key does not work."
    is_limit = code.endswith("_limit_exceeded") and code != "rate_limit_exceeded"
    if kind == "insufficient_quota" or "credit" in code or is_limit:
        return "Sorry, the OpenAI account has no credit left, or reached its limit."
    if error.code == 429 or error.code >= 500:
        return "Sorry, OpenAI is busy. Please try again in a minute."
    return "Sorry, OpenAI could not do that."
