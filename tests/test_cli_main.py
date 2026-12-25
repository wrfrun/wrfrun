import sys
from io import StringIO

import pytest
from rich.console import Console

from wrfrun.cli.main import main_entry


def test_version_option_reads_installed_distribution_version(monkeypatch, capsys):
    monkeypatch.setattr("wrfrun.cli.main.version", lambda _: "9.9.9")
    monkeypatch.setattr(sys, "argv", ["wrfrun", "--version"])

    with pytest.raises(SystemExit, match="0"):
        main_entry()

    assert capsys.readouterr().out == "wrfrun 9.9.9\n"


@pytest.mark.parametrize(
    ("arguments", "handler", "expected"),
    [
        (
            ["profile", "save", "case.zip", "-c", "project.toml", "-e", "v01"],
            "entry_save",
            {"destination": "case.zip", "config": "project.toml", "experiment": "v01", "global_profile": False},
        ),
        (["profile", "save", "--global", "case"], "entry_save", {"destination": "case", "global_profile": True}),
        (["profile", "save", "--experiment", "all", "case.zip"], "entry_save", {"experiment": "all"}),
        (["profile", "save", "--overwrite", "case.zip"], "entry_save", {"destination": "case.zip", "overwrite": True}),
        (["profile", "save", "--list"], "entry_save", {"list": True}),
        (["profile", "save", "--remove", "case"], "entry_save", {"remove": "case"}),
        (
            ["profile", "compare", "-e", "all", "-c", "project.toml", "case"],
            "entry_compare",
            {"archive_name": "case", "experiment": "all", "config": "project.toml"},
        ),
        (
            ["profile", "load", "--global", "case", "--path", "project"],
            "entry_load",
            {"source": "case", "global_profile": True, "path": "project"},
        ),
        (
            ["profile", "load", "case.zip", "-p", "project"],
            "entry_load",
            {"source": "case.zip", "global_profile": False, "path": "project"},
        ),
    ],
)
def test_profile_commands_dispatch_arguments(monkeypatch, arguments, handler, expected):
    called = []
    monkeypatch.setattr("wrfrun.cli.main.version", lambda _: "1.0")
    monkeypatch.setattr(f"wrfrun.cli.main.{handler}", called.append)
    monkeypatch.setattr(sys, "argv", ["wrfrun", *arguments])

    main_entry()

    assert len(called) == 1
    for key, value in expected.items():
        assert getattr(called[0], key) == value


@pytest.mark.parametrize("arguments", [["save"], ["load"], ["profile"], ["profile", "compare"]])
def test_old_profile_commands_and_missing_subcommand_are_rejected(monkeypatch, arguments):
    monkeypatch.setattr("wrfrun.cli.main.version", lambda _: "1.0")
    monkeypatch.setattr(sys, "argv", ["wrfrun", *arguments])
    with pytest.raises(SystemExit) as error:
        main_entry()
    assert error.value.code == 2


def test_profile_save_and_load_reach_operations(monkeypatch, tmp_path):
    saved = []
    loaded = []
    archive = tmp_path / "case.zip"
    monkeypatch.setattr("wrfrun.cli.main.version", lambda _: "1.0")
    monkeypatch.setattr("wrfrun.cli.profile.save_profile", lambda *args, **kwargs: saved.append((args, kwargs)))
    monkeypatch.setattr("wrfrun.cli.profile.load_profile", lambda *args: loaded.append(args))

    monkeypatch.setattr(sys, "argv", ["wrfrun", "profile", "save", str(archive), "-e", "v01"])
    main_entry()
    monkeypatch.setattr(sys, "argv", ["wrfrun", "profile", "load", str(archive), "-p", "project"])
    main_entry()

    assert saved == [(("config.toml", "v01", archive), {"overwrite": False})]
    assert loaded == [(archive, "project")]


def test_experiment_create_rejects_all(monkeypatch, tmp_path):
    config = tmp_path / "config.toml"
    config.write_text("")
    monkeypatch.setattr("wrfrun.cli.main.version", lambda _: "1.0")
    monkeypatch.setattr(sys, "argv", ["wrfrun", "experiment", "create", "all", "-c", str(config), "-m", "test"])
    with pytest.raises(SystemExit) as error:
        main_entry()
    assert error.value.code == 1
    assert not (tmp_path / "configs").exists()


