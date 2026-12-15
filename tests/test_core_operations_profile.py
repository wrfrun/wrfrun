from datetime import datetime, timedelta, timezone
from zipfile import ZipFile

import pytest
import tomli
import tomli_w

from wrfrun.core.operations.experiment import create_experiment
from wrfrun.core.operations.profile import load_profile, save_profile


@pytest.fixture
def project(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    config = project / "config.toml"
    config.write_text("[model.arps]\nuse = true\n")
    return project


def read_manifest(path):
    with ZipFile(path) as archive:
        return tomli.loads(archive.read("manifest.toml").decode())


def write_profile(path, manifest):
    with ZipFile(path, "w") as archive:
        archive.writestr("manifest.toml", tomli_w.dumps(manifest))


def test_same_source_is_replaced_and_contains_updated_config(project, tmp_path):
    archive = tmp_path / "profile.zip"
    config = project / "config.toml"
    save_profile(config, "common", archive)
    first = read_manifest(archive)
    config.write_text("[model.wrf]\nuse = true\n")
    save_profile(config, "common", archive)
    second = read_manifest(archive)
    assert second["source_project"] == str(project)
    assert second["source_hostname"]
    assert second["created_at"] > first["created_at"]
    with ZipFile(archive) as profile:
        assert b"model.wrf" in profile.read("config.toml")


@pytest.mark.parametrize("different_field", ["source_hostname", "source_project", "experiment", "missing"])
def test_different_or_unknown_source_requires_overwrite(project, tmp_path, different_field, caplog):
    archive = tmp_path / "profile.zip"
    config = project / "config.toml"
    save_profile(config, "common", archive)
    manifest = read_manifest(archive)
    if different_field == "missing":
        del manifest["source_hostname"]
        del manifest["source_project"]
    else:
        manifest[different_field] = "other"
    write_profile(archive, manifest)
    original = archive.read_bytes()
    with pytest.raises(FileExistsError, match="Profile source differs or is unknown"):
        save_profile(config, "common", archive)
    assert "--overwrite" in caplog.text
    assert archive.read_bytes() == original
    save_profile(config, "common", archive, overwrite=True)
    assert read_manifest(archive)["source_project"] == str(project)


@pytest.mark.parametrize("field", ["format_version", "created_at"])
def test_overwrite_does_not_bypass_version_or_time_check(project, tmp_path, field):
    archive = tmp_path / "profile.zip"
    config = project / "config.toml"
    save_profile(config, "common", archive)
    manifest = read_manifest(archive)
    manifest[field] = 2 if field == "format_version" else (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    write_profile(archive, manifest)
    original = archive.read_bytes()
    with pytest.raises(ValueError, match="newer"):
        save_profile(config, "common", archive, overwrite=True)
    assert archive.read_bytes() == original


def test_failed_archive_write_preserves_original(project, tmp_path, monkeypatch):
    archive = tmp_path / "profile.zip"
    config = project / "config.toml"
    save_profile(config, "common", archive)
    original = archive.read_bytes()

    def fail_write(*args, **kwargs):
        raise OSError("write failed")

    monkeypatch.setattr(ZipFile, "write", fail_write)
    with pytest.raises(OSError, match="write failed"):
        save_profile(config, "common", archive)
    assert archive.read_bytes() == original
    assert list(tmp_path.glob(".profile.zip.*.tmp")) == []


def test_invalid_existing_archive_is_not_overwritten(project, tmp_path):
    archive = tmp_path / "profile.zip"
    archive.write_bytes(b"not a zip file")
    with pytest.raises(ValueError, match="Cannot read profile metadata"):
        save_profile(project / "config.toml", "common", archive, overwrite=True)
    assert archive.read_bytes() == b"not a zip file"


def test_all_profile_round_trip_preserves_experiments_and_empty_directories(project, tmp_path):
    for name in ("v01", "v02"):
        experiment = project / "configs/experiments" / name
        (experiment / "namelists/arps/arps").mkdir(parents=True)
        (experiment / "scheduler").mkdir()
        (experiment / "experiment.toml").write_text(f'name = "{name}"\n')
    (project / "configs/experiments/v01/namelists/arps/arps/arps.nml").write_text("&grid\n nx=1\n/\n")
    common = project / "configs/namelists/templates/arps/arps"
    common.mkdir(parents=True)
    (common / "arps.nml").write_text("&grid\n nx=2\n/\n")
    input_dir = project / "data/inputs/common"
    input_dir.mkdir(parents=True)
    (input_dir / "input.dat").write_text("data")

    archive = tmp_path / "all.zip"
    save_profile(project / "config.toml", "all", archive)
    assert read_manifest(archive)["experiment"] == "all"
    restored = tmp_path / "restored"
    load_profile(archive, restored)

    assert (restored / "configs/namelists/templates/arps/arps/arps.nml").read_text() == "&grid\n nx=2\n/\n"
    for name in ("v01", "v02"):
        experiment = restored / "configs/experiments" / name
        assert (experiment / "experiment.toml").read_text() == f'name = "{name}"\n'
        assert (experiment / "namelists/arps/arps").is_dir()
        assert (experiment / "scheduler").is_dir()
    assert not (restored / "configs/experiments/all").exists()
    assert not (restored / "data/inputs/common/input.dat").exists()


def test_all_profile_with_no_experiments_does_not_create_all(project, tmp_path):
    archive = tmp_path / "all.zip"
    save_profile(project / "config.toml", "all", archive)
    restored = tmp_path / "restored"
    load_profile(archive, restored)
    assert (restored / "configs/experiments").is_dir()
    assert not (restored / "configs/experiments/all").exists()


def test_single_experiment_profile_and_overwrite_scope(project, tmp_path):
    for name in ("v01", "v02"):
        experiment = project / "configs/experiments" / name
        experiment.mkdir(parents=True)
        (experiment / "experiment.toml").write_text(f'name = "{name}"\n')
    archive = tmp_path / "profile.zip"
    config = project / "config.toml"
    save_profile(config, "v01", archive)
    restored = tmp_path / "restored"
    load_profile(archive, restored)
    assert (restored / "configs/experiments/v01/experiment.toml").is_file()
    assert (restored / "configs/experiments/v01/scheduler").is_dir()
    assert not (restored / "configs/experiments/v02").exists()
    with pytest.raises(FileExistsError):
        save_profile(config, "all", archive)
    save_profile(config, "all", archive, overwrite=True)
    assert read_manifest(archive)["experiment"] == "all"


def test_create_experiment_rejects_reserved_name_before_creating_files(project):
    with pytest.raises(ValueError, match="reserved"):
        create_experiment(project / "config.toml", "all")
    assert not (project / "configs").exists()
