"""A pretend top bar for the tests: accepts Agent Dock's icon as Ubuntu's does, and prints the icon's address.

It uses the message code of agent_dock.py, but the messages go through the real message bus, which refuses broken ones.
"""
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import agent_dock as w


class PretendTray(w.TopBar):
    def __init__(self):
        self.icons = []
        super().__init__(print)

    def register(self):
        bus = "org.freedesktop.DBus"
        self.call(bus, "/org/freedesktop/DBus", bus, "RequestName", "su", (self.WATCHER, 4), lambda *_: None)

    def answer(self, face, name, values, sender=""):
        if name == "RegisterStatusNotifierItem":
            self.icons.append((sender, values[0]))
            print(sender, flush=True)
            return "", ()
        return ("v", (("b", True),)) if name == "Get" else None


if __name__ == "__main__":
    PretendTray()
    time.sleep(120)
