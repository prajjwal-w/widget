# Agent Dock: code map

Everything is in `agent_dock.py`, from top to bottom: finding Claude Code, reading records, limits, alerts, sessions, the computer, drawing, the window, install and uninstall.

## Where the numbers come from

| Shown | Source | Refresh |
|---|---|---|
| Agents working, waiting, idle | `claude agents --json`. If that fails: sessions and subagents whose records changed in the last 5 minutes, labelled "active" | 10 s |
| Tokens today, seven days, from cache | Session records, `~/.claude/projects/**/*.jsonl` (or `CLAUDE_CONFIG_DIR`) | 10 s |
| Codex and Gemini CLI: agents and tokens | `~/.codex/sessions/**/rollout-*.jsonl` (or `CODEX_HOME`), `~/.gemini/tmp/*/chats/**` (or `GEMINI_CLI_HOME`) | 10 s |
| Context used | Last main-session reply in those records | 10 s |
| Context limit | `/context`, asked from Claude Code for each model | 1 h |
| Connected apps | `claude mcp list` | At start, then 30 min |
| CPU, RAM, processes | Windows: `GetSystemTimes`, `K32GetPerformanceInfo`. Linux: `/proc`. Mac: `ps`, `vm_stat` | 2 s |
| Top apps | Windows: `NtQuerySystemInformation` (64-bit layout). Linux: `/proc`. Mac: `ps` | 2 s |
| Connect, disconnect | `claude mcp login` and `logout`. For claude.ai connectors, the page claude.ai/customize/connectors | On click |

Settings (place, size, theme, keep on top and more) are saved in `~/.agent-dock.json`.

## How the code is laid out

