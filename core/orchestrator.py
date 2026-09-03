from core.memory import ConversationMemory
from core.planner import RequestPlanner
from core.router import ModelRouter
from tools.web_search import WebSearch

from config import MAX_WEB_CONTEXT_CHARS


class PinkyOrchestrator:

    def __init__(self, router=None, tools=None):

        self.router = router or ModelRouter()

        self.memory = ConversationMemory()

        self.planner = RequestPlanner()

        self.tools = tools or {}

        self.web_search = self.tools.get(
            "web_search"
        )

        if self.web_search is None:
            self.web_search = WebSearch()

    # --------------------------------------------------------
    # WEB CONTEXT
    # --------------------------------------------------------

    def _get_web_context(self, user_text):

        print("🔎 Searching the web...")

        results = self.web_search.search(
            user_text
        )

        if not results:

            print("⚠️ No web results found.")

            return ""

        print(
            f"🔎 Found {len(results)} web result(s)"
        )

        formatted = self.web_search.format_results(
            results
        )

        # Prevent enormous context.
        if len(formatted) > MAX_WEB_CONTEXT_CHARS:

            formatted = formatted[
                :MAX_WEB_CONTEXT_CHARS
            ]

            formatted += "\n[Web context truncated]"

        return formatted

    # --------------------------------------------------------
    # PROCESS
    # --------------------------------------------------------

    def process(self, user_text):

        user_text = (user_text or "").strip()

        if not user_text:

            return "", "none"

        plan = self.planner.plan(
            user_text
        )

        # Add user message BEFORE constructing context.
        self.memory.add_user_message(
            user_text
        )

        messages = self.memory.get_messages()

        # ----------------------------------------------------
        # FOLLOW-UP CONTEXT
        # ----------------------------------------------------

        if plan["is_follow_up"]:

            context = self.memory.build_context_prompt()

            messages = [
                {
                    "role": "system",
                    "content": context
                }
            ] + messages

            print("🧠 Using conversation context...")

        # ----------------------------------------------------
        # WEB SEARCH
        # ----------------------------------------------------

        if plan["needs_web"]:

            web_context = self._get_web_context(
                user_text
            )

            if web_context:

                grounded_prompt = f"""
The user asked:

{user_text}

You have been given the following web search evidence.

WEB SOURCES
-----------
{web_context}
-----------

Answer the user's question using this evidence.

Rules:
- Prefer facts supported by these sources.
- Do not invent missing information.
- If the evidence is incomplete, clearly say that.
- If sources disagree, mention the uncertainty.
- Do not mention internal search mechanics unless useful.
- Give a natural spoken answer.
""".strip()

                messages.append({
                    "role": "user",
                    "content": grounded_prompt
                })

                print("🌐 Web evidence attached to AI request.")

            else:

                messages.append({
                    "role": "system",
                    "content": """
The user asked for current or web-dependent information,
but no usable web results were found.

Do not pretend that current information has been verified.
Clearly state the limitation if necessary.
""".strip()
                })

        # ----------------------------------------------------
        # MODEL
        # ----------------------------------------------------

        answer, backend = self.router.ask(
            messages
        )

        # ----------------------------------------------------
        # MEMORY
        # ----------------------------------------------------

        self.memory.add_assistant_message(
            answer
        )

        return answer, backend

    # --------------------------------------------------------
    # CLEAR
    # --------------------------------------------------------

    def clear_conversation(self):

        self.memory.clear()
