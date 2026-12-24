"""Exercise the installed Codex gate and both views without a real user session."""
from contextlib import closing
import json
import sqlite3
import subprocess
import sys
import tempfile
import time
import uuid

from antigravity_fixture import Fixture, REVIEW, TITLE, TITLE_EN


def check_timed_cards(browser):
    with tempfile.TemporaryDirectory(prefix="AO timed ") as tmp:
        f = Fixture(tmp)
        f.env.update(CODEX_THREAD_ID=f.thread)
        sessions = f.home / ".codex/sessions/2026/01/01"
        sessions.mkdir(parents=True)
        log = sessions / ("rollout-" + f.thread + ".jsonl")
        cli = [sys.executable, "-B", "-X", "utf8"]
        options = dict(cwd=f.work, env=f.env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

        def gate(*args):
            cmd = cli + [str(f.root / "scripts/collaboration_card_gate.py"), *args]
            return subprocess.check_output(cmd, timeout=12, **options).decode().splitlines()

        def issue():
            records = [
                dict(type="session_meta", payload=dict(id=f.thread, cwd=str(f.work))),
                dict(type="event_msg", payload=dict(type="task_started", turn_id=str(uuid.uuid4()),
                     turn_attribution=dict(turn_trigger="composer"))),
                dict(type="response_item", payload=dict(role="user",
                     content=[dict(type="input_text", text="Synthetic message, never sent")]))]
            log.write_text("\n".join(map(json.dumps, records)), encoding="utf8")
            status, raw = gate("--card", "--timed")
            assert status == "SHOW"
            receipt = json.loads(raw)
            assert receipt["url"].startswith("http://127.0.0.1:")
            return receipt

        ctx = browser.new_context()
        ctx.set_default_timeout(10000)
        errors = []
        settings, link = ctx.new_page(), ctx.new_page()
        link.set_viewport_size(dict(width=355, height=760))
        for page in ctx.pages:
            page.on("pageerror", lambda error: errors.append(str(error)))
        editor = subprocess.Popen(cli + [str(f.editor/"editor.py"), "--serve", "--codex-desktop"],
                                  stdout=subprocess.PIPE, **options)
        try:
            url = editor.stdout.readline().decode().strip()
            assert url.startswith("http://127.0.0.1:")
            settings.goto(url, wait_until="domcontentloaded")
            settings.wait_for_selector("#app")
            for action in ("settings", "link", "expire"):
                if action == "link":
                    (f.editor / "language.txt").write_text("en", encoding="utf8")
                if action == "expire":
                    # Only accelerate this disposable installation. Clients and
                    # the waiter still use the same deadline as the issuer.
                    worker = f.editor / "timed_cards.py"
                    script = worker.read_text(encoding="utf8")
                    assert "SECONDS = 60\n" in script
                    worker.write_text(script.replace("SECONDS = 60\n", "SECONDS = 5\n"), encoding="utf8")
                r = issue()
                settings.wait_for_selector(".ao-prompt")
                if action == "settings":
                    fold = settings.locator(".ao-heading button")
                    fold.press("Space")
                    assert settings.locator(".ao-body").is_hidden()
                    fold.press("Space")
                if action == "expire":
                    radio = settings.locator(".ao-prompt input").last
                    radio.press("Space")
                    assert radio.is_checked()
                    settings.wait_for_timeout(1100)
                link.goto(r["url"], wait_until="domcontentloaded")
                link.wait_for_selector(".ao-prompt")
                assert link.evaluate("document.documentElement.scrollWidth <= innerWidth")
                for page in (settings, link):
                    assert page.locator(".ao-heading .ao-tag").inner_text() == "#" + r["code"]
                    assert page.locator(".ao-help").first.inner_text() == (TITLE if action == "settings" else TITLE_EN)
                    assert page.locator(".ao-list input").count() == 2
                if action == "expire":
                    assert 0 < int(link.locator(".ao-timer").inner_text().split("s")[0]) < 5
                    link.reload(wait_until="domcontentloaded")
                    link.wait_for_selector(".ao-prompt")
                    assert 0 < int(link.locator(".ao-timer").inner_text().split("s")[0]) < 5
                else:
                    active = settings if action == "settings" else link
                    active.locator(".ao-prompt label").last.click()
                    active.locator(".ao-confirm").press("Enter")
                for page in (settings, link):
                    page.locator(".ao-prompt").wait_for(state="detached")
                result = gate("--wait-card", r["id"])
                if action == "expire":
                    assert result == ["TIMEOUT"]
                else:
                    assert result[0] == "SELECTED"
                    assert json.loads(result[1])["review"] == [REVIEW]
                assert gate("--wait-card", r["id"]) == ["SKIP"]
            assert not errors, errors
            assert not (f.editor / "usage.sqlite3").exists()
            print("PASS Codex timed cards, both views, reload, expiry and single-use selection")
        finally:
            ctx.close()
            editor.terminate()
            editor.wait(timeout=8)
            editor.stdout.close()
            # Release a worker if a UI assertion failed before confirmation.
            folder = f.editor / ".timed-cards"
            for state in folder.glob("*/state.sqlite3"):
                try:
                    with closing(sqlite3.connect(state.as_uri() + "?mode=rw", uri=True)) as db, db:
                        db.execute("UPDATE card SET consumed=1")
                except sqlite3.Error:
                    pass
            for _ in range(80):
                if not any(folder.glob("*/state.sqlite3")):
                    break
                time.sleep(0.05)
