"""Opens the real widget with made-up data, for working on its look and for pictures you can share.

  python3 tools/demo.py [agents|tokens|cpu|ram|apps]     (Windows: py tools/demo.py)

It keeps its own settings in a temporary folder and never reads or changes yours.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import agent_dock as w

try:
    import tkinter as tk
except ImportError:
    if not os.environ.get("WSL_DISTRO_NAME"):
        sys.exit("This Python has no tkinter. On Ubuntu: sudo apt install python3-tk")
    here = subprocess.run(["wslpath", "-w", os.path.abspath(__file__)], capture_output=True, text=True).stdout.strip()
    sys.exit(subprocess.run(["py.exe", here, *sys.argv[1:]]).returncode)       # in WSL, windows are drawn by Windows

now, G, M = time.time(), 1024 ** 3, 1024 ** 2
days = [date.today() - timedelta(days=i) for i in range(6, -1, -1)]
tokens = [310_000, 90_000, 40_000, 520_000, 640_000, 280_000, 457_000]
session = lambda key, used, model, limit: {"used": used, "window": limit, "model": model, "model_id": model, "id": key, "path": key}
a, b, c = (session("a", 184_000, "Opus 5.6", 400_000), session("b", 380_000, "Sonnet 5.6", 1_000_000),
           session("c", 68_000, "Opus 5.6", 400_000))
DATA = {
    "days": list(zip(days, tokens)), "cached": 9_400_000, "sessions": [a, b], "by_id": {"a": a, "b": b, "c": c},
    "split": {d: {"folder": {"/work/webshop": n * 51 // 100, "/work/api-server": n * 33 // 100, "/work/docs-site": n * 16 // 100},
                  "model": {"Opus 5.6": n * 68 // 100, "Sonnet 5.6": n * 32 // 100}} for d, n in zip(days, tokens)},
    "times": {"a": (now - 240, now - 5), "b": (now - 130, now - 60), "c": (now - 9000, now - 3700)}, "active": 3, "subs": 1,
}
AGENTS = [{"name": name, "state": state, "id": key, "folder": None, "since": now - 5000} for name, state, key in
          (("Fix checkout form", "working", "a"), ("Write API tests", "waiting", "b"), ("Update the docs", "idle", "c"))]
APPS = {name: {"name": name, "state": state} for name, state in
        (("GitHub", "connected"), ("Gmail", "connected"), ("Notion", "connected"), ("Slack", "connected"),
         ("Figma", "sign in"), ("Postman", "not set up"))}
BUSY = [("Chrome", 9.8, 2.4 * G), ("VS Code", 7.1, 1.6 * G), ("Terminal", 6.4, 2.1 * G), ("Teams", 3.2, 780 * M),
        ("Slack", 1.4, 410 * M), ("Files", 0.6, 190 * M)]


class Computer:
    def read(self):
        return {"cpu": 34, "used": 9.9 * G, "total": 15.9 * G, "processes": 214,
                "apps": [{"name": name, "cpu": cpu, "ram": ram} for name, cpu, ram in BUSY]}


def main():
    folder = Path(os.environ.get("AGENT_DOCK_DEMO") or Path(tempfile.gettempdir(), "agent-dock-demo"))
    folder.mkdir(parents=True, exist_ok=True)
    w.SETTINGS = folder / "settings.json"
    w.SETTINGS.write_text(json.dumps({"alerts": False, "private": False, "x": 200, "y": 60,
                                      "panel": sys.argv[1] if len(sys.argv) > 1 else "agents"}), "utf-8")
    w.Reader.scan = lambda self, now=None: DATA
    w.Limits.ask = lambda *_, **__: False
    w.Limits.apply = lambda self, data: data
    w.run_claude = lambda *_, **__: ""
    w.parse_agents = lambda _: AGENTS
    w.parse_apps = lambda _: APPS
    w.connect = w.disconnect = lambda app: None
    w.session_text = lambda path: ("", "")
    w.Computer, w.icon_folder, w.TRAY = Computer, lambda: folder, "AgentDockDemo"
    opened = w.already_open
    w.already_open = lambda: opened("agent-dock-demo")
    w.already_open.__dict__ = opened.__dict__
    if os.environ.get("AGENT_DOCK_DRAWS"):     # lets test_linux_windows.sh see that it keeps drawing
        clear, times = tk.Canvas.delete, [0]

        def counted(self, *what):
            times[0] += 1
            Path(os.environ["AGENT_DOCK_DRAWS"]).write_text(str(times[0]))
            return clear(self, *what)
        tk.Canvas.delete = counted
    w.start_window()


if __name__ == "__main__":
    main()
