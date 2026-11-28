import os
import requests

API_KEY = os.getenv("OPENROUTER_API_KEY")

if not API_KEY:
    raise RuntimeError("OPENROUTER_API_KEY is not set")

response = requests.post(
    "https://openrouter.ai/api/v1/chat/completions",
    headers={
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    },
    json={
        "model": "openrouter/free",
        "messages": [
            {
                "role": "user",
                "content": "Say hello and introduce yourself in one sentence."
            }
        ],
    },
    timeout=60,
)

if response.status_code != 200:
    print("OpenRouter error:")
    print(response.text)
    raise SystemExit(1)

data = response.json()

print("\n🤖 OpenRouter:")
print(data["choices"][0]["message"]["content"])