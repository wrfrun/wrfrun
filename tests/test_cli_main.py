import sys

import pytest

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


@pytest.mark.parametrize("arguments", [["save"], ["load"], ["profile"]])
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