def test_experiment_list_prints_project_messages(monkeypatch, tmp_path):
    config = tmp_path / "config.toml"
    config.write_text("")
    experiment = tmp_path / "configs/experiments/v01"
    experiment.mkdir(parents=True)
    (experiment / "README.md").write_text("[bold] first\nsecond line\n", encoding="utf-8")
    output = StringIO()
    monkeypatch.setattr("wrfrun.cli.main.version", lambda _: "1.0")
    monkeypatch.setattr("wrfrun.cli.experiment.get_wrfrun_rich_console", lambda: Console(file=output, width=120))
    monkeypatch.setattr(sys, "argv", ["wrfrun", "experiment", "list", "-c", str(config)])
    main_entry()
    assert "common" in output.getvalue()
    assert "Default experiment" in output.getvalue()
    assert "v01" in output.getvalue()
    assert "[bold] first" in output.getvalue()
    assert "second line" in output.getvalue()


def test_experiment_list_missing_project_exits(monkeypatch, tmp_path, caplog):
    monkeypatch.setattr("wrfrun.cli.main.version", lambda _: "1.0")
    monkeypatch.setattr(sys, "argv", ["wrfrun", "experiment", "list", "-c", str(tmp_path / "missing.toml")])
    with pytest.raises(SystemExit) as error:
        main_entry()
    assert error.value.code == 1
    assert "initialize this project first" in caplog.text


def test_experiment_list_defaults_to_current_project(monkeypatch, tmp_path):
    (tmp_path / "config.toml").write_text("")
    output = StringIO()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("wrfrun.cli.main.version", lambda _: "1.0")
    monkeypatch.setattr("wrfrun.cli.experiment.get_wrfrun_rich_console", lambda: Console(file=output))
    monkeypatch.setattr(sys, "argv", ["wrfrun", "experiment", "list"])
    main_entry()
    assert "common" in output.getvalue()


def test_profile_compare_prints_unified_diff(monkeypatch):
    output = StringIO()
    console = Console(file=output, force_terminal=False, width=140)
    monkeypatch.setattr("wrfrun.cli.main.version", lambda _: "1.0")
    monkeypatch.setattr("wrfrun.cli.profile.get_wrfrun_rich_console", lambda: console)
    monkeypatch.setattr("wrfrun.cli.profile.get_global_profile_path", lambda name: name)
    monkeypatch.setattr(
        "wrfrun.cli.profile.compare_profile",
        lambda *_: {
            "config.toml": (b"key = 1\n", b"key = 2\n"),
            "empty": (None, b""),
            "binary": (b"\xff", b"\xfe"),
        },
    )
    monkeypatch.setattr(sys, "argv", ["wrfrun", "profile", "compare", "example"])
    main_entry()
    assert "--- Archive: profile/config.toml" in output.getvalue()
    assert "+++ Current: project/config.toml" in output.getvalue()
    assert "@@ -1 +1 @@" in output.getvalue()
    assert "-key = 1" in output.getvalue()
    assert "+key = 2" in output.getvalue()
    assert "Added empty file: empty" in output.getvalue()
    assert "Binary files differ: binary" in output.getvalue()


def test_profile_compare_reads_saved_global_profile(monkeypatch, tmp_path):
    from wrfrun.core.operations.profile import save_profile

    project = tmp_path / "project"
    project.mkdir()
    config = project / "config.toml"
    config.write_text("[model.arps]\nuse = true\n")
    monkeypatch.setattr("wrfrun.core.operations.profile.user_config_dir", lambda _: str(tmp_path / "global"))
    archive = tmp_path / "global/profiles/case.zip"
    save_profile(config, "common", archive)
    config.write_text("[model.arps]\nuse = false\n")
    output = StringIO()
    monkeypatch.setattr("wrfrun.cli.profile.get_wrfrun_rich_console", lambda: Console(file=output, force_terminal=False))
    monkeypatch.setattr("wrfrun.cli.main.version", lambda _: "1.0")
    monkeypatch.setattr(sys, "argv", ["wrfrun", "profile", "compare", "case", "-c", str(config)])
    main_entry()
    assert "-use = true" in output.getvalue()
    assert "+use = false" in output.getvalue()


def test_profile_compare_scope_error_is_user_facing(monkeypatch, caplog):
    monkeypatch.setattr("wrfrun.cli.main.version", lambda _: "1.0")
    monkeypatch.setattr("wrfrun.cli.profile.get_global_profile_path", lambda name: name)

    def invalid_scope(*args):
        raise ValueError("Profile contains experiment 'v01', not 'all'.")

    monkeypatch.setattr("wrfrun.cli.profile.compare_profile", invalid_scope)
    monkeypatch.setattr(sys, "argv", ["wrfrun", "profile", "compare", "-e", "all", "case"])
    with pytest.raises(SystemExit) as error:
        main_entry()
    assert error.value.code == 1
    assert "Profile contains experiment" in caplog.text
