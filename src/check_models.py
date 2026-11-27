import os
import sys

from dotenv import load_dotenv
from google import genai
from google.genai import errors

load_dotenv()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])


def main() -> None:
    names = sys.argv[1:]
    if not names:
        for m in client.models.list():
            if "generateContent" in (m.supported_actions or []) and m.name:
                print(m.name.removeprefix("models/"))
        return
    for name in names:
        try:
            r = client.models.generate_content(model=name, contents="Say OK")
            print(f"{name}: OK -> {(r.text or '').strip()[:20]}")
        except errors.APIError as e:
            print(f"{name}: FAIL {e.code} {e.status}")
        except Exception as e:
            print(f"{name}: FAIL {type(e).__name__}")


if __name__ == "__main__":
    main()