- `Record`: one session file. Reads only new lines, by byte offset.
- `Reader.scan` and `summary`: walk the folder and add up seven days.
- `CodexRecord`, `GeminiRecord`, `OTHERS`: the same as `Record` for the other AIs. `other_places` finds their folders and `with_others` puts their agents in the list. They stay out of `sessions` and `by_id`, so they get no context ring and no +. To add another AI: a record class, a line in `other_places`, and a test.
- `already_open`: one widget at a time, through a named event on Windows and a socket elsewhere. A second start brings the first one back.
- `hide_from_sharing`: `SetWindowDisplayAffinity`, on by default. It also hides the widget from our own screenshots, so set `private` to false in the settings before taking any.
- `Tray`: the icon by the clock on Windows, with its own thread and hidden window. It talks to the widget only through the queue.
- `TopBar`: the same icon on Linux, in Ubuntu's top bar or another desktop's tray. It talks D-Bus directly (`bus_put`, `bus_get`, `bus_message`), because Python has nothing built in for it. While it is shown, minimize and × both hide the widget there.
- `no_frame`: on Linux, a normal window that asks the desktop for no title bar, and what minimizes it. See the traps.
- `smooth_python`: on Linux, restarts the widget with a Python that draws smooth letters. If there is none, `Letters` reads the system's TrueType files (`FontFile`) and draws the text as pictures.
- `line_icon`, `LINES`: the icons, drawn where Windows' icon fonts are missing. Every name in `ICONS` needs one in `LINES`.
- `Motion`: notices what is worth moving for (an agent waits or finishes, the count changes, context passes 80%) and when it began. No tkinter in it, so the tests cover it.
- `animate` in `start_window`: changes only the few items in `moving`, never the whole canvas, and sets one timer for the next picture. `draw` fills `moving` and calls it. The setting is `motion`.
- `move_png`, `beat_size`, `rock`, `roll_at`, `glance`: the pictures and places at each moment. `prepare` draws them ahead in the background, for the present size; `notice` does so for the beating ring, and starts it once they are ready.
- `new_size`, and `resize` in `start_window`: dragging the bottom right corner. `z` is the scale, and `px()` uses it.
- `context_report`, `parse_limit`, `Limits`: asks Claude Code for each model's context limit, once an hour.
- `minimize`, `restore`, `come_back`, `dress`: to the tray icon on Windows and Linux; without one, to the taskbar or dock.
- `icon_color`, `icon_png`, `icon_ico`: the widget's own icon, drawn in code. It is saved in `%LOCALAPPDATA%\Agent Dock`, because Windows doesn't show shortcut icons kept in WSL. `site/widget.png` is the same drawing.
- `state_time`: time in the current state, from message times in the records (`Record.asked`, `Record.moved`), not from `startedAt`, which is when the session opened.
- `biggest`, `folder_names`: tokens by project (the folder a session started in) and by model.
- `parse_agents`, `parse_apps`: turn command output into lists. `count` and `apps_on` add them up.
- `places`: where Claude Code is used, as {name: folder}: Windows, the default WSL system, or both. `everywhere` runs a job in each. Every record, agent, app and limit carries its `place`, and every command goes to that place (`claude_command`).
- `wsl_dir`, `wsl_running`, `WSL_RUN`: finding and running `claude` in WSL.
- `Open`: the open sessions of all places. `all_apps`: the same for apps.
- `Watch`, `alert`: what is worth an alert, and the system notification. On Windows it is shown under a name kept in the registry (`ALERT_KEY`), which `--uninstall` removes.
- `open_project`: opens an agent's folder in VS Code, inside WSL when Claude's records are there.
- `dream_material`, `masked`, `write_dream`, `parse_dream`: the dream sequence. All conversations, without keys and addresses, go to `--model sonnet` with no tools. The answer is a story as JSON, never code, and `parse_dream` lets only known words and short texts through, as the conversations can hold anything.
- `dream.html`: the player. It draws everything itself from that story: `FORMATS` (colors, clothes, effects), `HOURS` (the light of each mood), `PLACES` (five painted layers per place, from `sky` to `fore`), `head`, `figure`, `robot` and `foe`, and `SHOTS` (which camera shots each action is cut into). `actors` gives the figures their lit edge and `develop` adds glow, tint and grain. It plays 24 pictures a second and the figures move on every second one; the next scene is painted meanwhile by `prepare`, so anything slow in `PLACES` has to `yield`. `soften` draws a blurred background small, which keeps it smooth without a graphics card; `sharp` lowers the sharpness when that is not enough. `DREAM_FORMATS` in `agent_dock.py` has the same names in the same order. The people are drawn in `head` and `bust` (close-ups), `nape` (from behind) and `figure` (whole); `HAIR` holds the haircuts and `crease` the folds in cloth. After changing any of them, look at all six formats: `dream.html#ink@66` opens a format at a second.
- `DreamStage`: shows the dream to the browser from memory, at a secret address on 127.0.0.1. Not a file, because Ubuntu's Firefox can't open files in hidden or temporary folders.
- `session_text`, `summarize`, `open_session`: the + button. The summary uses `--model haiku`, no tools and no saved session. VS Code opens through `vscode://anthropic.claude-code/open?prompt=`, which fills in the text but doesn't send it.
- `connect`, `disconnect`: the only code that changes anything in Claude Code.
- `Computer`, `busiest`: CPU, memory, processes and top apps.
- `ring_image`: draws a smooth ring pixel by pixel; tkinter's arcs are jagged. Pictures are kept and reused.
- In `start_window`, `draw` fills `spots` with what can be pointed at or clicked, and `panels` holds the details.
- `hand_to_windows`: started inside WSL, the script reopens itself with Windows Python.
- `THEMES`: the colors (violet, turquoise, purple; torch red from 80%).
- `start_window`: the tkinter window. Four background threads (`read_loop`, `limit_loop`, `app_loop`, `pc_loop`) pass results to the window through a queue.
- `logo_file`, `logo_image`: find a logo by app name, shrink and round it. No file: a letter tile.
- `close_running`, `remove_program`: used by `uninstall`. The program folder is deleted only when it is `~/agent-dock`, and only the widget's own files in it, so a folder with the code is safe.
- `install`, `uninstall`, `icon_path`: the Desktop icon for each system.
- `set_startup`, `startup_code`: the Startup shortcut. It waits for the script, because WSL files can't be read until WSL runs.

