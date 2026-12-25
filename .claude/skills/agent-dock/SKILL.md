---
name: agent-dock
description: How to change, test and release Agent Dock, the desktop widget in this repo. Use before editing agent_dock.py, its tests, the install page in site/, the installers or lab.yml, and when someone reports a problem with the widget on Windows, Linux or Mac.
---

# Working on Agent Dock

## Steps

1. **Find the place** in [code-map.md](code-map.md). It lists each part of `agent_dock.py`, where the numbers come from, and the traps already found.
2. **For a bug, see it happen first.** Data: `python3 agent_dock.py --text` prints the numbers without a window. Looks: `python3 tools/demo.py [agents|tokens|cpu|ram|apps]`. The Linux window: `tools/test_linux_windows.sh`.
3. **Make the change** in `agent_dock.py`, with a test in `test_agent_dock.py` when behavior changes.
4. **Check it:**

   | Changed | Run |
   |---|---|
   | Anything | `python3 tools/check.py` |
   | The window: opening, minimize, moving, size, closing | also `tools/test_linux_windows.sh`, and try it by hand on Windows |
   | `dream.html` | also open it by itself: it plays a sample. `dream.html#neon@31.3` stops one format at one second. Look at all six |
   | Letters or icons on Linux | also `PYTHON=<uv's or conda's python> tools/test_linux_windows.sh`; those know only one old font |
   | `site/index.html` | also open it: `python3 -m http.server 8000 --directory site`, light and dark, wide and narrow |
   | `site/install.sh`, `site/install.ps1` | also a full install and `--uninstall` as a test user |

5. **Update the words** that no longer match: `INSTALL.md` (use and problems), `site/index.html` (the same for visitors), `code-map.md` (new parts and traps).
6. **Hand it over:** a branch and a pull request, saying what was tested and on which systems. Commit, push or deploy only when the person asks.

In WSL, use Windows' Python for anything with a window: `py.exe agent_dock.py`.

## Rules

- **One file, no packages, Python 3.9.** People install it with one command.
- **Three systems.** Use `WINDOWS` and `MAC`; everything else is Linux. Say when a part is untested on one of them.
- **Honest numbers.** If something can't be read, say "not available". Never fill in a guess without marking it.
- **Private by design.** Never show or store prompts or replies. `claude mcp list` prints addresses that can hold secrets, so keep only names and states. The widget sends nothing anywhere, with two exceptions that need a click and go to the person's own Claude Code: **+** gives it one session's messages, and **Build a dream sequence** gives it all conversations, `masked`, after saying so.
- **Never wait in the window.** Files and commands belong in the background threads, which hand results over through `inbox`.
- **Small and calm.** The window is 248 wide at normal size. Draw with `px()` and the tools in `start_window`, so it grows when someone drags the corner.
- **This repo is public.** No names, email addresses, keys, private links or details of anyone's computer, in files or in pictures.

## Release

1. Merge to `main`, with `tools/check.py` run last, so `site/files/agent_dock.txt` is the newest widget.
2. In https://lab.coditas.net press **Deploy** on `agent-dock`. `lab.yml` says how it runs.
3. Check that it is live: `curl -s https://agent-dock.coditas.net/files/agent_dock.txt | cmp - agent_dock.py`
4. To update, people right-click the widget, choose Quit and run the install command again.
