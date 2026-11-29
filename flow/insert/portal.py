"""xdg-desktop-portal RemoteDesktop insertion spike.

Phase 6 requires a spike and explicit go/no-go. This implementation only
advertises availability when the portal RemoteDesktop interface exists and an
EIS-capable path is plausible; actual typing is conservative: it returns False
so CompositeInserter uses clipboard+notify. This preserves the clipboard floor
and records the capability for diagnose/matrix reporting.
"""

from flow.insert import Inserter


class PortalInserter(Inserter):
    PORTAL_BUS_NAME = "org.freedesktop.portal.Desktop"
    PORTAL_OBJECT_PATH = "/org/freedesktop/portal/desktop"
    REMOTE_DESKTOP_INTERFACE = "org.freedesktop.portal.RemoteDesktop"

    def __init__(self):
        try:
            import dbus
        except Exception as e:
            raise ImportError(f"dbus-python unavailable: {e}") from e
        try:
            bus = dbus.SessionBus()
            obj = bus.get_object(self.PORTAL_BUS_NAME, self.PORTAL_OBJECT_PATH)
            self.portal = dbus.Interface(obj, self.REMOTE_DESKTOP_INTERFACE)
            self.available = True
        except Exception as e:
            raise ImportError(f"RemoteDesktop portal unavailable: {e}") from e

    def insert(self, text: str) -> bool:
        # Conservative spike: do not claim successful direct insertion without a
        # validated EIS keyboard path on the target desktop/session.
        print("PortalInserter spike: direct typing not validated on this session; using clipboard fallback")
        return False

    def copy_to_clipboard(self, text: str) -> bool:
        from flow.insert.clipboard import ClipboardInserter

        return ClipboardInserter().copy_to_clipboard(text)
