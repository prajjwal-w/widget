# Agent Dock

A small desktop widget for Claude Code: one Python file, `agent_dock.py`, using only the standard library and tkinter, and `dream.html`, which plays the dream sequence in the browser. `site/` is its install page, live at https://agent-dock.coditas.net.

Before changing the widget, the page or the installers, use the `agent-dock` skill. It has the code map, the rules and the known traps.

## Always

- Run `python3 tools/check.py` before every commit (`py tools/check.py` on Windows). It copies the widget into the install page and runs the tests. `site/files/` holds copies: never edit them by hand.
- After changing anything about the window (minimize, moving, size, opening), also run `tools/test_linux_windows.sh` on Linux. The unit tests don't open windows.
- Keep it working on Windows, Linux and Mac, with Python 3.9 and no packages to install.
- Never show invented numbers as real, never show or store prompts or replies, and send nothing anywhere. Only two buttons send something, after a click: **+** and **Build a dream sequence**.
- Use `tools/demo.py` for pictures. The real widget shows the names of your projects and sessions.
- Work on a branch and open a pull request. This repo is public: no names, email addresses, keys or details of anyone's computer.
- Say plainly what you tested and on which system. Nobody has tried it on a Mac yet.
