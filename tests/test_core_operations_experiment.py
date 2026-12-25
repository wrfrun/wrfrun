import pytest

from wrfrun.core.operations.experiment import list_experiments


def test_list_experiments_reads_messages_and_sorts(tmp_path):
    config = tmp_path / "config.toml"
    config.write_text("")
    experiments = tmp_path / "configs/experiments"
    (experiments / "v02").mkdir(parents=True)
    (experiments / "v01").mkdir()
    (experiments / "v01/README.md").write_text("First line\nSecond line\n\n", encoding="utf-8")
    (experiments / "other-file").write_text("not an experiment")
    assert list_experiments(config) == [
        ("common", "Default experiment"),
        ("v01", "First line\nSecond line"),
        ("v02", "-"),
    ]


def test_list_experiments_empty_or_missing_project(tmp_path):
    config = tmp_path / "config.toml"
    with pytest.raises(FileNotFoundError):
        list_experiments(config)
    config.write_text("")
    assert list_experiments(config) == [("common", "Default experiment")]
