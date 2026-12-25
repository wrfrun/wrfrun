"""
wrfrun.cli.profile
###################

CLI handlers for reusable profile commands.

.. autosummary::
    :toctree: generated/

    entry_save
    entry_load
    entry_compare
"""

import argparse
from difflib import unified_diff
from pathlib import Path
from zipfile import BadZipFile

from rich.table import Table
from rich.text import Text

from ..core.operations.profile import (
    compare_profile,
    get_global_profile_path,
    list_profiles,
    load_profile,
    remove_global_profile,
    save_profile,
)
from ..log import get_wrfrun_rich_console, logger


def entry_save(args: argparse.Namespace):
    """Save an experiment configuration as a reusable profile."""
    if args.overwrite and (args.remove is not None or args.list):
        logger.error("--overwrite cannot be combined with --list or --remove.")
        exit(1)
    if args.remove is not None:
        if args.destination is not None or args.list:
            logger.error("--remove cannot be combined with a destination or --list.")
            exit(1)

        remove_global_profile(args.remove)
        logger.info(f"Removed global profile '{args.remove}'.")
        return

    if args.list:
        if args.destination is not None:
            logger.error("A profile destination cannot be used with --list.")
            exit(1)

        table = Table(title="Saved wrfrun profiles")
        table.add_column("Name", style="cyan")
        table.add_column("Experiment")
        table.add_column("Models")
        table.add_column("Created at")
        for profile in list_profiles():
            table.add_row(profile.name, profile.experiment, ", ".join(profile.models), profile.created_at)
        get_wrfrun_rich_console().print(table)
        return

    if args.destination is None:
        logger.error("A profile destination is required unless --list is used.")
        exit(1)

    archive_path = get_global_profile_path(args.destination) if args.global_profile else Path(args.destination)
    save_profile(args.config, args.experiment, archive_path, overwrite=args.overwrite)
    logger.info(f"Saved profile to '{archive_path.resolve()}'.")


def entry_load(args: argparse.Namespace):
    """Create a new project from a saved profile."""
    archive_path = get_global_profile_path(args.source) if args.global_profile else Path(args.source)
    load_profile(archive_path, args.path)
    logger.info(f"Created project '{Path(args.path).resolve()}' from '{archive_path.resolve()}'.")


def entry_compare(args: argparse.Namespace):
    """Print differences between a global profile and a project."""
    try:
        changes = compare_profile(
            args.config,
            args.experiment,
            get_global_profile_path(args.archive_name),
        )

    except (ValueError, FileNotFoundError, BadZipFile) as error:
        logger.error(str(error))
        raise SystemExit(1) from error

    console = get_wrfrun_rich_console()
    if not changes:
        logger.info("No differences found.")
        return

    for name, (old, new) in changes.items():
        try:
            old_lines = (old or b"").decode("utf-8").splitlines(keepends=True)
            new_lines = (new or b"").decode("utf-8").splitlines(keepends=True)

        except UnicodeDecodeError:
            console.print(Text(f"Binary files differ: {name}", style="yellow"))
            continue

        lines = list(
            unified_diff(
                old_lines,
                new_lines,
                fromfile=f"Archive: profile/{name}" if old is not None else "/dev/null",
                tofile=f"Current: project/{name}" if new is not None else "/dev/null",
            )
        )
        if not lines:
            console.print(Text(f"{'Added' if old is None else 'Deleted'} empty file: {name}", style="yellow"))
            continue

        for line in lines:
            style = (
                "cyan"
                if line.startswith(("---", "+++", "@@"))
                else "green"
                if line.startswith("+")
                else "red"
                if line.startswith("-")
                else ""
            )
            console.print(Text(line.rstrip("\n"), style=style), soft_wrap=True)


__all__ = ["entry_save", "entry_load", "entry_compare"]
