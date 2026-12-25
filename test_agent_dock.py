"""Run with: python3 -m unittest"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import agent_dock as w

REAL_OTHER_PLACES = w.other_places


def reply(key, out, **extra):
    return json.dumps({"type": "assistant", "timestamp": "2026-12-24T06:00:00Z", **extra, "message": {
        "id": key, "model": "claude-opus-5-6",
        "usage": {"input_tokens": 10, "cache_creation_input_tokens": 5, "cache_read_input_tokens": 100,
                  "output_tokens": out}}}).encode()


class Records(unittest.TestCase):
    def test_lines_with_one_id_are_not_added(self):
        r = w.Record(Path("a.jsonl"))
        r.read_line(reply("m1", 3))
        r.read_line(reply("m1", 20))
        self.assertEqual([c["out"] for c in r.calls.values()], [20])

    def test_copied_replies_count_once(self):
        a, b = w.Record(Path("a.jsonl")), w.Record(Path("b.jsonl"))
        for r in (a, b):
            r.read_line(reply("m1", 20))
        now = a.last["t"] + 1
        data = w.Reader.summary([a, b], now)
        self.assertEqual(data["days"][-1][1], 35)
        self.assertEqual(data["cached"], 100)


    def test_a_model_past_200k_has_the_big_window(self):
        def record(name, model, used):
            r = w.Record(Path(name))
            r.last = {"t": 0, "model": model, "in": used, "write": 0, "read": 0, "out": 0}
            r.calls[name] = r.last
            return r
        rows = [record("a", "claude-opus-5-6", 210_000), record("b", "claude-opus-5-6", 160_000), record("c", "claude-x-1", 160_000)]
        by_id = w.Reader.summary(rows, 10)["by_id"]
        self.assertEqual([by_id[k]["window"] for k in "abc"], [1_000_000, 1_000_000, 0])
        agents = [{"id": k, "name": k, "state": "working", "since": 0} for k in "abc"]
        self.assertEqual([t for t, _ in w.Watch().look(agents, {"by_id": by_id}, 200_000, 0)],
                         ["Context 80% full, if the limit is 200K"])


class RealLimit(unittest.TestCase):
    REPORT = "## Context Usage\n\n**Model:** claude-opus-5-6  \n**Tokens:** 195.5k / {} (49%)\n"

    def test_reads_claude_codes_own_report(self):
        read = lambda size, model="claude-opus-5-6": w.parse_limit(self.REPORT.format(size), model)
        self.assertEqual([read(x) for x in ("400k", "1m", "1.5m", "200,000")], [400_000, 1_000_000, 1_500_000, 200_000])
        self.assertEqual([read("400k", "claude-x-1"), w.parse_limit(None, "m"), w.parse_limit("no report", "m")], [0, 0, 0])

    def test_replaces_the_guess_and_is_asked_once_an_hour(self):
        asked = []
        def run(model, place):
            asked.append(model)
            return self.REPORT.format("400k") if model == "claude-opus-5-6" else None
        use = lambda model, guess: {"used": 354_000, "window": guess, "model_id": model, "place": "WSL"}
        data = lambda: {"sessions": [use("claude-opus-5-6", 1_000_000)], "by_id": {"a": use("claude-x-1", 1_000_000)}}
        limits = w.Limits()
        self.assertTrue(limits.apply(data())["sessions"][0]["asking"])
        models = limits.wanted(data(), [{"id": "a"}, {"id": "unknown"}])
        self.assertEqual(models, [("claude-opus-5-6", "WSL"), ("claude-x-1", "WSL")])
        self.assertTrue(limits.ask(models, 1000, run))
        now = limits.apply(data())
        self.assertEqual(w.context_of(now["sessions"][0], 200_000), (400_000, 88))
        self.assertEqual((now["by_id"]["a"]["window"], now["by_id"]["a"]["asking"]), (1_000_000, False))
        limits.ask(models, 1100, run)
        self.assertEqual(len(asked), 2)
        limits.ask(models, 1400, run)          # only the one without an answer
        self.assertEqual(len(asked), 3)
        limits.ask(models, 4700, run)
        self.assertEqual(len(asked), 5)
        self.assertIsNone(limits.apply(None))

    def test_no_alert_while_the_limit_is_being_asked(self):
        agents = [{"id": "a", "name": "a", "state": "working", "since": 0}]
        look = lambda watch, asking: watch.look(agents, {"by_id": {"a": {"used": 190_000, "window": 0, "asking": asking}}}, 200_000, 0)
        watch = w.Watch()
        self.assertEqual([len(look(watch, True)), len(look(watch, False))], [0, 1])


class StateTime(unittest.TestCase):
    def test_restarts_with_each_state(self):
        def row(kind, clock, **extra):
            return json.dumps({"type": kind, "timestamp": f"2026-12-24T06:{clock}Z", "message": {"content": "x"}, **extra}).encode()
        r = w.Record(Path("x.jsonl"))
        r.read_line(row("user", "00:00"))
        r.read_line(row("assistant", "10:00"))
        start = r.asked
        look = lambda state, now: w.state_time({"id": "x", "state": state, "since": start - 7200}, {"times": {"x": (r.asked, r.moved)}}, now)
        self.assertEqual(look("working", start + 300), "5 min")
        self.assertEqual(look("idle", start + 610), "just now")        # finished at 10:00: starts again
        self.assertEqual(look("idle", start + 780), "3 min")
        r.read_line(row("user", "20:00"))
        r.read_line(row("user", "20:20", isMeta=True))                 # not from the user
        self.assertEqual(look("working", start + 1230), "30 s")        # new message: starts again
        self.assertEqual(w.state_time({"id": "y", "state": "idle", "since": start}, {"times": {}}, start + 3600), "open 1 h")

    def test_tool_results_are_not_messages(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "x.jsonl")
            rows = [{"type": "user", "timestamp": "2026-12-24T06:00:00Z", "message": {"content": "go"}},
                    {"type": "user", "timestamp": "2026-12-24T06:05:00Z", "message": {"content": [{"type": "tool_result", "tool_use_id": "t"}]}}]
            f.write_text("".join(json.dumps(x, separators=(",", ":")) + "\n" for x in rows))
            r = w.Record(f)
            r.refresh(f.stat())
            self.assertEqual(r.asked, w.moment(rows[0]))


class Split(unittest.TestCase):
    def test_by_project_and_model(self):
        a, b, copy = (w.Record(Path(n)) for n in ("a.jsonl", "b.jsonl", "c.jsonl"))
        a.read_line(reply("m1", 85, cwd="/p/shop"))
        a.read_line(reply("m2", 85, cwd="/p/shop/src"))        # same session, moved to a subfolder
        b.read_line(reply("m3", 5, cwd="/p/blog"))
        copy.read_line(reply("m1", 85, cwd="/p/shop"))         # a resumed copy counts once
        data = w.Reader.summary([a, b, copy], a.last["t"] + 1)
        self.assertEqual(w.biggest(data["split"], "folder"), [("shop", 200), ("blog", 20)])
        self.assertEqual(w.biggest(data["split"], "model"), [("Opus 5.6", 220)])
        self.assertEqual(w.biggest(data["split"], "model", data["days"][0][0]), [])

    def test_others_and_equal_names(self):
        split = {1: {"folder": {"/a/app": 5, "/b/app": 4, "/c": 3, "/d": 2, "/e": 1}}}
        self.assertEqual(w.biggest(split, "folder"), [("a/app", 5), ("b/app", 4), ("c", 3), ("2 others", 3)])


class Parsing(unittest.TestCase):
    def test_agents(self):
        rows = [{"status": "idle", "name": "b", "startedAt": 5000}, {"status": "busy", "name": "a", "sessionId": "x"},
                {"status": "waiting"}, {"state": "working"}]
        agents = w.parse_agents(json.dumps(rows))
        self.assertEqual([a["state"] for a in agents], ["working", "working", "waiting", "idle"])
        self.assertEqual((agents[-1]["name"], agents[-1]["since"]), ("b", 5))
        self.assertIsNone(w.parse_agents(None))

    def test_apps_as_claude_prints_them(self):
        text = ("Checking MCP server health…\n\n"
                "claude.ai Slack: https://x.example/mcp - ! Needs authentication\n"
                "claude.ai Gmail: https://x.example/mcp?key=SECRET - ✔ Connected\n"
                "plugin:design:asana: https://x.example (HTTP) - ✘ Failed to connect — Incompatible auth server\n"
                "plugin:design:gmail:  (HTTP) - Not configured\n")
        apps = w.parse_apps(text)
        self.assertEqual([(k, a["name"], a["state"]) for k, a in apps.items()], [
            ("claude.ai Gmail", "Gmail", "connected"), ("claude.ai Slack", "Slack", "sign in"),
            ("plugin:design:asana", "Asana (design)", "failed"), ("plugin:design:gmail", "Gmail (design)", "not set up")])
        self.assertEqual(w.apps_line(apps), "1 of 4 connected")
        self.assertNotIn("SECRET", str(apps))


class Connecting(unittest.TestCase):
    def test_claude_ai_apps_open_the_page(self):
        with mock.patch.object(w.webbrowser, "open") as page, mock.patch.object(w, "run_claude") as run:
            self.assertIsNone(w.connect("claude.ai Slack"))
            self.assertIsNone(w.disconnect("claude.ai Slack"))
        self.assertEqual(page.call_count, 2)
        run.assert_not_called()

    def test_other_apps_use_claude_code(self):
        with mock.patch.object(w, "run_claude", return_value="ok") as run:
            self.assertTrue(w.disconnect("plugin:design:slack"))
        run.assert_called_once_with("mcp", "logout", "plugin:design:slack", timeout=60, place=None)
        with mock.patch.object(w, "find_claude", return_value="claude"), mock.patch.object(w.subprocess, "Popen") as p:
            w.connect("plugin:design:slack")
        self.assertEqual(p.call_args[0][0], ["claude", "mcp", "login", "plugin:design:slack"])


class WindowsAndWsl(unittest.TestCase):
    """Claude Code used in both, on one computer."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dirs = {"Windows": Path(folder.name, "w"), "WSL": Path(folder.name, "l")}
        for i, (place, root) in enumerate(self.dirs.items()):
            (root / "projects/p").mkdir(parents=True)
            row = json.loads(reply(f"m{i}", 100 * (i + 1), cwd=("C:\\\\code\\\\shop", "/home/me/code/shop")[i]))
            row["timestamp"] = w.datetime.now(w.datetime.now().astimezone().tzinfo).isoformat()
            (root / f"projects/p/{place}.jsonl").write_text(json.dumps(row) + "\n", "utf-8")
        self.use(self.dirs)

    def use(self, dirs):
        for name, value in (("places", dirs), ("other_places", [])):
            patch = mock.patch.object(w, name, return_value=value)
            patch.start()
            self.addCleanup(patch.stop)

    def test_records_add_up_and_stay_when_wsl_stops(self):
        reader = w.Reader()
        data = reader.scan()
        self.assertEqual((data["days"][-1][1], data["both"]), (330, True))
        self.assertEqual({k: u["place"] for k, u in data["by_id"].items()}, {"Windows": "Windows", "WSL": "WSL"})
        self.use({"Windows": self.dirs["Windows"]})
        self.assertEqual(reader.scan()["days"][-1][1], 330)
        self.use({"Windows": self.dirs["Windows"], "WSL": self.dirs["Windows"]})       # one folder for both
        self.assertEqual(w.Reader().scan()["active"], 1)

    def test_same_project_name(self):
        with mock.patch.object(w, "WINDOWS", True):
            names = w.folder_names(["C:\\code\\shop", "/home/me/code/shop", "/home/me/blog"])
        self.assertEqual(list(names.values()), ["code/shop (Windows)", "code/shop (WSL)", "blog"])

    def test_agents_of_both(self):
        rows = {"Windows": [{"name": "a", "status": "idle", "sessionId": "1"}], "WSL": [{"name": "b", "status": "busy", "sessionId": "2"}]}
        answer = lambda *_, place: json.dumps(rows[place]) if rows[place] is not None else None
        with mock.patch.object(w, "run_claude", side_effect=answer):
            sessions = w.Open()
            both = [("b", "WSL"), ("a", "Windows")]
            look = lambda: [(a["name"], a["place"]) for a in sessions.look() or []]
            self.assertEqual(look(), both)
            rows["WSL"] = None                                     # one slow answer hides nothing, a longer silence does
            self.assertEqual([look() for _ in range(4)], [both] * 3 + [both[1:]])
            self.assertEqual(sessions.missing, ["WSL"])
            rows["Windows"] = None
            self.assertEqual([sessions.look() is None for _ in range(4)], [False] * 3 + [True])

    def test_apps_of_both(self):
        text = {"Windows": "claude.ai Gmail: x - ! Needs authentication\ngithub: x - ✔ Connected\n",
                "WSL": "claude.ai Gmail: x - ✔ Connected\ngithub: x - ✔ Connected\nfigma: x - ✔ Connected\n"}
        with mock.patch.object(w, "run_claude", side_effect=lambda *_, place, timeout: text[place]):
            apps, complete = w.all_apps()
            self.assertTrue(all(a["state"] == "connected" for a in apps.values()))
            self.assertEqual({k: a["place"] for k, a in apps.items()},
                             {"figma": "WSL", "github Windows": "Windows", "github WSL": "WSL", "claude.ai Gmail": "WSL"})
            self.assertTrue(complete)
            text["WSL"] = None
            self.assertEqual((list(w.all_apps()[0]), w.all_apps()[1]), (["github", "claude.ai Gmail"], False))

    def test_commands_go_to_the_right_one(self):
        with mock.patch.object(w, "find_claude", return_value="claude.exe"):
            self.assertEqual(w.claude_command(["x"], place="Windows"), ["claude.exe", "x"])
            self.assertEqual(w.claude_command(["x"], place="WSL")[0], "wsl.exe")
            self.use({"Windows": self.dirs["Windows"]})            # WSL isn't running: don't start it
            self.assertIsNone(w.claude_command(["x"], place="WSL"))


