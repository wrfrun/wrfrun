"""
wrfrun.model.palm.core
######################

PALM executable and function wrapper.

.. autosummary::
    :toctree: generated/

    PALMRun
    palmrun
"""

import logging
from copy import deepcopy
from os import listdir
from pathlib import Path
from typing import Literal, Optional

from wrfrun.core import WRFRUN, ExecutableBase
from wrfrun.log import logger

from ...core.type import ResourceRef, ResultSource
from ..io import IORequirement, stage_io_requirements
from .config import prepare_palm_config, write_palm_config
from .namelist import check_palm_namelist_settings, get_namelist_save_name, prepare_palm_namelist
from .utils import get_input_postfix

LOGGER = logging.getLogger("wrfrun")


class PALMInputRules:
    """PALM input rules."""

    @classmethod
    def _stage_topo_data(cls, executable: "PALMRun", _: dict) -> None:
        model_configs = WRFRUN.config.get_model_config("palm")
        topo_file_name = Path(model_configs["topography_file"]).name
        job_name = model_configs["job_name"]
        target_dir = executable.get_workspace_path("input")

        executable.add_input_files(
            {
                "file_path": WRFRUN.resource.INPUT_DIR / "palm" / topo_file_name,
                "save_path": target_dir,
                "save_name": f"{job_name}_topo",
                "is_data": True,
                "is_output": False,
            }
        )

    @classmethod
    def _stage_restart_data(cls, executable: "PALMRun", _: dict) -> None:
        if WRFRUN.states.FAKE_SIMULATION_MODE:
            pass

        else:
            model_configs = WRFRUN.config.get_model_config("palm")
            job_name = model_configs["job_name"]

            if executable.restart_source is not None:
                input_ref = WRFRUN.resource.get_result_ref(executable.restart_source)

            else:
                input_ref = WRFRUN.resource.INPUT_DIR / "palm"

            input_dir = WRFRUN.resource.get_custom_resource(input_ref)
            flag = False

            for _file in input_dir.glob("*_d3d*"):
                if _file.is_file():
                    _identifier = _file.name.split("_d3d")[0]
                    _new_name = job_name + _file.name.removeprefix(_identifier)

                    executable.add_input_files(
                        {
                            "file_path": _file,
                            "save_path": executable.get_workspace_path("restart") / _new_name,
                            "is_data": True,
                            "is_output": False,
                        }
                    )

                    flag = True

                    LOGGER.debug(f"Found restart data: '{_file}'")

            if not flag:
                LOGGER.error("You want to do a restart run, but no restart data found.")
                LOGGER.error(f"Your restart data directory is set to: '{input_dir.as_posix()}'")
                raise FileNotFoundError("You want to do a restart run, but no restart data found.")

    @classmethod
    def _stage_other_possible_data(cls, executable: "PALMRun", _: dict) -> None:
        if WRFRUN.states.FAKE_SIMULATION_MODE:
            pass

        else:
            model_configs = WRFRUN.config.get_model_config("palm")
            job_name = model_configs["job_name"]

            palm_data_dir = WRFRUN.resource.get_custom_resource(WRFRUN.resource.INPUT_DIR / "palm")

            if palm_data_dir.is_dir():
                LOGGER.info(f"Read datas in '{palm_data_dir}'.")

                for data in listdir(palm_data_dir):
                    if not (palm_data_dir / data).is_dir():
                        _palm_postfix = get_input_postfix(data)

                        if _palm_postfix:
                            save_name = f"{job_name}{_palm_postfix}"
                            executable.add_input_files(
                                {
                                    "file_path": palm_data_dir / data,
                                    "save_path": executable.get_workspace_path("input") / save_name,
                                    "is_data": True,
                                    "is_output": False,
                                }
                            )

                        else:
                            LOGGER.debug(f"Skip data: '{data}'.")


PALM_INPUT_REQUIREMENTS = (
    IORequirement(
        "topography",
        lambda _, namelist: namelist["initialization_parameters"]["topography"] == "read_from_file",
        PALMInputRules._stage_topo_data,
    ),
    IORequirement(
        "restart",
        lambda executable, namelist: (
            executable.is_restart or namelist["initialization_parameters"]["initializing_actions"] == "cyclic_fill"  # type: ignore
        ),
        PALMInputRules._stage_restart_data,
    ),
    IORequirement(
        "other_date",
        lambda _, _1: True,
        PALMInputRules._stage_other_possible_data,
    ),
)


def _check_and_prepare_namelist():
    """
    Check if namelist of ``PALM`` has been loaded.
    If not, call :func:`prepare_palm_namelist <wrfrun.model.palm.namelist.prepare_palm_namelist>` to load it.
    """
    if not WRFRUN.namelist.check_namelist("palm"):
        prepare_palm_namelist()
        check_palm_namelist_settings()


