import os
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
k = os.getenv("GEMINI_API_KEY") or ""
print("key starts with:", k[:4], "| length:", len(k))
print("has space or quote:", (" " in k) or ('"' in k) or ("'" in k))

client = genai.Client(api_key=k, http_options=types.HttpOptions(timeout=20000))

for m in ["gemini-3.8-flash", "gemini-3.5-flash", "gemini-2.5-flash"]:
    t = time.time()
    try:
        r = client.models.generate_content(model=m, contents="Reply with the word OK")
        print("WORKS :", m, round(time.time() - t, 1), "s", r.text.strip()[:20])
    except Exception as e:
        print("FAILED:", m, round(time.time() - t, 1), "s", str(e)[:200])