import hashlib
import json
import pathlib
import os
import time

from google.genai import errors

CACHE_DIR = pathlib.Path(".cache/llm")
CACHE_DIR.mkdir(parents=True, exist_ok=True)
TRANSIENT_SERVER_ERRORS = {500, 503, 504}


DEFAULT_GEN_MODEL = os.getenv("GEN_MODELS", "gemini-3.1-flash-lite").split(",")[0].strip()


def generate(
    client,
    contents,
    config=None,
    model: str = DEFAULT_GEN_MODEL,
    tries: int = 3,
):
    last = None
    for attempt in range(tries):
        try:
            return client.models.generate_content(
                model=model,
                contents=contents,
                config=config,
            )
        except errors.APIError as e:
            if e.code == 429 and "RESOURCE_EXHAUSTED" in str(e):
                raise RuntimeError(
                    "Gemini daily request quota reached. Switch API key/project or retry after quota resets."
                ) from e
            if e.code not in TRANSIENT_SERVER_ERRORS:
                raise
            last = e
            if attempt + 1 < tries:
                time.sleep(min(2**attempt, 4))
    if last is None:
        raise RuntimeError("No attempts were executed")
    raise last


def _make_cache_key(prompt: str, model: str, config=None) -> str:
    system_instruction = getattr(config, "system_instruction", None) if config else None
    temperature = getattr(config, "temperature", None) if config else None
    payload = json.dumps(
        {
            "prompt": prompt,
            "model": model,
            "system_instruction": str(system_instruction) if system_instruction is not None else None,
            "temperature": temperature,
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def cached_generate(client, prompt, config=None, tries=2):
    models = [
        m.strip()
        for m in os.getenv("GEN_MODELS", "gemini-2.5-flash").split(",")
        if m.strip()
    ]
    last = None

    for model in models:
        cache_file = CACHE_DIR / f"{_make_cache_key(prompt, model, config)}.txt"
        if cache_file.exists():
            cached_text = cache_file.read_text(encoding="utf-8").strip()
            if cached_text:
                return cached_text

        for attempt in range(tries):
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=config,
                )
                if response.text:
                    text = response.text.strip()
                    cache_file.write_text(text, encoding="utf-8")
                    return text

                last = RuntimeError(f"{model} returned empty text")
                break
            except errors.APIError as error:
                last = error
                if error.code in (400, 404) or (
                    error.code == 429 and "PerDay" in str(error)
                ):
                    break  # Wrong model or daily cap: try the next model.
                if error.code in (429, 500, 503, 504):
                    if attempt + 1 < tries:
                        time.sleep(2 ** attempt * 2)
                    continue
                raise

    if last is None:
        raise RuntimeError("No configured models were available")
    raise last