"""Exercise browser selection without opening a browser or running a DNS service."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import start_dashboard as app


URL = "http://127.0.0.1:8503"


@pytest.fixture
def browser(monkeypatch):
    native = Mock(return_value=True)
    run = Mock()
    monkeypatch.setattr(app, "sys", SimpleNamespace(platform="linux"))
    monkeypatch.setattr(app, "os", SimpleNamespace(
        environ={"WSL_DISTRO_NAME": "Ubuntu"},
        uname=lambda: SimpleNamespace(release="linux"),
    ))
    monkeypatch.setattr(app.shutil, "which", lambda name: "/bin/" + name)
    monkeypatch.setattr(app.webbrowser, "open", native)
    monkeypatch.setattr(app.subprocess, "run", run)
    return run, native


def test_wsl_uses_windows_handler(browser):
    run, native = browser
    app.open_dashboard(URL)
    run.assert_called_once_with(
        ["/bin/rundll32.exe", "url.dll,FileProtocolHandler", URL], check=True, timeout=8
    )
    native.assert_not_called()


def test_wsl_can_fall_back_to_wslview(browser):
    run, native = browser
    run.side_effect = [OSError(), None]
    app.open_dashboard(URL)
    run.assert_called_with(["/bin/wslview", URL], check=True, timeout=8)
    native.assert_not_called()


def test_wsl_without_interop_prints_url(browser, monkeypatch, capsys):
    run, native = browser
    monkeypatch.setattr(app.shutil, "which", lambda name: None)
    app.open_dashboard(URL)
    assert URL in capsys.readouterr().out
    run.assert_not_called()
    native.assert_not_called()


@pytest.mark.parametrize("platform", ["linux", "win32", "darwin"])
def test_native_browser_elsewhere(browser, platform):
    run, native = browser
    app.os.environ.clear()
    app.sys.platform = platform
    app.open_dashboard(URL)
    native.assert_called_once_with(URL)
    run.assert_not_called()
