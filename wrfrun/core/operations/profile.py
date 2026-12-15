"""
wrfrun.core.operations.profile
###############################

Save and load reusable experiment configuration profiles.

.. autosummary::
    :toctree: generated/

    ProfileInfo
    compare_profile
    get_global_profile_path
    save_profile
    load_profile
    list_profiles
    remove_global_profile
"""

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from socket import gethostname
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile

import tomli
import tomli_w
from platformdirs import user_config_dir

from ..runtime.resource import PROJECT_TREE

MANIFEST_FILE = "manifest.toml"
LOGGER = logging.getLogger("wrfrun")


@dataclass(frozen=True)
class ProfileInfo:
    """Describe one saved configuration profile."""

    name: str
    experiment: str
    models: tuple[str, ...]
    created_at: str


def _global_profile_path(name: str) -> Path:
    if Path(name).name != name or name in (".", ".."):
        raise ValueError("Profile name must be a single file name.")

    return Path(user_config_dir("wrfrun")) / "profiles" / f"{name}.zip"


def _read_manifest(archive_path: Path) -> dict:
    with ZipFile(archive_path) as archive:
        with archive.open(MANIFEST_FILE) as manifest_file:
            return tomli.loads(manifest_file.read().decode())


def _profile_files(config_file: Path, experiment: str) -> list[Path]:
    project = config_file.parent
    files = [config_file, *(project / "configs").glob("*.toml")]
    for directory in ("configs/namelists/templates", "configs/namelists/user", "configs/scheduler"):
        files.extend(path for path in (project / directory).rglob("*") if path.is_file())
    if experiment == "all":
        files.extend((project / "configs/experiments").rglob("*"))
    elif experiment != "common":
        files.extend(path for path in (project / "configs/experiments" / experiment).rglob("*") if path.is_file())
    return files


def save_profile(config_path: str | Path, experiment: str, archive_path: str | Path, *, overwrite: bool = False):
    """
    Save a profile, replacing an eligible archive atomically.

    ``overwrite`` permits replacing a profile with a different or unknown source.
    Select ``all`` to save common configuration and every experiment.
    """
    config_file = Path(config_path).resolve()
    project_path = config_file.parent
    archive_file = Path(archive_path).resolve()

    if experiment != "common" and (Path(experiment).name != experiment or experiment in (".", "..")):
        raise ValueError("Experiment name must be a single directory name.")

    with open(config_file, "rb") as config_handle:
        config = tomli.load(config_handle)

    enabled_models = tuple(
        name for name, model_config in config["model"].items() if isinstance(model_config, dict) and model_config.get("use")
    )
    manifest = {
        "format_version": 1,
        "experiment": experiment,
        "models": list(enabled_models),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "config_file": config_file.name,
        "source_hostname": gethostname(),
        "source_project": str(project_path),
    }

    if archive_file.exists():
        LOGGER.info(f"Found exist archive profile: '{archive_file}'.")

        try:
            old = _read_manifest(archive_file)
            old_version = old["format_version"]
            old_created = datetime.fromisoformat(old["created_at"].replace("Z", "+00:00"))

            LOGGER.info(f"Archive profile version: '{old_version}'.")
            LOGGER.info(f"Archive create time: '{old_created}'.")

        except (BadZipFile, KeyError, TypeError, AttributeError, ValueError) as error:
            raise ValueError(f"Cannot read profile metadata from {archive_file}: {error}") from error

        if not isinstance(old_version, int) or isinstance(old_version, bool) or old_created.utcoffset() is None:
            raise ValueError(f"Invalid profile format version or creation time: {archive_file}")

        if manifest["format_version"] < old_version or datetime.fromisoformat(manifest["created_at"]) <= old_created:
            raise ValueError(f"Existing profile has a newer format version or creation time: {archive_file}")

        source_fields = ("source_hostname", "source_project", "experiment")
        if not overwrite and any(not old.get(field) or old[field] != manifest[field] for field in source_fields):
            LOGGER.error(f"Profile source differs or is unknown: {archive_file}.")
            LOGGER.error(
                (
                    f"Existing: host={old.get('source_hostname', '<unknown>')}, "
                    f"project={old.get('source_project', '<unknown>')}, experiment={old.get('experiment', '<unknown>')}."
                )
            )
            LOGGER.error(f"New: host={manifest['source_hostname']}, project={project_path}, experiment={experiment}.")
            LOGGER.error("Use --overwrite to confirm replacement.")
            raise FileExistsError("Profile source differs or is unknown, check logs from the logger.")

    if experiment not in ("common", "all"):
        experiment_dir = project_path / "configs/experiments" / experiment
        if not experiment_dir.is_dir():
            raise FileNotFoundError(experiment_dir)
    files = _profile_files(config_file, experiment)

    archive_file.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=archive_file.parent, prefix=f".{archive_file.name}.", suffix=".tmp", delete=False) as temp:
        temp_path = Path(temp.name)
    try:
        with ZipFile(temp_path, "w", compression=ZIP_DEFLATED) as archive:
            archive.writestr(MANIFEST_FILE, tomli_w.dumps(manifest))
            for source_file in files:
                archive.write(source_file, source_file.relative_to(project_path).as_posix())
        temp_path.replace(archive_file)
    finally:
        temp_path.unlink(missing_ok=True)


