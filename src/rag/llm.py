import hashlib
import json
import pathlib
import time
from google.genai import errors

CACHE_DIR = pathlib.Path(".cache/llm")
CACHE_DIR.mkdir(parents=True, exist_ok=True)
TRANSIENT_SERVER_ERRORS = {500, 503, 504}


def generate(
    client,
    contents,
    config=None,
    model: str = "gemini-3.8-flash",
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
            "system_instruction": system_instruction,
            "temperature": temperature,
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def cached_generate(
    client,
    prompt: str,
    config=None,
    model: str = "gemini-3.8-flash",
    tries: int = 3,
    use_cache: bool = True,
) -> str:
    cache_file = CACHE_DIR / f"{_make_cache_key(prompt, model, config)}.json"

    if use_cache and cache_file.exists():
        data = json.loads(cache_file.read_text(encoding="utf-8"))
        return data["text"]

    response = generate(
        client=client,
        contents=prompt,
        config=config,
        model=model,
        tries=tries,
    )
    text = (response.text or "").strip()

    if use_cache and text:
        cache_file.write_text(
            json.dumps({"model": model, "text": text}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    return text