import requests

from models.ollama import OllamaModel
from models.openrouter import OpenRouterModel


class ModelRouter:

    def __init__(self):

        print("🧠 Initializing AI models...")

        self.ollama = OllamaModel()
        self.openrouter = OpenRouterModel()

        print(
            f"   📴 Offline model: {self.ollama.model}"
        )

        print(
            f"   🌐 Online model: {self.openrouter.model}"
        )

        if self.openrouter.available():
            print("   🔑 OpenRouter: configured")
        else:
            print("   ⚠️ OpenRouter: no API key")

    @staticmethod
    def internet_available():

        try:

            response = requests.get(
                "https://www.google.com",
                timeout=3
            )

            return response.ok

        except requests.RequestException:

            return False

    def ask(self, messages):

        online = self.internet_available()
        has_openrouter = self.openrouter.available()

        if online and has_openrouter:

            print("🌐 Using OpenRouter...")

            try:

                answer = self.openrouter.ask(messages)

                return answer, "openrouter"

            except Exception as error:

                print(
                    f"⚠️ OpenRouter failed: {error}"
                )

                print(
                    "🔄 Falling back to local Gemma..."
                )

        print("📴 Using local Ollama...")

        answer = self.ollama.ask(messages)

        return answer, "ollama"
