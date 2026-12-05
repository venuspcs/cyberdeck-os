#!/usr/bin/env python3
"""Idle scheduling for the desktop window. No Qt and no display."""
import sys
from pathlib import Path

DESKTOP = Path(__file__).resolve().parents[1] / "desktop"
sys.path.insert(0, str(DESKTOP))
import idle_poll  # noqa: E402


def expect(cond, message):
    if not cond:
        raise SystemExit(message)


def main():
    expect(idle_poll.poll_interval_ms(True) == 2000, "active poll stays at 2s")
    expect(idle_poll.poll_interval_ms(False) == 30000, "idle poll backs off")
    quiet = {"status": {"self": {"name": "a", "load": "0"}, "peers": []}, "jobs": [], "root": []}
    expect(not idle_poll.poll_is_active(quiet, 0), "no jobs is idle")
    expect(idle_poll.poll_is_active(quiet, 1), "a chat stream is active")
    running = {"status": {"self": {}}, "jobs": [{"status": "running"}], "root": []}
    expect(idle_poll.poll_is_active(running, 0), "a running job is active")
    expect(not idle_poll.poll_is_active(None, 0), "a missing service is not a fast poll")
    expect(idle_poll.poll_fingerprint(None) is None, "down service has no fingerprint")
    same = idle_poll.poll_fingerprint(quiet)
    expect(same == idle_poll.poll_fingerprint(quiet), "unchanged status does not repaint")
    changed = {"status": {"self": {"name": "a", "load": "1"}, "peers": []}, "jobs": [], "root": []}
    expect(same != idle_poll.poll_fingerprint(changed), "a load change is visible")
    expect(not idle_poll.orb_should_animate("idle", False, True, False), "idle orb does not animate")
    expect(idle_poll.orb_should_animate("thinking", False, True, False), "thinking orb animates")
    expect(not idle_poll.orb_should_animate("thinking", False, True, True), "a minimised orb stops")
    string_model = idle_poll.job_row({"id": "abc", "status": "running", "model": "qwen3:8b", "task": "hello"})
    expect(string_model[5] == "qwen3:8b", "a plain string model is shown")
    dict_model = idle_poll.job_row({"id": "abc", "model": {"provider": "ollama", "model": "qwen3:8b"}})
    expect(dict_model[5] == "qwen3:8b", "a dict model is shown")
    expect(idle_poll.job_row("not-a-job") == (None, None, None, False, None, "", ""), "a junk row does not raise")
    mixed = {"status": {"self": {}}, "jobs": ["bad", {"id": "a", "status": "pending", "model": "ollama/qwen3:8b"}]}
    finger = idle_poll.poll_fingerprint(mixed)
    expect(finger is not None and finger[1][1][5] == "qwen3:8b", "fingerprint accepts a string model and skips junk")
    expect(idle_poll.poll_is_active({"status": {"self": {}}, "jobs": ["bad", {"status": "running", "model": "qwen3:8b"}]}, 0), "a string model does not hide a running job")

    gui = (DESKTOP / "aime_gui.py").read_text(encoding="utf-8")
    expect("tick.start(500)" not in gui, "the 500ms wake timer is gone")
    expect("install_signal_wakeup" in gui, "signals wake from the socket, not a timer")
    expect("poll_interval_ms" in gui, "the window uses the idle interval")
    page = (DESKTOP / "xpage.py").read_text(encoding="utf-8")
    expect(page.count("self._mount_browser()") == 1, "the browser is mounted from one place")
    expect("def showEvent" in page, "the browser waits until the X page is shown")
    orb = (DESKTOP / "jarvis" / "orb.py").read_text(encoding="utf-8")
    expect("orb_should_animate" in orb, "the orb asks before it starts its timer")
    expect(idle_poll.busy_count(False) == 0 and idle_poll.busy_count(0) == 0, "peer False and local 0 are the same busy count")
    expect(idle_poll.go_message("🧭 auto (router picks per task)", "qwen3:14b", "🧭 auto (router picks per task)") == "go qwen3:14b", "Go sends the picked model")
    expect(idle_poll.model_from_choice("aime", "🧭 auto (router picks per task)")["provider"] == "auto", "model aime stays the router")
    expect(idle_poll.pairing_label(True, "abcd") == "Pairing code: set  (fingerprint abcd)", "a key in config counts as set")
    once = idle_poll.apply_still_delta("", "⏳ still working… 15s\n")
    twice = idle_poll.apply_still_delta(once, "⏳ still working… 30s\n")
    expect(twice.count("still working") == 1 and "30s" in twice, "the still-working line updates in place")
    kind, _piece, model = idle_poll.read_chat_delta({"model": "qwen3.5:2b", "choices": [{"delta": {"content": "", "reasoning": "hidden"}}]})
    expect(kind == "thinking" and model == "qwen3.5:2b", "a thinking delta is not treated as the answer")
    shown = idle_poll.apply_chat_delta("", "qwen3.5:2b: thinking…", thinking=True)
    replaced = idle_poll.apply_chat_delta(shown, "llama3.2:3b: thinking…", thinking=True)
    expect(replaced.count("thinking…") == 1 and "llama3.2:3b" in replaced, "the thinking line is replaced")
    answered = idle_poll.apply_chat_delta(replaced, "Hello")
    expect("thinking…" not in answered and answered == "Hello", "the answer replaces the thinking line")
    empty = idle_poll.finish_chat_text(shown, "qwen3.5:2b", "", False, True)
    expect("no reply" not in empty and "qwen3.5:2b" in empty and "thinking only" in empty, "thinking only does not become (no reply)")
    http = idle_poll.finish_chat_text("", "llama3.2:3b", "HTTP 500", False, False)
    expect("no reply" not in http and "HTTP 500" in http, "an HTTP error names the model")
    expect("timed out" in idle_poll.finish_chat_text("", "llama3.2:3b", "timed out", False, False), "a timeout names the reason")
    expect("cancelled" in idle_poll.finish_chat_text("", "llama3.2:3b", "cancelled", False, False), "a cancel names the reason")
    print("idle poll checks passed")


if __name__ == "__main__":
    main()
