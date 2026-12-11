"""
wrfrun.model.arps.core.radremap
###############################

ARPS radar-remapping executable.

.. autosummary::
    :toctree: generated/

    RadRemap
"""

from dataclasses import asdict
from datetime import timedelta
from pathlib import Path

from wrfrun.core import WRFRUN, ExecutableBase, ResourceRef, ResultSource

from ._common import prepare_component_namelist


class RadRemap(ExecutableBase):
    """Remap a radar volume with an archived ARPS background state."""

    def __init__(self, arps_source: ResultSource | None = None):
        """Create a serial ``radremap`` executable."""
        work_path = ResourceRef("workspace_arps", "radremap")
        self.namelist_path = work_path / "radremap.nml"
        super().__init__(
            name="radremap",
            cmd="./radremap",
            work_path=work_path,
            stdin_file=self.namelist_path,
        )

        self.arps_source = arps_source
        prepare_component_namelist("radremap")

    def generate_custom_config(self):
        """Store the selected ARPS source and ``radremap`` namelist for replay."""
        self.custom_config.update(
            {
                "arps_source": asdict(self.arps_source) if self.arps_source is not None else None,
                "namelist": WRFRUN.namelist.get_namelist("radremap"),
            }
        )

    def load_custom_config(self):
        """Restore the selected ARPS source and ``radremap`` namelist for replay."""
        if not WRFRUN.namelist.check_namelist_id("radremap"):
            WRFRUN.namelist.register_namelist_id("radremap")
        arps_source = self.custom_config["arps_source"]
        self.arps_source = ResultSource(**arps_source) if arps_source is not None else None
        WRFRUN.namelist.update_namelist(self.custom_config["namelist"], "radremap")

    def before_exec(self):
        """Stage input data and write the runtime ``radremap`` namelist."""
        WRFRUN.states.check_wrfrun_context(True)
        WRFRUN.states.WRFRUN_WORK_STATUS = "radremap"
        WRFRUN.resource.mkdir(self.work_path / "outputs")

        namelist = WRFRUN.namelist.get_namelist("radremap")
        history_file = Path(namelist["initialization"]["inifile"]).name
        grid_base_file = Path(namelist["initialization"]["inigbf"]).name
        radar_file = Path(namelist["radremapopt"]["radfname"]).name
        outtime = int(history_file[-6:])
        valid_time = WRFRUN.config["simulation"]["time"]["start_time"] + timedelta(seconds=outtime)

        arps_ref = WRFRUN.resource.get_result_ref("arps", source=self.arps_source)
        self.add_input_files([arps_ref / history_file, arps_ref / grid_base_file])
        self.add_input_files(WRFRUN.resource.INPUT_DIR / "radremap" / radar_file, is_output=False)
        WRFRUN.namelist.update_namelist(
            {
                "message_passing": {"nproc_x": 1, "nproc_y": 1, "nprocx_in": 1, "nprocy_in": 1},
                "initialization": {
                    "modelopt": 1,
                    "initime": valid_time.strftime("%Y-%m-%d_%H:%M:%S"),
                    "initopt": 3,
                    "inifmt": 3,
                    "inisplited": 0,
                    "inifile": f"./{history_file}",
                    "inigbf": f"./{grid_base_file}",
                },
                "radremapopt": {"radfname": f"./{radar_file}"},
                "radremapout": {"dirname": "./outputs/", "outtime": outtime},
            },
            "radremap",
        )
        WRFRUN.namelist.write_namelist(self.namelist_path, "radremap")
        super().before_exec()

    def before_exec_fake_mode(self):
        """Write the radar namelist without accessing input data."""
        WRFRUN.states.check_wrfrun_context(True)
        WRFRUN.states.WRFRUN_WORK_STATUS = "radremap"

        namelist = WRFRUN.namelist.get_namelist("radremap")
        initialization = namelist["initialization"]
        history_file = Path(initialization.get("inifile") or "").name
        grid_base_file = Path(initialization.get("inigbf") or "").name
        radar_file = Path(namelist["radremapopt"].get("radfname") or "").name
        mark = WRFRUN.states.NAMELIST_CHANGE_MARK

        if len(history_file) >= 6 and history_file[-6:].isdigit():
            outtime = int(history_file[-6:])
            valid_time = WRFRUN.config["simulation"]["time"]["start_time"] + timedelta(seconds=outtime)
            initime = valid_time.strftime("%Y-%m-%d_%H:%M:%S")

        else:
            outtime = f"{mark} Set the history time in seconds."
            initime = f"{mark} Set the history valid time."

        WRFRUN.namelist.update_namelist(
            {
                "message_passing": {"nproc_x": 1, "nproc_y": 1, "nprocx_in": 1, "nprocy_in": 1},
                "initialization": {
                    "modelopt": 1,
                    "initime": initime,
                    "initopt": 3,
                    "inifmt": 3,
                    "inisplited": 0,
                    "inifile": f"./{history_file or mark + ' Set the history filename.'}",
                    "inigbf": f"./{grid_base_file or mark + ' Set the grid base filename.'}",
                },
                "radremapopt": {"radfname": f"./{radar_file or mark + ' Set the radar filename.'}"},
                "radremapout": {"dirname": "./outputs/", "outtime": outtime},
            },
            "radremap",
        )
        WRFRUN.namelist.write_namelist(self.namelist_path, "radremap")

    def after_exec(self):
        """Archive remapped radar products and the runtime namelist."""
        if not WRFRUN.states.IS_IN_REPLAY:
            self.add_output_files(
                startswith="",
                output_dir=self.work_path / "outputs",
                save_path=self._output_save_path,
            )
            self.add_output_files(
                filenames="radremap.nml",
                output_dir=self.work_path,
                save_path=self._output_save_path / "logs",
            )

        super().after_exec()


__all__ = ["RadRemap"]
