import ollama

from config import OLLAMA_MODEL
from core.personality import NATURAL_SYSTEM_PROMPT


class OllamaModel:

    def __init__(self):

        self.model = OLLAMA_MODEL

    def ask(self, messages):

        full_messages = [
            {
                "role": "system",
                "content": NATURAL_SYSTEM_PROMPT
            }
        ]

        full_messages.extend(messages)

        response = ollama.chat(
            model=self.model,
            messages=full_messages
        )

        return response["message"]["content"].strip()
