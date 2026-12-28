from __future__ import annotations

import json

import run_server
import app.services.crawler as crawler_module


def test_self_check_reports_missing_browser_guidance(monkeypatch, capsys):
    monkeypatch.setattr(crawler_module, "chrome_executable", lambda: None)
    exit_code = run_server.self_check()
    output = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert exit_code == 1
    assert output["playwright_driver_ok"] is True
    assert output["chrome_launch_ok"] is False
    assert "Chrome/Edge" in output["browser_guidance"]
    assert "CMM_CHROME_PATH" in output["browser_guidance"]
