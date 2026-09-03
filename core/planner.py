import re


class RequestPlanner:

    WEB_KEYWORDS = {
        "search",
        "google",
        "web",
        "internet",
        "online",
        "latest",
        "recent",
        "today",
        "yesterday",
        "tomorrow",
        "current",
        "currently",
        "news",
        "price",
        "prices",
        "weather",
        "forecast",
        "score",
        "scores",
        "update",
        "updates",
        "trending",
        "look up",
        "lookup",
        "find online",
        "who won",
        "when is",
        "release date",
        "released",
        "box office",
        "stock",
        "stocks",
        "market",
    }

    FOLLOW_UP_PATTERNS = [
        r"^what about\b",
        r"^how about\b",
        r"^and\b",
        r"^what is his\b",
        r"^what is her\b",
        r"^who is he\b",
        r"^who is she\b",
        r"^when is it\b",
        r"^where is it\b",
        r"^when was it\b",
        r"^how much is it\b",
        r"^tell me more\b",
        r"^more about\b",
        r"^why\b",
        r"^how\b",
    ]

    CLARIFICATION_PATTERNS = [
        r"^what do you mean\b",
        r"^which one\b",
        r"^what was that\b",
        r"^say that again\b",
        r"^repeat that\b",
    ]

    def normalize(self, text):

        return re.sub(
            r"\s+",
            " ",
            (text or "").lower().strip()
        )

    def needs_web_search(self, text):

        normalized = self.normalize(text)

        if not normalized:
            return False

        return any(
            keyword in normalized
            for keyword in self.WEB_KEYWORDS
        )

    def is_follow_up(self, text):

        normalized = self.normalize(text)

        if not normalized:
            return False

        return any(
            re.search(pattern, normalized)
            for pattern in self.FOLLOW_UP_PATTERNS
        )

    def needs_clarification(self, text):

        normalized = self.normalize(text)

        return any(
            re.search(pattern, normalized)
            for pattern in self.CLARIFICATION_PATTERNS
        )

    def plan(self, text):

        return {
            "needs_web": self.needs_web_search(text),
            "is_follow_up": self.is_follow_up(text),
            "needs_clarification": self.needs_clarification(text),
        }