class PALMRun(ExecutableBase):
    """
    ``Executable`` for bash script "palmrun".
    """

    def __init__(
        self,
        config_id: str = "default",
        core_num: Optional[int] = None,
        restart_source: ResultSource | None = None,
    ):
        """
        ``Executable`` for bash script "palmrun".

        :param config_id: Configuration identifier of ``PALM``, defaults to "default"
        :type config_id: str, optional
        :param core_num: CPU cores to use, defaults to None
        :type core_num: Optional[int], optional
        :param restart_source: Source of the restart file, can be the output of a palmrun.
        :type restart_source: Optional[ResultSource], optional
        """
        if isinstance(core_num, int) and core_num <= 0:
            logger.warning("`core_num` should be greater than 0")
            core_num = None

        self.restart_source = restart_source

        mpi_use = False
        mpi_cmd = None
        mpi_core_num = None

        config = WRFRUN.config.get_model_config("palm")
        job_name = config["job_name"]
        self.simulation_type = config["simulation_type"]
        cmd = ["./palmrun", "-r", job_name, "-c", config_id, "-a", self.simulation_type, "-X", str(core_num), "-v"]

        super().__init__(
            "palmrun",
            cmd,
            ResourceRef("workspace_palm", ""),
            mpi_use,
            mpi_cmd,
            mpi_core_num,
        )

        _check_and_prepare_namelist()

        self.palm_config = prepare_palm_config(self.get_workspace_path())

    def get_workspace_path(self, node: Literal["root", "job", "input", "output", "restart", "monitor"] = "root") -> ResourceRef:
        """
        Get workspace of PALM model.

        :param node: Which dir.
        :type node: str
        :return: Workspace path.
        :rtype: str
        """
        job_name = WRFRUN.config.get_model_config("palm")["job_name"]

        match node:
            case "root":
                return self.work_path

            case "job":
                return self.work_path / "job"

            case "input":
                return self.work_path / f"job/{job_name}/INPUT"

            case "output":
                return self.work_path / f"job/{job_name}/OUTPUT"

            case "restart":
                return self.work_path / f"job/{job_name}/RESTART"

            case "monitor":
                return self.work_path / f"job/{job_name}/MONITORING"

    def generate_custom_config(self):
        """
        Store custom configs, including:

        * Namelist settings.
        """
        self.custom_config.update(
            {
                "namelist": WRFRUN.namelist.get_namelist("palm"),
                "palm_config": deepcopy(self.palm_config),
            }
        )

    def load_custom_config(self):
        """
        Load custom configs, including:

        * Namelist settings.
        """
        WRFRUN.namelist.update_namelist(self.custom_config["namelist"], "palm")
        self.palm_config = self.custom_config["palm_config"]

    def before_exec(self):
        """Stage PALM inputs and write the runtime configuration files."""
        WRFRUN.states.check_wrfrun_context(True)
        WRFRUN.states.WRFRUN_WORK_STATUS = "palm"

        config = WRFRUN.config.get_model_config("palm")
        namelist = WRFRUN.namelist.get_namelist("palm")
        config_id = config["config_identifier"]

        stage_io_requirements(self, namelist, PALM_INPUT_REQUIREMENTS)

        WRFRUN.namelist.write_namelist(
            self.get_workspace_path("input") / get_namelist_save_name(),
            "palm",
        )

        write_palm_config(self.get_workspace_path() / f".palm.config.{config_id}", self.palm_config)
        self.add_debug_files(self.get_workspace_path() / f".palm.config.{config_id}")

        super().before_exec()

    def after_exec(self):
        """Archive PALM outputs and generated configuration files."""
        if not WRFRUN.states.IS_IN_REPLAY:
            job_name = WRFRUN.config.get_model_config("palm")["job_name"]

            self.add_output_files(
                output_dir=self.get_workspace_path("output"),
                save_path=self._output_save_path / job_name,
                startswith=job_name,
            )

            self.add_output_files(
                output_dir=self.get_workspace_path("restart"),
                save_path=self._output_save_path / job_name,
                startswith=f"{job_name}_d3d",
                no_file_error=False,
            )

            # also save namelist files.
            self.add_output_files(
                output_dir=self.get_workspace_path("input"),
                save_path=self._output_save_path / f"{job_name}/logs",
                filenames=get_namelist_save_name(),
            )

            self.add_output_files(
                output_dir=self.get_workspace_path("monitor"),
                save_path=self._output_save_path / f"{job_name}/logs",
                startswith=f"{job_name}_parin",
                no_file_error=False,
            )

        super().after_exec()

    @property
    def is_restart(self) -> bool:
        """If this is a restart run."""
        if self.simulation_type in ["d3r"]:
            return True

        else:
            return False


def palmrun():
    """
    Function interface for :class:`PALMRun <wrfrun.model.palm.core.PALMRun>`.

    Parameters are read from the active ``wrfrun`` session configuration.
    """
    config = WRFRUN.config.get_model_config("palm")
    PALMRun(config["config_identifier"], WRFRUN.config.get_core_num())()


__all__ = ["PALMRun", "palmrun"]
