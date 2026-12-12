"""Static safeguards for the bounded current-user Windows demo launcher."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WINDOWS = ROOT / "scripts" / "windows"


def read(name):
    return (WINDOWS / name).read_text(encoding="utf-8").lower()


def test_all_requested_windows_launcher_files_exist():
    assert {path.name for path in WINDOWS.iterdir()} >= {
        "start_medforensics_demo.cmd",
        "start_medforensics_hidden.vbs",
        "stop_medforensics_demo.cmd",
        "install_autostart.cmd",
        "remove_autostart.cmd",
    }


def test_start_launcher_uses_project_venv_medforensics_port_log_and_http_readiness():
    script = read("start_medforensics_demo.cmd")
    assert ".venv\\scripts\\python.exe" in script
    assert '-b run.py' in script
    assert '-b run_meridian.py' not in script
    assert ":5077" in script and ":5088" not in script
    assert "medforensics_startup.log" in script
    assert "meridian_startup.log" not in script
    assert "urllib.request.urlopen" in script
    assert "response.status == 200" in script
    assert "max_ready_attempts=60" in script
    assert "listening" in script
    assert "med_initial_ready" in script
    assert 'app_url=http://127.0.0.1:5077/' in script
    assert '/focus' not in script


def test_retired_meridian_application_cannot_be_started():
    retired_paths = (
        ROOT / "run_meridian.py",
        ROOT / "serve_meridian.py",
        ROOT / "wsgi_meridian.py",
        ROOT / "meridian_app" / "__init__.py",
        ROOT / "meridian_app" / "monitoring_api.py",
        ROOT / "app" / "templates" / "meridian_base.html",
        ROOT / "app" / "static" / "css" / "meridian.css",
    )
    assert all(not path.exists() for path in retired_paths)


def test_hidden_launcher_runs_cmd_without_waiting_or_visible_window():
    script = read("start_medforensics_hidden.vbs")
    assert "start_medforensics_demo.cmd" in script
    assert "shell.run command, 0, false" in script


def test_stop_script_targets_only_the_medforensics_listener_port():
    script = read("stop_medforensics_demo.cmd")
    assert "call :stop_listener 5077 medforensics" in script
    assert "call :stop_listener 5088 meridian" not in script
    assert "taskkill /pid" in script
    assert 'findstr /c:"listening"' in script
    assert 'findstr /e /l /c:":%~1"' in script
    assert "taskkill /im python" not in script
    assert "taskkill /im python.exe" not in script


def test_autostart_is_current_user_scoped_and_removal_is_exact():
    install = read("install_autostart.cmd")
    remove = read("remove_autostart.cmd")
    assert "%appdata%\\microsoft\\windows\\start menu\\programs\\startup" in install
    assert "medforensics ai demo.lnk" in install
    assert "wscript.exe" in install
    assert "schtasks" not in install
    assert "medforensics ai demo.lnk" in remove
    assert "startup\\*" not in remove
