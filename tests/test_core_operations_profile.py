from datetime import datetime, timedelta, timezone
from zipfile import ZipFile

import pytest
import tomli
import tomli_w

from wrfrun.core.operations.profile import save_profile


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
def test_different_or_unknown_source_requires_overwrite(project, tmp_path, different_field):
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
    with pytest.raises(FileExistsError, match="--overwrite"):
        save_profile(config, "common", archive)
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
