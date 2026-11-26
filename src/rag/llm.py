import time
from google.genai import errors

RETRYABLE = {429, 500, 503, 504}

def generate(client, contents, models=("gemini-3.8-flash", "gemini-flash-latest"), tries=4):
    last = None
    for model in models:
        for attempt in range(tries):
            try:
                return client.models.generate_content(model=model, contents=contents)
            except errors.APIError as e:
                if e.code not in RETRYABLE:
                    raise
                last = e
                time.sleep(2 ** attempt)  # 1s, 2s, 4s, 8s
    if last is None:
        raise RuntimeError("No models or attempts were provided")
    raise last