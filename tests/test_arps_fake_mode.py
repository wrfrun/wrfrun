from datetime import datetime

import f90nml
import pytest

from wrfrun.core import WRFRUN, ExecutableBase, ResourceRef
from wrfrun.core.core import create_wrfrun_session
from wrfrun.model.arps.core.arps3dvar import ARPS3DVar
from wrfrun.model.arps.core.arpssfc import ARPSSFC
from wrfrun.model.arps.core.arpstrn import ARPSTrn
from wrfrun.model.arps.core.ext2arps import EXT2ARPS
from wrfrun.model.arps.core.radremap import RadRemap


@pytest.mark.parametrize(
    ("executable_class", "name", "namelist"),
    [
        (ARPSTrn, "arpstrn", {}),
        (ARPSSFC, "arpssfc", {}),
        (EXT2ARPS, "ext2arps", {}),
        (ARPS3DVar, "arps3dvar", {"incr_out": {"incrdmp": 1}}),
        (RadRemap, "radremap", {"initialization": {}, "radremapopt": {}}),
    ],
)
def test_fake_executable_writes_namelist_without_inputs(tmp_path, executable_class, name, namelist, monkeypatch):
    token = create_wrfrun_session()
    try:
        project = tmp_path / "project"
        WRFRUN.resource.register_default_providers(project, project / ".wrfrun", "common", "run-1")
        WRFRUN.resource.register_provider("workspace_arps", WRFRUN.resource.WORKSPACE_DIR / "arps")
        WRFRUN.states.set_wrfrun_context(True)
        WRFRUN.states.FAKE_SIMULATION_MODE = True
        WRFRUN.states.IS_RECORDING = True
        WRFRUN.config._config = {"simulation": {"time": {"start_time": datetime(2026, 1, 1)}}}
        WRFRUN.namelist.register_namelist_id(name)
        WRFRUN.namelist.read_namelist(namelist, name)

        executable = object.__new__(executable_class)
        work_path = ResourceRef("workspace_arps", name)
        executable.namelist_path = work_path / f"{name}.nml"
        ExecutableBase.__init__(executable, name, f"./{name}", work_path, stdin_file=executable.namelist_path)
        monkeypatch.setattr(WRFRUN.runner, "run", lambda *_: pytest.fail("external program was run"))
        monkeypatch.setattr(WRFRUN.replay, "record", lambda *_: pytest.fail("fake execution was recorded"))
        executable()

        saved = project / "data/outputs/common/run-1" / name / "logs/namelists" / f"{name}.nml"
        assert saved.is_file()
        assert (saved.parent.parent / "command.txt").is_file()
        assert not (project / "data/outputs/common/results" / name).exists()
        assert executable.input_file_config == []
        result = f90nml.read(saved)
        if name == "ext2arps":
            assert WRFRUN.states.NAMELIST_CHANGE_MARK in result["terrain"]["terndta"]
        if name == "arps3dvar":
            assert result["initialization"]["inifile"] == "./arps.hdf000000"
            assert result["incr_out"]["incdmpf"] == "./outputs/arps3dvar.incr"
        if name == "radremap":
            assert WRFRUN.states.NAMELIST_CHANGE_MARK in result["radremapout"]["outtime"]
    finally:
        WRFRUN.reset_session(token)


def test_fake_radremap_derives_time_from_history_name(tmp_path):
    token = create_wrfrun_session()
    try:
        WRFRUN.resource.register_default_providers(tmp_path, tmp_path / ".wrfrun", "common", "run-1")
        WRFRUN.resource.register_provider("workspace_arps", WRFRUN.resource.WORKSPACE_DIR / "arps")
        WRFRUN.states.set_wrfrun_context(True)
        WRFRUN.states.FAKE_SIMULATION_MODE = True
        WRFRUN.config._config = {"simulation": {"time": {"start_time": datetime(2026, 1, 1)}}}
        WRFRUN.namelist.register_namelist_id("radremap")
        WRFRUN.namelist.read_namelist(
            {"initialization": {"inifile": "arps.hdf001800", "inigbf": "arps.hdfgrdbas"},
             "radremapopt": {"radfname": "radar.dat"}},
            "radremap",
        )
        executable = object.__new__(RadRemap)
        executable.namelist_path = ResourceRef("workspace_arps", "radremap/radremap.nml")
        executable.before_exec_fake_mode()
        result = WRFRUN.namelist.get_namelist("radremap")
        assert result["radremapout"]["outtime"] == 1800
        assert result["initialization"]["initime"] == "2026-01-01_00:30:00"
    finally:
        WRFRUN.reset_session(token)
