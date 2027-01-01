"""One small wrapper around the model. --offline replaces it with plain rules."""
import json
import os
import re

from dotenv import load_dotenv

load_dotenv()
OFFLINE = False   # set by the command line: no model is called


def ask_json(system: str, user: str, fallback: dict) -> dict:
    """Ask the model for a JSON object. In offline mode return the fallback.

    Raises if the model cannot be reached, so the caller can send `failure`.
    """
    if OFFLINE:
        return fallback
    from litellm import completion

    resp = completion(drop_params=True, model=os.environ["LLM_MODEL"], temperature=0, num_retries=3,
                      messages=[{"role": "system", "content": system},
                                {"role": "user", "content": user}])
    text = resp.choices[0].message.content or ""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        return json.loads(match.group(0)) if match else {}
    except json.JSONDecodeError:
        return {}          # unreadable reply: the caller's code-side check decides