class OtherAis(unittest.TestCase):
    """Codex and Gemini CLI. The rows follow the formats in their public source code."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root, self.now = Path(folder.name), time.time()
        for name, value in (("places", {"": self.root / "claude"}), ("other_places", [
                ("Codex", "", self.root / "codex"), ("Gemini", "", self.root / "gemini")])):
            patch = mock.patch.object(w, name, return_value=value)
            patch.start()
            self.addCleanup(patch.stop)

    def at(self, seconds):
        return w.datetime.fromtimestamp(self.now + seconds, w.datetime.now().astimezone().tzinfo).isoformat()

    def write(self, name, *rows, whole=False):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w" if whole else "a", encoding="utf-8") as f:
            f.write(json.dumps(rows[0]) if whole else "".join(json.dumps(r) + "\n" for r in rows))
        return path

    def codex(self, seconds, kind, **body):
        return {"timestamp": self.at(seconds), "type": kind, "payload": body}

    def used(self, seconds, total, last=(1000, 800, 50)):
        use = lambda i, c, o: {"input_tokens": i, "cached_input_tokens": c, "output_tokens": o,
                               "reasoning_output_tokens": 10, "total_tokens": i + o}
        return self.codex(seconds, "event_msg", type="token_count", info={
            "last_token_usage": use(*last), "total_token_usage": use(*total), "model_context_window": 272_000})

    def start(self, seconds=-60, **more):
        return [self.codex(seconds, "session_meta", id="x", cwd="/work/shop", source="cli", **more),
                self.codex(seconds, "turn_context", cwd="/work/shop", model="gpt-5-codex")]

    def today(self, data):
        return sum(kinds["ai"].get(ai, 0) for kinds in data["split"].values() for ai in ("Codex", "Gemini"))

    def test_codex_counts_each_reply_once(self):
        name = "codex/2026/12/24/rollout-a.jsonl"
        self.write(name, *self.start(), self.codex(-50, "event_msg", type="task_started"),
                   self.codex(-45, "event_msg", type="token_count", info=None),
                   self.used(-40, (1000, 800, 50)), self.used(-39, (1000, 800, 50)))
        reader = w.Reader()
        data = reader.scan()
        self.assertEqual((self.today(data), data["cached"] if self.same_day() else 800), (250, 800))
        self.assertEqual([(a["ai"], a["name"], a["state"]) for a in data["others"]], [("Codex", "shop", "working")])
        self.assertEqual((data["sessions"], data["by_id"]), ([], {}))          # no context ring and no + for it
        self.write(name, self.used(-20, (2000, 1600, 100)), self.codex(-10, "event_msg", type="task_complete"))
        data = reader.scan()
        self.assertEqual((self.today(data), data["others"][0]["state"]), (500, "idle"))

    def same_day(self):
        return w.date.fromtimestamp(self.now - 60) == w.date.today()

    def test_a_codex_fork_does_not_count_its_parents_replies(self):
        self.write("codex/rollout-b.jsonl", *self.start(forked_from_id="old"), self.used(-59.9, (1000, 800, 50)),
                   self.codex(-59.9, "session_meta", id="old", cwd="/work/other"),
                   self.used(-30, (3000, 800, 70), (2000, 0, 20)))
        data = w.Reader().scan()
        self.assertEqual((self.today(data), data["others"][0]["name"]), (2020, "shop"))

    def test_codex_subagents_are_not_listed(self):
        self.write("codex/rollout-c.jsonl", *self.start(parent_thread_id="x"), self.used(-30, (1000, 800, 50)))
        data = w.Reader().scan()
        self.assertEqual((self.today(data), data["others"], data["subs"]), (250, [], 1))

    def said(self, key, seconds, kind, **more):
        return {"id": key, "timestamp": self.at(seconds), "type": kind, "content": "private words", **more}

    TOKENS = {"input": 1000, "cached": 600, "output": 40, "thoughts": 10, "tool": 5, "total": 1055}

    def test_gemini(self):
        chats = "gemini/shop/chats/"
        self.write(chats + "session-1.jsonl", {"sessionId": "s", "projectHash": "h", "startTime": self.at(-90)},
                   self.said("u", -80, "user"), {"$set": {"lastUpdated": self.at(-80)}},
                   self.said("g", -70, "gemini", model="gemini-3-pro"))
        (self.root / "gemini/shop/.project_root").write_text("/work/api\n", "utf-8")
        reader = w.Reader()
        data = reader.scan()
        self.assertEqual((self.today(data), data["others"][0]["name"], data["others"][0]["state"]), (0, "api", "idle"))
        tool = self.said("g", -70, "gemini", model="gemini-3-pro", tokens=self.TOKENS, toolCalls=[{"id": "t"}])
        self.write(chats + "session-1.jsonl", tool, tool)                       # the same message, written again
        self.write(chats + "s/sub.jsonl", {"sessionId": "sub", "startTime": self.at(-60)},
                   self.said("h", -50, "gemini", model="gemini-3-flash", tokens=self.TOKENS))
        data = reader.scan()
        self.assertEqual((self.today(data), [a["state"] for a in data["others"]], data["subs"]), (910, ["working"], 1))
        self.assertNotIn("private words", str(data))

    def test_gemini_older_files_are_one_piece(self):
        chat = lambda *rows: {"sessionId": "s", "startTime": self.at(-90), "messages": list(rows)}
        first, second = (self.said(k, -50, "gemini", model="m", tokens=self.TOKENS) for k in "ab")
        self.write("gemini/0a1b/chats/session-1.json", chat(first), whole=True)
        reader = w.Reader()
        self.assertEqual(self.today(reader.scan()), 455)
        self.write("gemini/0a1b/chats/session-1.json", chat(first, second), whole=True)
        data = reader.scan()
        self.assertEqual((self.today(data), data["others"][0]["name"]), (910, "Gemini session"))

    def test_one_can_be_switched_off(self):
        self.write("codex/rollout-d.jsonl", *self.start(), self.used(-30, (1000, 800, 50)))
        reader = w.Reader()
        self.assertEqual(self.today(reader.scan()), 250)
        reader.hide = ("Codex",)
        self.assertIsNone(reader.scan())

    def test_one_list_with_claude(self):
        other = {"ai": "Codex", "name": "shop", "state": "working", "id": "x", "folder": None, "since": 5, "place": ""}
        claude = {"name": "docs", "state": "idle", "id": "c", "folder": None, "since": 9, "place": ""}
        data = {"others": [other], "active": 1, "subs": 0}
        self.assertEqual(w.with_others([claude], data), [other, claude])
        self.assertEqual(w.with_others(None, data), [other])                    # no Claude Code here
        self.assertIsNone(w.with_others(None, {**data, "active": 2}))           # Claude is active but can't be listed
        self.assertIsNone(w.with_others(None, None))

    def test_alerts_name_the_ai(self):
        watch, agent = w.Watch(), {"ai": "Codex", "name": "shop", "id": "x"}
        watch.look([{**agent, "state": "working"}], None, 200_000, 0)
        self.assertEqual(watch.look([{**agent, "state": "idle"}], None, 200_000, 60), [("Codex is done", "shop has finished")])

    def test_a_stopped_wsl_is_left_alone(self):
        with mock.patch.object(w, "WINDOWS", True), mock.patch.dict(os.environ, {"CODEX_HOME": str(self.root / "none")}), \
                mock.patch.object(w, "HOME", self.root / "nobody"):
            (self.root / ".codex/sessions").mkdir(parents=True)
            for running, found in ((True, [("Codex", "WSL", self.root / ".codex/sessions")]), (False, [])):
                with mock.patch.dict(w.wsl_found, {"home": self.root, "running": running}, clear=True):
                    self.assertEqual(REAL_OTHER_PLACES(), found)


class FindingPlaces(unittest.TestCase):
    def test_wsl_is_not_started_when_windows_has_records(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(w, "WINDOWS", True), \
                mock.patch.object(w, "find_claude", return_value=None), \
                mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(Path(folder, "w"))}):
            wsl = Path(folder, "l")
            (wsl / "projects").mkdir(parents=True)
            with mock.patch.object(w, "wsl_dir", return_value=wsl) as ask:
                self.assertEqual(w.places(), {"WSL": wsl})
                ask.assert_called_with(start=True)
                Path(folder, "w/projects").mkdir(parents=True)
                self.assertEqual(list(w.places()), ["Windows", "WSL"])
                ask.assert_called_with(start=False)
                ask.return_value = None
                self.assertEqual(list(w.places()), ["Windows"])

    def test_running_is_read_from_windows_own_list(self):
        def listed(command, **_):
            names = "Ubuntu\r\n" if "--running" in command else "Ubuntu\r\nother\r\n"
            return mock.Mock(stdout=(names if listed.on else "None are running.\r\n" if "--running" in command else names).encode("utf-16-le"))
        with mock.patch.object(w.subprocess, "run", side_effect=listed):
            for listed.on in (True, False):
                self.assertEqual(w.wsl_running(), listed.on)


class Alerts(unittest.TestCase):
    def look(self, watch, state, now, used=0, name="demo"):
        agents = [{"id": "x", "name": name, "state": state, "since": 0}]
        data = {"by_id": {"x": {"used": used, "window": 200_000}}}
        return [title for title, _ in watch.look(agents, data, 200_000, now)]

    def test_done_and_waiting(self):
        n = w.Watch()
        self.assertEqual(self.look(n, "working", 0), [])
        self.assertEqual(self.look(n, "working", 40), [])
        self.assertEqual(self.look(n, "idle", 50), ["Claude is done"])
        self.assertEqual(self.look(n, "idle", 60), [])
        self.assertEqual(self.look(n, "working", 70), [])
        self.assertEqual(self.look(n, "idle", 80), [])              # short work: no alert
        self.assertEqual(self.look(n, "waiting", 90), ["Claude needs you"])
        self.assertEqual(self.look(n, "waiting", 100), [])          # once, not every 10 seconds
        self.assertEqual(n.look(None, None, 200_000, 110), [])

    def test_context_warns_once(self):
        n = w.Watch()
        self.assertEqual(self.look(n, "working", 0, 150_000), [])
        self.assertEqual(self.look(n, "working", 10, 160_000), ["Context 80% full"])
        self.assertEqual(self.look(n, "working", 20, 170_000), [])
        self.assertEqual(self.look(n, "working", 30, 20_000), [])   # compacted
        self.assertEqual(self.look(n, "working", 40, 170_000), ["Context 85% full"])

    def test_start_is_quiet_about_old_sessions(self):
        self.assertEqual(self.look(w.Watch(), "idle", 0, 190_000), [])
        self.assertEqual(self.look(w.Watch(), "waiting", 0), [])
        self.assertEqual(self.look(w.Watch(), "working", 0, 190_000), ["Context 95% full"])


class OneWidget(unittest.TestCase):
    def test_second_start_calls_the_first(self):
        self.assertFalse(w.already_open("agent-dock-test"))
        self.assertFalse(w.already_open.asked())
        code = "import sys, agent_dock as w; sys.exit(w.already_open('agent-dock-test'))"
        run = subprocess.run([sys.executable, "-B", "-c", code], cwd=w.HOME,
                             env={**w.os.environ, "PYTHONPATH": str(Path(w.__file__).parent)})
        self.assertEqual(run.returncode, 1)
        self.assertTrue(w.already_open.asked())
        self.assertFalse(w.already_open.asked())       # once


@unittest.skipUnless(sys.platform == "linux" and w.font_files(), "needs Linux fonts")
class SmoothLetters(unittest.TestCase):
    def test_draws_and_measures(self):
        letters = w.Letters()
        self.assertTrue(letters.works)
        self.assertLess(letters.measure("ill", 40), letters.measure("WWW", 40))
        self.assertGreater(letters.measure("Agents", 40, True), 0)
        wide, shape = letters.glyph("l", 40, False)            # a plain upright bar
        left, top, cols, cells = shape
        self.assertTrue(20 < len(cells) // cols < 40)
        self.assertGreater(max(cells), 0.95)
        ring = letters.glyph("O", 40, False)[1]                # the middle is open
        rows = len(ring[3]) // ring[2]
        self.assertEqual(ring[3][rows // 2 * ring[2] + ring[2] // 2], 0)
        picture = letters.picture("Né 46%…", 20, False, "#ffffff")
        self.assertEqual(w.struct.unpack(">II", picture[16:24]), (letters.measure("Né 46%…", 20) + 4, 27))

    def test_unreadable_files_are_skipped(self):
        self.assertFalse(w.Letters([(w.__file__, None), ("/no/such.ttf", None)]).works)


class Size(unittest.TestCase):
    def test_stays_in_steps_and_within_limits(self):
        self.assertEqual([w.new_size(x) for x in (1, 1.26, 0.1, 9)], [1.0, 1.25, 0.8, 2.5])
        self.assertEqual(w.new_size(2, 1.48), 1.45)                # no larger than the screen
        self.assertEqual([w.new_size(x) for x in (None, "big", float("nan"), float("inf"))], [1.0] * 4)


class Icon(unittest.TestCase):
    def test_every_icon_can_be_drawn_without_an_icon_font(self):
        self.assertEqual(set(w.LINES), set(w.ICONS))
        for name in w.LINES:
            picture = w.line_icon(name, 13, "#11CAE6")
            size = w.struct.unpack(">I", picture[33:37])[0]
            rows = w.zlib.decompress(picture[41:41 + size])
            strength = [rows[y * 53 + 1 + x * 4 + 3] for y in range(13) for x in range(13)]
            self.assertGreater(max(strength), 200, name)
            self.assertEqual(strength.count(0) > 40, True, name)

    def test_png_and_ico(self):
        png = w.icon_png(16)
        self.assertEqual(png[:8] + png[12:24], b"\x89PNG\r\n\x1a\nIHDR" + bytes([0, 0, 0, 16] * 2))
        ico = w.icon_ico((16, 32))
        self.assertEqual(ico[:6], bytes([0, 0, 1, 0, 2, 0]))
        size, at = w.struct.unpack_from("<II", ico, 6 + 16 + 8)
        self.assertEqual(ico[at:at + size], w.icon_png(32))
        self.assertIsNone(w.icon_color(-0.99, -0.99))              # clear corners

    @unittest.skipUnless(w.WINDOWS, "Windows only")
    def test_tray(self):
        asked = []
        tray = w.Tray(asked.append)
        tray.ready.wait(20)
        self.assertTrue(tray.shown)
        tray.say("Test")
        tray.user.SendMessageW(tray.hwnd, 0x8001, 1, 0x0202)       # a click on it
        self.assertEqual(asked, ["toggle"])
        tray.close()
        time.sleep(0.3)
        self.assertFalse(tray.shown)


class Moves(unittest.TestCase):
    def agents(self, **states):
        return [{"id": key, "name": key, "state": state} for key, state in states.items()]

    def test_moves_only_for_news(self):
        m = w.Motion()
        self.assertFalse(m.look(self.agents(a="working", b="waiting"), "a", 90, 10))
        self.assertEqual((m.need, m.done, m.roll[2], m.bells), (-w.DAY, -w.DAY, -w.DAY, {}))     # the first look: nothing is new
        m.look(self.agents(a="waiting", b="waiting"), "a", 90, 20)
        self.assertEqual((m.need, m.done, m.roll, m.bells), (20, -w.DAY, (1, 0, 20), {"a": 20}))
        m.look(self.agents(a="waiting", b="waiting"), "a", 90, 30)
        self.assertEqual((m.need, m.roll[2]), (20, 20))                # once, not at every look
        m.look(None, None, None, 35)                                   # Claude Code didn't answer: nothing changed
        m.look(self.agents(a="working"), "a", 90, 40)
        self.assertEqual((m.roll, m.bells), ((0, 1, 40), {}))
        m.look(self.agents(a="idle"), "a", 90, 50)
        self.assertEqual((m.done, m.roll), (50, (1, 0, 50)))

    def test_beats_when_the_same_session_passes_80(self):
        m = w.Motion()
        looks = [("a", 70), ("a", 80), ("a", 85), ("a", 20), ("a", None), ("a", 81), ("b", 90), ("a", 90)]
        self.assertEqual([m.look([], s, pct, 0) for s, pct in looks], [False, True, False, False, False, True, False, False])

    def test_glances_around_the_clock(self):
        at, seen = 0, []
        for _ in w.GLANCES:
            look, left = w.glance(at + 0.001)
            seen.append(look)
            self.assertGreater(left, 0)
            at += left + 0.001
        self.assertEqual(seen, [look for look, _ in w.GLANCES])

    def test_everything_comes_to_rest(self):
        self.assertEqual([w.beat_size(46, x) for x in (-1, 0, w.BEAT, 99)], [46] * 4)
        self.assertEqual(max(w.beat_size(46, i / 100) for i in range(62)), 52)
        self.assertTrue(all(w.beat_size(47, i / 100) % 2 for i in range(62)))
        self.assertEqual([w.rock(x) for x in (0, w.ROCK, 99)], [0] * 3)
        self.assertTrue(all(abs(w.rock(i / 100)) <= 24 for i in range(150)))
        self.assertEqual((w.roll_at(0), w.roll_at(99)), ((True, 0, 1), (False, 0, 1)))

    def test_pictures(self):
        def strength(picture, size, x, y):
            length = w.struct.unpack(">I", picture[33:37])[0]
            return w.zlib.decompress(picture[41:41 + length])[y * (4 * size + 1) + 1 + 4 * x + 3]
        looks = {look: w.move_png("robot", look, 34, "#ffffff") for look in ("ahead", "left", "right", "shut")}
        self.assertEqual(len(set(looks.values())), 4)
        self.assertEqual(looks["ahead"], w.line_icon("agents", 34, "#ffffff"))      # the still icon, when nothing moves
        self.assertEqual(w.move_png("bell", 0, 13, w.RED), w.line_icon("waiting", 13, w.RED))
        self.assertEqual(len({w.move_png("tick", i, 20, "#ffffff") for i in range(9)}), 9)
        start, middle, end = (w.move_png("nudge", i, 28, "#ffffff") for i in (0, 10, 48))
        self.assertEqual([strength(x, 28, 14, 14) for x in (start, end)], [0, 255])
        self.assertGreater(strength(middle, 28, 14 + 7, 14), 0)        # a ripple on its way
        self.assertEqual(strength(end, 28, 14 + 7, 14), 0)


class TopBar(unittest.TestCase):
    def test_messages(self):
        for kind, value in (("s", "Größe"), ("y", 7), ("b", 1), ("o", "/a"), ("ai", [1, -2]), ("as", []), ("(si)", ("a", 2)),
                            ("a{sv}", {"a": ("x", -5), "b": ("as", ["c"])}), ("a(iiay)", [(1, 1, b"abcd")]), ("a{st}", {})):
            for start in (0, 3):                                   # values are lined up from the start of the message
                out = bytearray(start)
                w.bus_put(out, kind, value)
                back, end = w.bus_get(bytes(out), start, kind)
                plain = {"a{sv}": {"a": -5, "b": ["c"]}, "a(iiay)": [(1, 1, list(b"abcd"))]}.get(kind, value)
                self.assertEqual((back, end), (plain, len(out)), kind)
        self.assertEqual(w.bus_kinds("ia{sv}av(sa(ii))s"), ["i", "a{sv}", "av", "(sa(ii))", "s"])

    @unittest.skipUnless(shutil.which("dbus-daemon"), "needs a message bus")
    def test_icon(self):
        sys.path.insert(0, str(Path(__file__).parent / "tools"))
        from pretend_tray import PretendTray
        bus = subprocess.Popen(["dbus-daemon", "--session", "--nofork", "--print-address"], stdout=subprocess.PIPE, text=True)
        self.addCleanup(bus.stdout.close)
        self.addCleanup(bus.wait)
        self.addCleanup(bus.kill)

        def until(ready):
            end = time.time() + 10
            while not ready() and time.time() < end:
                time.sleep(0.02)
            self.assertTrue(ready())
        asked, got = [], []
        with mock.patch.dict(os.environ, {"DBUS_SESSION_BUS_ADDRESS": bus.stdout.readline().strip()}):
            icon = w.TopBar(asked.append)                          # first, as at sign-in: the top bar comes later
            until(lambda: icon.line and not icon.waiting)
            self.assertFalse(icon.shown)
            with mock.patch("builtins.print"):
                tray = PretendTray()
                until(lambda: icon.shown)
        address, path = tray.icons[0]

        def ask(face, name, kinds="", values=()):
            got.clear()
            tray.call(address, path, face, name, kinds, values, lambda fine, back: got.append((fine, back)))
            until(lambda: got)
            return got[0]
        fine, back = ask("org.freedesktop.DBus.Properties", "GetAll", "s", (icon.ITEM,))
        self.assertTrue(fine)
        self.assertEqual((back[0]["Status"], back[0]["Menu"]), ("Active", path))
        self.assertTrue(all(len(dots) == wide * high * 4 for wide, high, dots in back[0]["IconPixmap"]))
        icon.say("1 of 2 working")
        layout = ask(icon.MENU, "GetLayout", "iias", (0, -1, []))[1][1]
        self.assertEqual([item[1]["label"] for item in layout[2]], ["1 of 2 working", "Show or hide the widget", "Quit"])
        for item in (1, 2, 3):
            self.assertTrue(ask(icon.MENU, "Event", "isvu", (item, "clicked", ("i", 0), 0))[0])
        self.assertEqual(asked, ["toggle", "quit"])
        self.assertFalse(ask(icon.MENU, "Nonsense")[0])
        tray.close()                                               # the top bar goes away
        until(lambda: not icon.shown)
        icon.close()


class Uninstall(unittest.TestCase):
    def run_in(self, home, folder):
        program = Path(home, folder, "agent_dock.py")
        (program.parent / "logos").mkdir(parents=True)
        program.touch()
        (program.parent / "logos/slack.png").touch()
        with mock.patch.multiple(w, HOME=Path(home), __file__=str(program)):
            return w.remove_program(), program

    def test_removes_only_the_installed_folder(self):
        with tempfile.TemporaryDirectory() as d:
            gone, program = self.run_in(d, "agent-dock")
            self.assertTrue(gone and not program.parent.exists())
            gone, program = self.run_in(d, "Projects/widget")
            self.assertTrue(not gone and program.is_file() and (program.parent / "logos/slack.png").is_file())

    def test_keeps_files_that_are_not_ours(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "agent-dock").mkdir()
            Path(d, "agent-dock/my notes.txt").touch()
            gone, program = self.run_in(d, "agent-dock")
            self.assertFalse(gone)
            self.assertEqual([p.name for p in program.parent.iterdir()], ["my notes.txt"])


class NewSession(unittest.TestCase):
    def test_takes_only_what_was_said(self):
        rows = [{"type": "user", "cwd": "/p", "message": {"content": "<ide_opened_file>secret</ide_opened_file>Do it"}},
                {"type": "assistant", "message": {"content": [{"type": "thinking", "thinking": "hmm"}, {"type": "text", "text": "Done"}]}},
                {"type": "user", "message": {"content": [{"type": "tool_result", "content": "output"}]}},
                {"type": "user", "isMeta": True, "message": {"content": "meta"}},
                {"type": "assistant", "isSidechain": True, "message": {"content": "side"}}]
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "s.jsonl")
            f.write_text("\n".join(map(json.dumps, rows)))
            self.assertEqual(w.session_text(f), ("USER: Do it\n\nASSISTANT: Done", "/p"))
            f.write_text("\n".join(json.dumps({"type": "user", "message": {"content": c * 50_000}}) for c in "abc"))
            text, _ = w.session_text(f)
            self.assertLess(len(text), w.SUMMARY_ROOM + 50)
            self.assertTrue(text.startswith("USER: a") and text.endswith("c"))

    def test_folder_inside_wsl(self):
        self.assertEqual(w.folder_uri(r"\\wsl.localhost\Ubuntu\home\me\.claude\projects\p\s.jsonl", "/home/me/my app"),
                         "vscode-remote://wsl+Ubuntu/home/me/my%20app")

    def test_opens_the_project_of_an_agent(self):
        agent = w.parse_agents(json.dumps([{"cwd": "/home/me/app", "status": "busy"}]))[0]
        with mock.patch.object(w, "find_vscode", return_value="code"), mock.patch.object(w.subprocess, "Popen") as p:
            self.assertTrue(w.open_project(r"\\wsl.localhost\Ubuntu\home\me\.claude", agent["folder"]))
        self.assertEqual(p.call_args[0][0], ["code", "--folder-uri", "vscode-remote://wsl+Ubuntu/home/me/app"])
        with mock.patch.object(w, "find_vscode", return_value=None):
            self.assertFalse(w.open_project("/x", "/p"))

    def test_opens_vscode_without_sending(self):
        with mock.patch.object(w, "find_vscode", return_value="code"), mock.patch.object(w.subprocess, "Popen") as p, \
                mock.patch.object(w.time, "sleep"):
            self.assertTrue(w.open_session("/s.jsonl", None, "a & b?"))
        self.assertEqual(p.call_args[0][0][-1], "vscode://anthropic.claude-code/open?prompt=a%20%26%20b%3F")
        with mock.patch.object(w, "find_vscode", return_value=None):
            self.assertFalse(w.open_session("/s.jsonl", "/p", "x"))


class Dream(unittest.TestCase):
    def scene(self, **more):
        return {"place": "city", "mood": "dusk", "action": "run", "line": "You run.", "props": ["tests"],
                "say": {"who": "you", "words": "Go!"}, **more}

    def test_hides_keys_and_addresses(self):
        for text in ("my key is sk-ant-REDACTED ok", "API_KEY=hunter2xyz", 'password: "hunter2xyz"', "the password is hunter2xyz",
                     "postgres://me:hunter2xyz@db/x", "ghp_0123456789hunter2xyzABCDEFGHIJ", "write to hunter2xyz@example.com",
                     "-----BEGIN PRIVATE KEY-----\nhunter2xyz\n-----END PRIVATE KEY-----"):
            self.assertNotIn("hunter2xyz", w.masked(text), text)
            self.assertNotIn("sk-ant-REDACTED", w.masked(text))
        plain = "Fix the token counter in agent_dock.py, then run test_linux_windows.sh. The secret garden is lovely."
        self.assertEqual(w.masked(plain), plain)

    def test_reads_every_session_and_shares_the_room(self):
        with tempfile.TemporaryDirectory() as d:
            def session(name, age, *rows):
                f = Path(d, name)
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text("\n".join(json.dumps({"type": who, "cwd": "/work/shop", "message": {"content": words}}) for who, words in rows))
                w.os.utime(f, (1e9 - age, 1e9 - age))
            session("p/old.jsonl", 900, ("user", "OLD " + "o" * 1400), *[("assistant", "x" * 390)] * 9)
            session("p/new.jsonl", 1, ("user", "short and NEW"), ("assistant", "yes"))
            session("p/s/subagents/sub.jsonl", 1, ("user", "SUBAGENT"))
            session("q/empty.jsonl", 1, ("assistant", "nobody asked"))
            session("q/other.jsonl", 2000, ("user", "ELSEWHERE"))
            text, sessions = w.dream_material([Path(d, "p"), Path(d, "q")], 1500)       # as from Windows and WSL
        self.assertEqual(sessions, 3)
        self.assertIn("ELSEWHERE", text)
        self.assertLess(text.index("NEW"), text.index("OLD"))
        self.assertNotIn("SUBAGENT", text)
        self.assertIn("project shop", text)
        self.assertTrue(1400 < len(text) < 1545)                       # the long one got what the short one left

    def test_only_a_clean_story_gets_through(self):
        scenes = [self.scene() for _ in range(8)]
        scenes[2] = self.scene(place="<script>", action="explode", props=["a" * 99, 7], say="hm", line="  You\n fall. ")
        story = w.parse_dream("Here it is:\n```json\n" + json.dumps({"title": "T" * 99, "scenes": scenes, "more": "x"}) + "\n```")
        self.assertEqual([s["action"] for s in story["scenes"]], ["sleep", "run", "walk", "run", "run", "run", "run", "wake"])
        self.assertEqual([story["scenes"][i]["place"] for i in (0, 2, 7)], ["room", "sea", "room"])
        self.assertEqual((story["scenes"][2]["props"], story["scenes"][2]["line"]), (["a" * 20], "You fall."))
        self.assertEqual((len(story["title"]), set(story)), (60, {"title", "title_ja", "scenes"}))
        for bad in (None, "", "no", "{}", '{"scenes": 3}', json.dumps({"scenes": scenes[:2]}), json.dumps({"scenes": [self.scene(line="")] * 8})):
            self.assertIsNone(w.parse_dream(bad), bad)

    def test_formats_rotate_and_the_player_knows_them(self):
        seen, kind = [], None
        for _ in range(7):
            kind = w.next_dream(kind)
            seen.append(kind)
        self.assertEqual(seen, [*w.DREAM_FORMATS, "shonen"])
        page = w.DREAM_PAGE.read_text("utf-8")
        at = [page.index(f"\n {kind}:{{name:") for kind in w.DREAM_FORMATS]
        self.assertEqual(at, sorted(at))                               # the same order, for "Next dream" at the end
        for place in w.DREAM_PLACES:
            self.assertIn(f"\n {place}(s", page)
        for action in w.DREAM_ACTIONS:
            self.assertIn(f"sc.action==='{action}'", page)

    def test_asks_without_tools_and_sends_the_order_first(self):
        with mock.patch.object(w, "run_claude", return_value=json.dumps({"title": "T", "scenes": [self.scene()] * 8})) as run:
            self.assertEqual(w.write_dream("MATERIAL", "ink")["format"], "ink")
        self.assertTrue({"--tools=", "--safe-mode", "--no-session-persistence"} <= set(run.call_args[0]))
        self.assertTrue(run.call_args[1]["text"].endswith("=\nMATERIAL"))
        self.assertFalse(any('"' in x or "\n" in x for x in run.call_args[0]))

    def test_shown_from_memory_to_who_knows_the_address(self):
        from urllib.error import HTTPError
        from urllib.request import urlopen
        story = {"title": "</script><b>", "scenes": []}
        page = w.dream_page(story)
        self.assertNotIn(b"</script><b>", page)
        self.assertEqual(page.count(b"</script>"), w.DREAM_PAGE.read_bytes().count(b"</script>"))
        stage = w.DreamStage()
        first = stage.show(page)
        with urlopen(first, timeout=5) as answer:
            self.assertEqual((answer.read(), answer.headers["Cache-Control"]), (page, "no-store"))
        second = stage.show(b"two")
        for gone in (first, second.rsplit("/", 1)[0] + "/", second + "x"):
            with self.assertRaises(HTTPError) as error:
                urlopen(gone, timeout=5)
            error.exception.close()
        stage.server.shutdown()
        stage.server.server_close()


class Logos(unittest.TestCase):
    def test_names_find_their_logo(self):
        for name, file in (("Atlassian MCP", "atlassian"), ("Google calendar (design)", "google-calendar"),
                           ("Apollo.io", "apollo"), ("Coditas-lms-uat (lms)", "coditas")):
            self.assertEqual(w.logo_file(name).stem, file)
        self.assertIsNone(w.logo_file("ORIO"))
        self.assertIsNone(w.logo_file("../../x"))

    def test_shrinks_and_fades(self):
        full = w.logo_image([["#ffffff"] * 64] * 64, 16, "#000000")
        half = w.logo_image([["#ffffff"] * 64] * 64, 16, "#000000", 0.5)
        middle = -3 * (8 * 16 + 8)
        self.assertEqual((len(full), full[middle], half[middle]), (len(b"P6 16 16 255\n") + 768, 255, 128))
        self.assertEqual(full[-1], 0)          # the corner is rounded off


class Startup(unittest.TestCase):
    def test_waits_for_the_file_then_runs_it(self):
        with tempfile.TemporaryDirectory() as d:
            script, done = Path(d, "late.py"), Path(d, "done")
            run = subprocess.Popen([sys.executable, "-c", w.startup_code(script)])
            time.sleep(0.5)
            self.assertIsNone(run.poll())
            script.write_text(f"open({str(done)!r}, 'w').write(__name__)")
            self.assertEqual(run.wait(10), 0)
            self.assertEqual(done.read_text(), "__main__")


class Rings(unittest.TestCase):
    def test_filled_part(self):
        def at(pct, x, y, size=40):
            data = w.ring_image(size, pct, "#ff0000", "#ff0000", "#00ff00", "#0000ff")
            start = len(data) - 3 * size * size + 3 * (y * size + x)
            return tuple(data[start:start + 3])
        self.assertEqual(at(50, 37, 20), (255, 0, 0))      # right side: filled
        self.assertEqual(at(50, 2, 20), (0, 255, 0))       # left side: track
        self.assertEqual(at(50, 20, 20), (0, 0, 255))      # middle: background
        self.assertEqual(at(0, 37, 20), (0, 255, 0))
        self.assertEqual(at(100, 2, 20), (255, 0, 0))


class ThisComputer(unittest.TestCase):
    def test_real_reading(self):
        c = w.Computer()
        self.assertIsNone(c.read()["cpu"])      # needs two readings: never a made-up number
        time.sleep(0.5)
        now = c.read()
        self.assertTrue(0 <= now["cpu"] <= 100)
        self.assertTrue(0 < now["used"] < now["total"])
        self.assertGreater(now["processes"], 1)

        self.assertTrue(any(a["ram"] > 0 for a in now["apps"]))

    def test_busiest_adds_up_an_app(self):
        old = {1: ("chrome.exe", 1.0, 5), 2: ("chrome.exe", 1.0, 5)}
        new = {1: ("chrome.exe", 2.0, 10), 2: ("chrome.exe", 2.0, 20), 3: ("new.exe", 9.0, 1)}
        with mock.patch.object(w.os, "cpu_count", return_value=4):
            apps = {a["name"]: a for a in w.busiest(old, new, 2)}
        self.assertEqual((apps["Chrome"]["cpu"], apps["Chrome"]["ram"]), (25, 30))
        self.assertEqual(apps["New"]["cpu"], 0)            # just started: no made-up number

    def test_cpu_share(self):
        self.assertEqual(w.cpu_percent((100, 1000), (150, 1200)), 75)
        self.assertIsNone(w.cpu_percent((100, 1000), (100, 1000)))


class FindClaude(unittest.TestCase):
    def test_newest_editor_extension(self):
        with tempfile.TemporaryDirectory() as d:
            for i, v in enumerate(("2.1.9", "2.1.10")):
                f = Path(d, f".vscode-server/extensions/anthropic.claude-code-{v}-linux-x64/resources/native-binary/claude")
                f.parent.mkdir(parents=True)
                f.touch()
                w.os.utime(f, (i + 1, i + 1))
            self.assertIn("2.1.10", w.editor_claude(Path(d), "claude"))
            self.assertIsNone(w.editor_claude(Path(d, "none"), "claude"))


if __name__ == "__main__":
    unittest.main()
