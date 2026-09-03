import requests

from config import (
    OPENROUTER_API_KEY,
    OPENROUTER_MODEL,
    OPENROUTER_URL,
)

from core.personality import NATURAL_SYSTEM_PROMPT


class OpenRouterModel:

    def __init__(self):

        self.api_key = OPENROUTER_API_KEY
        self.model = OPENROUTER_MODEL
        self.url = OPENROUTER_URL

    def available(self):

        return bool(
            self.api_key
            and self.api_key.strip()
        )

    def ask(self, messages):

        if not self.available():

            raise RuntimeError(
                "OPENROUTER_API_KEY is not configured."
            )

        full_messages = [
            {
                "role": "system",
                "content": NATURAL_SYSTEM_PROMPT
            }
        ]

        full_messages.extend(messages)

        response = requests.post(

            self.url,

            headers={
                "Authorization": f"Bearer {self.api_key.strip()}",
                "Content-Type": "application/json",
                "HTTP-Referer": "http://localhost",
                "X-Title": "Pinky AI Assistant",
            },

            json={
                "model": self.model,
                "messages": full_messages,
                "temperature": 0.2,
            },

            timeout=60,
        )

        response.raise_for_status()

        data = response.json()

        return data["choices"][0]["message"]["content"].strip()
