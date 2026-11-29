"""
wrfrun.model.wrf.exec_wrap
##########################

Function wrapper of WPS/WRF :doc:`Executables </api/model.wrf.core>`.

.. autosummary::
    :toctree: generated/

    geogrid
    ungrib
    metgrid
    real
    wrf
    dfi
    ndown
"""

from pathlib import Path
from typing import Optional, Union

from wrfrun.core import WRFRUN

from .core import DFI, WRF, GeoGrid, MetGrid, NDown, Real, UnGrib


def geogrid(geogrid_tbl_file: Union[str, None] = None) -> Path:
    """
    Function interface for :class:`GeoGrid <wrfrun.model.wrf.core.GeoGrid>`.

    :param geogrid_tbl_file: Custom GEOGRID.TBL file path. Defaults to None.
    :return: Output save path.
    :rtype: Path
    """
    return GeoGrid(geogrid_tbl_file, WRFRUN.config.get_core_num())()


def ungrib(vtable_file: Union[str, None] = None, input_data_path: Optional[str] = None, prefix="FILE") -> Path:
    """
    Function interface for :class:`UnGrib <wrfrun.model.wrf.core.UnGrib>`.

    :param vtable_file: Path of the Vtable file.
                        Defaults to :attr:`VtableFiles.ERA_PL <vtable.VtableFiles.ERA_PL>`.
    :type vtable_file: str
    :param input_data_path: Directory path of input GRIB files.
                            Defaults to ``input_data_path`` set in user's config file.
    :type input_data_path: str
    :param prefix: Prefix of outputs.
    :type prefix: str
    :return: Output save path.
    :rtype: Path
    """
    return UnGrib(vtable_file, input_data_path).set_ungrib_output_prefix(prefix)()


def metgrid(
    geogrid_data_path: Optional[str] = None,
    ungrib_data_path: Optional[str] = None,
    fg_names: Union[str, list[str]] = "FILE",
    geogrid_run_id: str | None = None,
    ungrib_run_id: str | None = None,
) -> Path:
    """
    Function interface for :class:`MetGrid <wrfrun.model.wrf.core.MetGrid>`.

    :param geogrid_data_path: Directory path of :class:`GeoGrid <wrfrun.model.wrf.core.GeoGrid>` outputs.
                              If is ``None``, try to use the output path specified by config file.
    :type geogrid_data_path: str
    :param ungrib_data_path: Directory path of :class:`UnGrib <wrfrun.model.wrf.core.UnGrib>` outputs.
                             If is ``None``, try to use the output path specified by config file.
    :type ungrib_data_path: str
    :param fg_names: ``fg_name`` of metgrid, a single prefix string or a string list.
    :type fg_names: str | list
    :param geogrid_run_id: Run ID containing ``geogrid`` outputs when
                           ``geogrid_data_path`` is omitted.
    :param ungrib_run_id: Run ID containing ``ungrib`` outputs when
                          ``ungrib_data_path`` is omitted.
    :return: Output save path.
    :rtype: Path
    """
    return MetGrid(
        geogrid_data_path,
        ungrib_data_path,
        WRFRUN.config.get_core_num(),
        geogrid_run_id,
        ungrib_run_id,
    ).set_metgrid_fg_names(fg_names)()


def real(metgrid_data_path: Union[str, None] = None, metgrid_run_id: str | None = None) -> Path:
    """
    Function interface for :class:`Real <wrfrun.model.wrf.core.Real>`.

    :param metgrid_data_path: Directory path of :class:`MetGrid <wrfrun.model.wrf.core.MetGrid>` outputs.
                              If is ``None``, try to use the workspace path or output path in the config file.
    :param metgrid_run_id: Run ID containing ``metgrid`` outputs when
                           ``metgrid_data_path`` is omitted.
    :return: Output save path.
    :rtype: Path
    """
    return Real(metgrid_data_path, WRFRUN.config.get_core_num(), metgrid_run_id)()


def wrf(
    input_file_dir_path: Union[str, None] = None,
    restart_file_dir_path: Optional[str] = None,
    save_restarts=False,
    input_run_id: str | None = None,
) -> Path:
    """
    Function interface for :class:`WRF <wrfrun.model.wrf.core.WRF>`.

    :param input_file_dir_path: Directory path of input data.
    :param restart_file_dir_path: Directory path of restart files.
    :param save_restarts: If saving restart files. Defaults to False.
    :param input_run_id: Run ID containing the default ``real`` or ``ndown``
                         inputs when ``input_file_dir_path`` is omitted.
    :return: Output save path.
    :rtype: Path
    """
    return WRF(input_file_dir_path, restart_file_dir_path, save_restarts, WRFRUN.config.get_core_num(), input_run_id)()


def dfi(input_file_dir_path: Optional[str] = None, update_real_output=True) -> Path:
    """
    Function interface for :class:`DFI <wrfrun.model.wrf.core.DFI>`.

    :param input_file_dir_path: Directory path of input data.
    :type input_file_dir_path: str
    :param update_real_output: If update corresponding files in :class:`Real <wrfrun.model.wrf.core.Real>` outputs.
    :type update_real_output: bool
    :return: Output save path.
    :rtype: Path
    """
    return DFI(input_file_dir_path, update_real_output, WRFRUN.config.get_core_num())()


def ndown(
    wrfout_file_path: str,
    real_output_dir_path: Optional[str] = None,
    update_namelist=True,
    real_run_id: str | None = None,
) -> Path:
    """
    Function interface for :class:`NDown <wrfrun.model.wrf.core.NDown>`.

    :param wrfout_file_path: wrfout file path.
    :type wrfout_file_path: str
    :param real_output_dir_path: Directory path of :class:`Real <wrfrun.model.wrf.core.Real>` outputs.
    :type real_output_dir_path: str
    :param update_namelist: If update namelist settings for the final integral.
    :type update_namelist: bool
    :param real_run_id: Run ID containing ``real`` outputs when
                        ``real_output_dir_path`` is omitted.
    :return: Output save path.
    :rtype: Path
    """
    return NDown(wrfout_file_path, real_output_dir_path, update_namelist, WRFRUN.config.get_core_num(), real_run_id)()


__all__ = ["geogrid", "ungrib", "metgrid", "real", "wrf", "dfi", "ndown"]