## Traps already found

**Numbers**
- One reply spans several lines with the same message id. Keep the largest figure for each id; adding them counts tokens twice. Resumed sessions copy old replies, so ids are matched across files too.
- "Tokens" means input + cache writes + output. Cache reads are shown apart. "Context" means input + cache writes + cache reads of the last reply.
- The context limit isn't in the records and isn't the model's maximum: Claude Code may summarize a 1M model near 400K. `/context` asked right after the start often answers with the maximum, because the account's settings aren't loaded yet. That is why `context_report` waits 8 seconds.
- While it is asked, Claude Code lists the question itself as an agent. The lock `apart` keeps the two from overlapping.
- A session's `startedAt` is when it opened, not how long it has been working.
- The record format isn't a promised interface. A Claude Code update can change it.

**Codex and Gemini CLI**
- Codex writes the same `token_count` more than once. The running total tells replies apart; adding lines counts twice.
- A forked Codex session starts with a copy of its parent's lines, with new times. `COPYING` skips those, or old tokens would count as today's.
- In both, cached tokens are part of the input. In Claude's records they are not.
- Gemini writes a message again when its tokens or tools are known. Keep one per id.
- Neither writes down that it waits for permission, so that looks like working.
- Cursor's database has token counts for only a few messages, and Copilot's logs have none. Don't show totals from them.

**Linux windows**
- Don't use `overrideredirect(True)` for the main window. The desktop then doesn't manage it, minimize does nothing, and switching it back and forth loses the window on Ubuntu. `no_frame` avoids that. The old way is only the fallback without libX11.
- Ubuntu's desktop doesn't tell the window that it was minimized or shown again. Nothing may depend on that, so there the widget keeps drawing.
- Ubuntu's top bar removes the icon while the screen is locked and expects it to sign up again afterwards. `TopBar` does so when the watcher returns (`NameOwnerChanged`). The widget stays hidden meanwhile; opening it again always shows it.
- In Ubuntu's top bar one click can only open the icon's menu, not the widget itself. An icon without a menu isn't shown there at all. `Activate` is left out of `ABOUT` so that the menu opens without a wait for a double click.
- Bring it back with withdraw, a pause of 300 ms, then deiconify. Without the pause some desktops hide it again.
- tkinter writes the window's class as `Agentdock`. `StartupWMClass` in the shortcuts must match exactly, or the dock shows a blank icon.
- The Pythons of uv and conda can have a tkinter with only one font, "fixed": no other sizes and no symbols.
- In Ubuntu, `Ubuntu-R.ttf` and `Ubuntu-B.ttf` can be the same file, so bold may have to be drawn thicker.

**Animations**
- A thread that draws pictures keeps Python busy, and then every call to tkinter waits its turn. With Python's usual 5 ms turns, one `draw` took a quarter of a second. That is why `start_window` calls `sys.setswitchinterval`.
- Look at them with `python3 tools/demo.py --moves`.

**Windows**
- "Hide from screen sharing" also hides the widget from your own screenshots. `tools/demo.py` turns it off.
- Shortcuts can't show icons that are kept in WSL, so the icon is saved in `%LOCALAPPDATA%\Agent Dock`.
- Any `wsl.exe -e` command and any read under `\\wsl.localhost` starts WSL. With Claude Code in Windows too, first ask `places()`, which leaves out a WSL that isn't running.
- At sign-in WSL may not be running yet, so the startup shortcut waits for the file.

**Install page**
- It serves its own copies in `site/files/`. `tools/check.py` updates them.
- It shows other commands on claude.ai than on its own address. The check for that must not match other addresses that only contain "claude".

## Not tested yet

The animations on Windows, Mac, KDE, Claude Code installed directly in Windows, and the alerts with a real waiting session.
