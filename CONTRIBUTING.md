# Contributing to Agent Dock

You need Git and Python 3.9 or newer with tkinter. There is nothing else to install and nothing to configure.

## Start

```
git clone https://github.com/prajjwal-w/widget.git agent-dock-code
cd agent-dock-code
python3 tools/check.py      # runs the tests
python3 tools/demo.py       # opens the widget with made-up data
```

On Windows, write `py` instead of `python3`. On Ubuntu, run `sudo apt install python3-tk` first if tkinter is missing. In WSL the widget opens on the Windows desktop, so Windows needs Python too.

`python3 agent_dock.py` opens the real widget with your own data. Quit an installed Agent Dock first (right-click, **Quit**): only one can be open, so otherwise that one comes to the front instead of yours.

## Make a change

1. Make a branch: `git switch -c short-name-of-the-change`
2. Change `agent_dock.py`, or `site/index.html` for the page. Add a test to `test_agent_dock.py` if you change how something works.
3. Look at it with `tools/demo.py`. You can name a panel: `python3 tools/demo.py tokens`. Add `--moves` to see the animations.
4. Run `python3 tools/check.py`. It also updates the copies in `site/files/`, so commit those too.
5. If you changed the window on Linux, run `tools/test_linux_windows.sh`. It clicks through the widget on five pretend desktops, including Ubuntu's, in about a minute. The first lines of the file say what to install.
6. Push the branch and open a pull request. Say which systems you tried it on.

No write access? Fork the repo on GitHub, or ask the owner to add you as a collaborator.

## With Claude Code

Open the folder in Claude Code and say what you want to change. It reads `CLAUDE.md` and the `agent-dock` skill in `.claude/skills/` by itself. You can also type `/agent-dock`.

## Put it online

After a merge to `main`, someone with access to the Coditas Lab app presses **Deploy** on `agent-dock` at https://lab.coditas.net. People get the new version when they run the install command again.

## Report a problem

Open an issue with your system and its version, what you did, and what happened. On Linux, add the desktop (such as GNOME or KDE). Before you share a screenshot, check it for project and session names.
