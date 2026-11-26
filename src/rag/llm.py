import time
from google.genai import errors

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
            # Don't spin on daily quota exhaustion (429 RESOURCE_EXHAUSTED)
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