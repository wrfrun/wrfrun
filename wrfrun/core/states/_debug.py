"""
wrfrun.core.states._debug
#########################

.. autosummary::
    :toctree: generated/

    DebugMixIn

:class:`DebugMixIn` provides the debug switches used by session state.
"""

import logging
from os import environ

LOGGER = logging.getLogger("wrfrun")


class DebugMixIn:
    """
    Provide methods and attributes to debug ``wrfrun`` itself.
    """

    _environ_params = [
        "WRFRUN_DEBUG_MODE",
        "WRFRUN_DEBUG_MODE_LOGGER",
        "WRFRUN_DEBUG_MODE_EXECUTABLE",
        "WRFRUN_FAKE_SIMULATION_MODE",
    ]

    def __init__(self):
        """
        Provide methods and attributes to debug ``wrfrun`` itself.
        """
        self._debug_mode: bool = False
        self._debug_mode_logger: bool | None = None
        self._debug_mode_executable: bool | None = None
        self._fake_simulation_mode: bool = False

        if "WRFRUN_DEBUG_MODE" in environ:
            if environ["WRFRUN_DEBUG_MODE"]:
                self._debug_mode = True

            else:
                self._debug_mode = False

        if "WRFRUN_DEBUG_MODE_LOGGER" in environ:
            if environ["WRFRUN_DEBUG_MODE_LOGGER"]:
                self._debug_mode_logger = True

            else:
                self._debug_mode_logger = False

        if "WRFRUN_DEBUG_MODE_EXECUTABLE" in environ:
            if environ["WRFRUN_DEBUG_MODE_EXECUTABLE"]:
                self._debug_mode_executable = True

            else:
                self._debug_mode_executable = False

        if environ.get("WRFRUN_FAKE_SIMULATION_MODE", False):
            self._fake_simulation_mode = True

        else:
            self._fake_simulation_mode = False

        self._change_log_level()

        super().__init__()

    @property
    def DEBUG_MODE(self) -> bool:
        """
        Base switch for all debug options.

        :return: If in debug mode.
        :rtype: bool
        """
        return self._debug_mode

    @DEBUG_MODE.setter
    def DEBUG_MODE(self, value: bool):
        self._debug_mode = value

    @property
    def DEBUG_MODE_LOGGER(self) -> bool:
        """
        Debug switch for logger.

        :return: If is in debug mode.
        :rtype: bool
        """
        if self._debug_mode_logger is None:
            return self._debug_mode
        else:
            return self._debug_mode_logger

    @DEBUG_MODE_LOGGER.setter
    def DEBUG_MODE_LOGGER(self, value: bool | None):
        self._debug_mode_logger = value
        self._change_log_level()

    @property
    def DEBUG_MODE_EXECUTABLE(self) -> bool:
        """
        Debug switch for ``Executable``.

        :return: If is in debug mode.
        :rtype: bool
        """
        if self._debug_mode_executable is None:
            return self._debug_mode
        else:
            return self._debug_mode_executable

    @DEBUG_MODE_EXECUTABLE.setter
    def DEBUG_MODE_EXECUTABLE(self, value: bool):
        self._debug_mode_executable = value

    @property
    def FAKE_SIMULATION_MODE(self) -> bool:
        """
        Simulation mode switch.

        :return: If is in fake simulation mode.
        :rtype: bool
        """
        return self._fake_simulation_mode

    @FAKE_SIMULATION_MODE.setter
    def FAKE_SIMULATION_MODE(self, value: bool):
        if isinstance(value, bool):
            self._fake_simulation_mode = value

            if self._fake_simulation_mode:
                LOGGER.info("Fake simulation mode is switched on. No external command will be called.")
            else:
                LOGGER.info("Fake simulation mode is switched off.")
        else:
            LOGGER.warning(f"Invalid settings for 'FAKE_SIMULATION_MODE'. Expect bool, got ${type(value)}.")

    def _change_log_level(self):
        """
        Change logging level when ``DEBUG_MODE_LOGGER`` is changed.
        """
        if self._debug_mode_logger is None and self._debug_mode:
            is_debug = True

        elif self._debug_mode_logger:
            is_debug = True

        else:
            is_debug = False

        if is_debug:
            LOGGER.setLevel(logging.DEBUG)
            LOGGER.debug("Logger debug mode is on.")

        else:
            LOGGER.setLevel(logging.INFO)
            LOGGER.debug("Logger debug mode is off.")


__all__ = ["DebugMixIn"]
