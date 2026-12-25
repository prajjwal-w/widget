# Install Agent Dock

A small desktop widget (248 x 122, taller when opened) that shows Claude Code's working agents, tokens, context and connected apps, plus this computer's CPU, RAM and process count. CPU and RAM refresh every 2 seconds, the rest every 10.

You need Claude Code on the same computer, and Python 3.9 or newer. There is nothing else to download. You don't need admin rights if Python is already there.

The widget was run and checked on Windows 11 with Claude Code in WSL, and on Linux with the window managers of Ubuntu, Xfce, Openbox and Metacity. KDE and Mac haven't been tried yet.

## Windows

1. Make a folder called `agent-dock` in your user folder and put `agent_dock.py`, `dream.html` and the `logos` folder in it.
2. **Check Python.** Open PowerShell and run the line below. A small test window should open. If it doesn't, install Python from python.org/downloads and keep "tcl/tk" ticked. If `py` isn't found but `python` is, use `python` in every line.
   ```
   py -m tkinter
   ```
3. **Try the widget.** It opens at the top right of your screen.
   ```
   py $HOME\agent-dock\agent_dock.py
   ```
4. **Put an icon on your Desktop.** Close the widget with ×, then run:
   ```
   py $HOME\agent-dock\agent_dock.py --install
   ```
5. Double-click **Agent Dock** on your Desktop.

**Open it when you sign in (optional):** right-click the widget and choose **Open when I sign in**. Choose it again to stop.

## Windows, with Claude Code in WSL

The widget opens on the Windows desktop and reads Claude Code's records from your default WSL system. If you use Claude Code in Windows too, it shows both together, see [below](#claude-code-in-both-windows-and-wsl). Python has to be installed in Windows (step 2 above); WSL needs nothing extra.

In the WSL terminal, from the folder that holds `agent_dock.py`:

```
python3 agent_dock.py             # open the widget
python3 agent_dock.py --install   # put an icon on the Windows Desktop
python3 agent_dock.py --startup on   # open it when you sign in to Windows (off stops that)
```

While the widget is open it keeps WSL running. At sign-in it waits for WSL, so it can take a little longer to appear.

### Claude Code in both Windows and WSL

There is nothing to set. The widget adds up the tokens of both, and each agent says **Windows** or **WSL**. Clicking an agent opens its project on the right side, and **+** uses that side's Claude Code. An app that is set up in both has a row for each, because you sign in to each separately. Apps from claude.ai have one row.

- The widget doesn't start WSL when Claude Code is also used in Windows. Work in WSL appears about 10 seconds after WSL starts.
- If you stop WSL, its agents disappear. Its tokens stay in the numbers until you close the widget.
- Only your default WSL system is read. `wsl -l` in PowerShell shows which one that is.

## Mac

1. Make a folder called `agent-dock` in your home folder and put `agent_dock.py`, `dream.html` and the `logos` folder in it.
2. **Check Python.** Open Terminal and run the line below. A small test window should open. If it doesn't, install Python from python.org/downloads, or run `brew install python-tk` if you use Homebrew.
   ```
   python3 -m tkinter
   ```
3. **Try the widget.**
   ```
   python3 ~/agent-dock/agent_dock.py
   ```
4. **Put an icon on your Desktop.** Close the widget with ×, then run:
   ```
   python3 ~/agent-dock/agent_dock.py --install
   ```
5. Double-click **Agent Dock** on your Desktop. A Terminal window opens with it, and you can close that window.

**Open it when you sign in (optional):** in System Settings, open General, then Login Items, and add the Desktop icon.

## Linux

1. Put `agent_dock.py`, `dream.html` and the `logos` folder in `~/agent-dock`.
2. On Ubuntu or Debian, run `sudo apt install python3-tk` if `python3 -m tkinter` opens no window.
3. Run `python3 ~/agent-dock/agent_dock.py --install`, then open **Agent Dock** from your list of apps or the Desktop icon. On Ubuntu, right-click the Desktop icon first and choose **Allow Launching**.

**Letters look rough or blocky?** You have an older version: right-click the widget, choose **Quit** and install it again. Some Pythons, such as uv's and conda's, have only one old font, and the widget now draws smooth letters itself.

