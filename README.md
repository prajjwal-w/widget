# Agent Dock

A small desktop widget for [Claude Code](https://claude.com/claude-code). It shows which agents are working, tokens used, how full each session is, connected apps, and your computer's CPU and RAM.

One Python file, no packages. Python 3.9 or newer with tkinter. Checked on Windows 11 with Claude Code in WSL. The window was also tested on Linux in three window managers, not on a full GNOME or KDE desktop. It hasn't been tried on a Mac yet.

## Install

Open the install page once it is deployed (see below), or from a copy of this repo:

```
py agent_dock.py --install         # Windows
python3 agent_dock.py --install    # WSL, Mac, Linux
```

Use, troubleshooting and removal are in [INSTALL.md](INSTALL.md).

## Deploy the install page

**Coditas Lab:** `lab.yml` has everything. In https://lab.coditas.net choose **New app** and pick this repo. It runs at https://agent-dock.coditas.net, and each deploy puts the current widget in the page.

**Any other static host:** the page is plain files in `site/`, with nothing to build:

| Setting | Value |
|---|---|
| Build command | leave empty |
| Folder to publish (output or publish directory) | `site` |

Use a host that people can open without signing in. The page's one-line install command downloads `install.ps1` or `install.sh` and the program from the same address, and it can't sign in.

## Change the widget

The page serves its own copy of the program, so update that too before you push:

```
python3 -m unittest
cp agent_dock.py site/files/agent_dock.txt
cp logos/*.png site/files/logos/
```

List new logos, without `.png`, in `site/files/logos.txt`.

## Privacy

The widget reads Claude Code's records on your own computer and sends nothing anywhere, with one exception that needs a click: **+** beside a session gives its messages to your own Claude Code to write a summary.

Logos belong to their owners.
