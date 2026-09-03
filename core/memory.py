import re
from config import MAX_CONVERSATION_MESSAGES


class ConversationMemory:

    def __init__(self):
        self.messages = []

        self.last_user_message = ""
        self.last_assistant_message = ""

        self.topic = ""
        self.entities = []

        self.pending_task = ""

    # --------------------------------------------------------
    # MESSAGE MANAGEMENT
    # --------------------------------------------------------

    def add_user_message(self, text):
        if not text:
            return

        text = text.strip()

        self.messages.append({
            "role": "user",
            "content": text
        })

        self.last_user_message = text

        self._update_context(text)
        self._trim()

    def add_assistant_message(self, text):
        if not text:
            return

        text = text.strip()

        self.messages.append({
            "role": "assistant",
            "content": text
        })

        self.last_assistant_message = text

        self._trim()

    def get_messages(self):
        return list(self.messages)

    def clear(self):
        self.messages.clear()

        self.last_user_message = ""
        self.last_assistant_message = ""
        self.topic = ""
        self.entities = []
        self.pending_task = ""

    # --------------------------------------------------------
    # CONTEXT
    # --------------------------------------------------------

    def _update_context(self, text):

        words = re.findall(r"\b[A-Z][a-zA-Z0-9_-]{2,}\b", text)

        for word in words:
            if word not in self.entities:
                self.entities.append(word)

        # Keep entity memory bounded.
        self.entities = self.entities[-20:]

        # A lightweight topic heuristic.
        lowered = text.lower()

        topic_terms = [
            "movie",
            "film",
            "actor",
            "actress",
            "project",
            "python",
            "linux",
            "ubuntu",
            "ollama",
            "openrouter",
            "arduino",
            "github",
            "weather",
            "traffic",
            "college",
            "exam",
        ]

        for term in topic_terms:
            if term in lowered:
                self.topic = term
                break

    def build_context_prompt(self):

        recent = self.messages[-8:]

        conversation = "\n".join(
            f"{m['role']}: {m['content']}"
            for m in recent
        )

        entities = ", ".join(self.entities[-10:])

        return f"""
You are continuing an ongoing conversation with the user.

Use the conversation history to understand references such as:
"it", "that", "he", "she", "the movie", "the project",
"what about him", "when is it", "who directed it", etc.

Current remembered topic:
{self.topic or "unknown"}

Known entities:
{entities or "none"}

Recent conversation:
{conversation}

Resolve references using the conversation context.

Do not invent missing information.
""".strip()

    # --------------------------------------------------------
    # TRIMMING
    # --------------------------------------------------------

    def _trim(self):

        if len(self.messages) > MAX_CONVERSATION_MESSAGES:
            self.messages = self.messages[-MAX_CONVERSATION_MESSAGES:]