**Minimize and ×** put it in the top bar on Ubuntu, or the tray on KDE, Xfce and others. Click its icon there and choose **Show or hide the widget**. Opening Agent Dock again also brings it back. To close it completely, choose **Quit** there or in the right-click menu.

**No icon in the top bar?** Your desktop doesn't show such icons. On GNOME outside Ubuntu, add the extension "AppIndicator and KStatusNotifierItem Support". Without it, minimize puts the widget in the dock and × closes it.

## Use it

- **Move it:** drag it anywhere. It opens in the same place next time.
- **Change its size:** drag the bottom right corner, from 80% up to 250%, or as large as fits your screen. Everything in it grows along, and the size is kept. Right-click and choose **Normal size** to go back.
- **Rings, left to right:** context of the latest session, CPU, RAM, connected apps. Point at anything to see it in words.
- **Open the details:** click a ring, the agents or the tokens. Click again to close.
  - **Agents:** each open session, whether it is working, waiting or idle, for how long, and its context. The time starts again whenever the state changes: working counts from your last message, idle from Claude's last reply. "Open 1 h" means no recent messages were found, so it shows how long the session has been open.
  - **Tokens:** the last seven days, by project and by model. Click a day to see only that day, and again to go back. A project is the folder a session started in.
  - **CPU and RAM:** the six apps using the most.
  - **Apps:** every app and its state. Scroll for more.
- **Open an agent's project:** click its row in the agents list. VS Code comes to the front with that project, or opens it.
- **Continue in a new session:** in the agents list, press **+** beside a session. Claude's small model writes a short summary of it, and a new Claude tab opens in VS Code with the summary filled in. Read it, then press Enter to send it. If your last session is closed, it has its own row. Without VS Code, the text is copied so you can paste it.
- **Alerts:** a notification when Claude is waiting for your answer, when an agent finishes after 30 seconds or more of work, and when a session's context reaches 80%. Right-click and choose **Alerts** to turn them off. Windows' Do not disturb also hides them.
- **Build a dream sequence:** at the bottom of the agents list. Claude reads your conversations and writes a dream about them, and your browser plays it as an anime of about 85 seconds, with you and your agent in it. Each dream comes in the next of six formats: battle shonen, countryside fantasy, giant robots, magical transformation, neon city and ink samurai.
  - **What is sent:** your messages and Claude's replies from all sessions on this computer, to Claude, through your own Claude Code. The first time, the button says so and waits for a second press. Long histories are shortened to about 240,000 characters, shared by all sessions. Email addresses and what looks like a key or password are taken out first, but that can miss some. It uses more of your Claude usage than **+** does.
  - **What is kept:** nothing. The dream is shown from memory, only to this computer, until you build another or close the widget. **Save** in the player keeps a copy. Watch it before you share it: it is about your work.
  - **In the player:** space pauses, the arrow keys change scene and F fills the screen.