def compare_profile(
    config_path: str | Path, experiment: str, archive_path: str | Path
) -> dict[str, tuple[bytes | None, bytes | None]]:
    """Return changed files as profile and project bytes; ``None`` means absent."""
    config_file = Path(config_path).resolve()
    if not config_file.is_file():
        raise FileNotFoundError(config_file)
    if experiment != "common" and (Path(experiment).name != experiment or experiment in (".", "..")):
        raise ValueError("Experiment name must be a single directory name.")

    with ZipFile(archive_path) as archive:
        manifest = tomli.loads(archive.read(MANIFEST_FILE).decode("utf-8"))
        saved_experiment = manifest["experiment"]
        if experiment != "common" and saved_experiment not in ("all", experiment):
            raise ValueError(f"Profile contains experiment '{saved_experiment}', not '{experiment}'.")

        saved = {}
        for entry in archive.infolist():
            path = PurePosixPath(entry.filename)
            if entry.is_dir() or path.is_absolute() or ".." in path.parts:
                continue
            parts = path.parts
            common_file = (
                entry.filename == manifest["config_file"]
                or (len(parts) == 2 and parts[0] == "configs" and path.suffix == ".toml")
                or parts[:3] in (("configs", "namelists", "templates"), ("configs", "namelists", "user"))
                or parts[:2] == ("configs", "scheduler")
            )
            experiment_file = (
                parts[:2] == ("configs", "experiments")
                and len(parts) > 2
                and (experiment == "all" or (experiment != "common" and parts[2] == experiment))
            )
            if common_file or experiment_file:
                saved[entry.filename] = archive.read(entry)

    current = {
        path.relative_to(config_file.parent).as_posix(): path.read_bytes()
        for path in _profile_files(config_file, experiment)
        if path.is_file()
    }
    return {
        name: (saved.get(name), current.get(name))
        for name in sorted(saved.keys() | current.keys())
        if saved.get(name) != current.get(name)
    }


def load_profile(archive_path: str | Path, project_path: str | Path):
    """Create a new project from a saved profile ZIP file."""
    archive_file = Path(archive_path).resolve()
    target_path = Path(project_path).resolve()

    if target_path.exists():
        raise FileExistsError(target_path)

    manifest = _read_manifest(archive_file)
    allowed_files = {MANIFEST_FILE, manifest["config_file"]}

    with ZipFile(archive_file) as archive:
        for item in archive.infolist():
            path = PurePosixPath(item.filename)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError(f"Unsafe path in profile: {item.filename}")
            if not path.parts or (item.filename not in allowed_files and path.parts[0] != "configs"):
                raise ValueError(f"Unexpected file in profile: {item.filename}")

        target_path.mkdir(parents=True)
        for item in archive.infolist():
            if item.filename != MANIFEST_FILE:
                archive.extract(item, target_path)

    for directory in PROJECT_TREE:
        (target_path / directory).mkdir(parents=True, exist_ok=True)

    if manifest["experiment"] not in ("common", "all"):
        (target_path / "configs/experiments" / manifest["experiment"] / "scheduler").mkdir(parents=True, exist_ok=True)


def get_global_profile_path(name: str) -> Path:
    """Return the ZIP path for one global profile name."""
    return _global_profile_path(name)


def remove_global_profile(name: str):
    """Remove one profile from the local configuration library."""
    get_global_profile_path(name).unlink()


def list_profiles() -> list[ProfileInfo]:
    """List profiles stored in the local configuration library."""
    profile_dir = Path(user_config_dir("wrfrun")) / "profiles"
    if not profile_dir.is_dir():
        return []

    profiles = []
    for archive_path in sorted(profile_dir.glob("*.zip")):
        manifest = _read_manifest(archive_path)
        profiles.append(
            ProfileInfo(
                name=archive_path.stem,
                experiment=manifest["experiment"],
                models=tuple(manifest["models"]),
                created_at=manifest["created_at"],
            )
        )

    return profiles


__all__ = [
    "ProfileInfo",
    "compare_profile",
    "get_global_profile_path",
    "list_profiles",
    "load_profile",
    "remove_global_profile",
    "save_profile",
]
