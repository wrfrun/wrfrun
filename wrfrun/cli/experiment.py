"""
wrfrun.cli.experiment
######################

CLI handlers for experiment commands.

.. autosummary::
    :toctree: generated/

    entry_create
    entry_list
"""

import argparse
import logging
from pathlib import Path

from rich.table import Table
from rich.text import Text

from ..core.operations.experiment import create_experiment, list_experiments
from ..log import get_wrfrun_rich_console

LOGGER = logging.getLogger("wrfrun")


def entry_create(args: argparse.Namespace):
    """Create a new experiment skeleton."""
    config_path = Path(args.config).resolve()
    if not config_path.is_file():
        LOGGER.error(f"Can't find '{config_path}', initialize this project first.")
        exit(1)

    if Path(args.name).name != args.name or args.name in (".", ".."):
        LOGGER.error("Experiment name must be a single directory name.")
        exit(1)

    if args.name == "all":
        LOGGER.error("'all' is reserved for selecting every experiment.")
        raise SystemExit(1)

    experiment_dir = config_path.parent / "configs/experiments" / args.name
    if experiment_dir.exists():
        LOGGER.error(f"Experiment '{args.name}' already exists.")
        exit(1)

    create_experiment(config_path, args.name, args.copy, message=args.message)
    input_mode = "copied" if args.copy else "symlinked"
    LOGGER.info(f"Created experiment '{args.name}' with {input_mode} inputs.")


def entry_list(args: argparse.Namespace):
    """Display project experiments and their messages."""
    try:
        experiments = list_experiments(args.config)

    except FileNotFoundError as error:
        if error.filename is not None or error.args[0] != Path(args.config).resolve():
            raise

        LOGGER.error(f"Can't find '{error.args[0]}', initialize this project first.")
        raise SystemExit(1) from error

    table = Table(title="wrfrun experiments")
    table.add_column("Experiment", style="cyan")
    table.add_column("Message")

    for name, message in experiments:
        table.add_row(Text(name), Text(message))

    get_wrfrun_rich_console().print(table)


__all__ = ["entry_create", "entry_list"]