- **Animations:** a red dot appears on the robot while Claude waits for your answer, and the bell in the agents list rocks when that begins. The robot turns into a tick for a moment when an agent finishes, looks around while agents work, and closes its eyes when none do. The context ring beats twice when it passes 80%. Right-click and choose **Animations** to turn all of this off.
- **Connect or disconnect an app:** press the icon at the end of its row. For claude.ai connectors this opens your connectors page on claude.ai, because those sign-ins are kept there. For other apps, Claude Code signs in (follow the window that opens) or out (press twice to confirm).
- **Logos:** an app without one shows its first letter. To add one, save a square PNG in the `logos` folder under the app's name in lowercase, with `-` for spaces, such as `orio.png`, and open the widget again.
- **Menu:** right-click it to switch light or dark, open it at sign-in, or turn off **Keep on top**.
- **Context limit:** the widget asks Claude Code for each model's limit, once an hour. This is the size near which Claude Code summarizes the conversation, so it can be lower than the model's own maximum. If Claude Code doesn't answer, the widget assumes 200K, and you can right-click to choose 1M.
- **Minimize it:** press –. On Windows it goes to the hidden icons by the clock (the ^ on the taskbar) and alerts keep coming. Click its icon there, or open the Desktop icon, to bring it back. Right-click its icon to close the widget. Drag the icon onto the taskbar if you want it always in sight. On Linux it goes to the top bar or tray, see [Linux](#linux).
- **Close it:** press ×. On Linux × only hides it in the top bar, so right-click and choose **Quit** instead. Open it again from the Desktop icon. While it is closed there are no alerts.
- **Screen sharing (Windows):** you see the widget, but people you share your screen with don't. Screenshots and recordings leave it out too. To show it, right-click and turn off **Hide from screen sharing**. This doesn't cover the right-click menu or alerts, which can show a session's name. Needs Windows 10 version 2004 or newer.

## What the numbers mean

- **Working:** sessions that are busy now, from `claude agents --json`. If your Claude Code is too old for that command, the label says "active" and counts sessions and subagents used in the last 5 minutes.
- **Tokens today:** input, output and new cache, from Claude Code's records on this computer. Claude Code can write down less than was billed. Text re-read from the cache is shown apart.
- **Context:** how full your two latest sessions are.
- **CPU, RAM, processes:** for the whole computer. CPU is the average since the last reading, 2 seconds earlier, and can differ a little from Task Manager. With `--text` inside WSL, they describe WSL only.
- **Red ring:** 80% or more.
- **Most CPU, most RAM:** all of an app's processes added up. **Compressed memory** is Windows' own store for memory that apps aren't using right now.
- **Apps:** what `claude mcp list` reports. That command contacts each app to check it, and the widget runs it at the start and every 30 minutes.

Chats on claude.ai, Cowork and Claude Duet tasks aren't counted, because Claude doesn't share those numbers.

It changes nothing except when you connect or disconnect an app. It shows session names, which Claude Code can take from the folder or the topic, but never your prompts, and it sends nothing anywhere itself, except when you press **Build a dream sequence**, described above, or **+**: then that session's messages go to Claude, through your own Claude Code, to write the summary. That uses a small amount of your Claude usage.

## Codex and Gemini CLI

There is nothing to set. If OpenAI's Codex or Google's Gemini CLI has kept records on this computer, their agents join the list and their tokens join the total, with a split **By AI** in the token details. To leave one out, right-click the widget and turn off **Show Codex** or **Show Gemini**. That takes up to 10 seconds.

- **Agents:** these tools don't say which sessions are open, so the widget lists those whose records changed in the last 5 minutes. One that runs a single long command can drop off the list until it writes again. One that waits for your permission looks as if it is working.
- **Tokens:** counted the same way as Claude's: input, output and thinking, with text re-read from the cache apart.
- **Only for Claude:** the context ring, **+**, the connected apps and the dream sequence.
- **Not counted:** Cursor, GitHub Copilot and Antigravity, because no reliable token counts were found in their files, and chats in a browser.

This was built from the two tools' public source code and tested with made-up records, not yet with real sessions.

## If something is wrong

- **"No Claude Code records":** use Claude Code once on this computer, then wait 10 seconds.
- **Apps says "Not available":** the widget can't run `claude`. It looks for the command, then for the copy inside the VS Code or Cursor extension. Open a new terminal and check that `claude --version` works.
- **You want the numbers as text:** add `--text` to the command in step 3.

## Remove it

One command removes the widget, its icons, its settings and the `agent-dock` folder. Files you added to that folder yourself stay. Python and Claude Code are not changed.

- **Windows,** in PowerShell. It also closes the widget:
  ```
  py "$HOME\agent-dock\agent_dock.py" --uninstall
  ```
- **Mac and Linux.** Right-click the widget and choose **Quit** first. On a Mac, also remove it from Login Items if you added it there:
  ```
  python3 ~/agent-dock/agent_dock.py --uninstall
  ```

If the program is in another folder, use that path. That folder is then kept, for you to delete.

## The other way: the Claude desktop app

The Agent Dock page can also be installed as an app. You need Claude for Mac or Windows 6.28899.0 or newer, or 18.19841.1 on Linux.

1. Open the page in the Claude desktop app.
2. Open its title menu and choose **Install as app**, then **Install**.
3. Open it from your apps and press **Go live on this computer**.

Live numbers need "full access", which is off on Team plans until an admin turns it on. On Enterprise, an owner has to turn on installed apps first. Without that, press **Pick folder** in the page instead.
