"""Composite inserter: tries direct insertion, then falls back to clipboard."""

from flow.insert import Inserter


class CompositeInserter(Inserter):
    def __init__(self, primary: Inserter | None, fallback: Inserter):
        self.primary = primary
        self.fallback = fallback
        self.last_method = "unavailable"

    def insert(self, text: str) -> bool:
        reason = None
        if self.primary is not None:
            try:
                if self.primary.insert(text):
                    self.last_method = self.primary.__class__.__name__
                    return True
                reason = getattr(self.primary, "last_failure", None)
            except Exception as error:
                reason = str(error)
                print(f"Primary inserter failed ({error}); falling back to clipboard")
        ok = self.fallback.insert(text, reason=reason)
        self.last_method = self.fallback.__class__.__name__ if ok else "failed"
        return ok

    def copy_to_clipboard(self, text: str) -> bool:
        ok = self.fallback.copy_to_clipboard(text)
        if ok:
            self.last_method = self.fallback.__class__.__name__
        return ok
