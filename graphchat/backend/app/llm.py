import os, time
from pathlib import Path
import requests
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

class LLMError(Exception):
    pass

def ask(system, user):
    """Works with any OpenAI-compatible API (Groq, Gemini, Ollama)."""
    for attempt in range(3):
        try:
            r = requests.post(
                os.environ["LLM_BASE_URL"] + "/chat/completions",
                headers={"Authorization": "Bearer " + os.environ["LLM_API_KEY"]},
                json={"model": os.environ["LLM_MODEL"], "temperature": 0,
                      "max_tokens": 1500,
                      "messages": [{"role": "system", "content": system},
                                   {"role": "user", "content": user}]},
                timeout=30)
            if r.status_code == 429 and attempt < 2:
                time.sleep(min(float(r.headers.get("retry-after", 10)), 30))
                continue
            r.raise_for_status()
            return (r.json()["choices"][0]["message"]["content"] or "").strip()
        except (requests.RequestException, KeyError, ValueError) as e:
            raise LLMError(str(e))