Profiles
========

Profiles save a project's model configuration and namelist settings so that a
new project can start from the same experiment on this or another machine.
They also include custom scheduler scripts under ``configs/scheduler/`` and
the selected experiment directory. Use ``--experiment all`` to include common
configuration and every experiment's configuration, including empty experiment
directories. ``all`` is reserved and cannot be used as a new experiment name.
They do not include model installations,
input data, outputs, logs, or run workspaces.

Custom scheduler scripts
------------------------

Place a default job script at ``configs/scheduler/submit.sh``. An experiment
can override it with ``configs/experiments/<name>/scheduler/submit.sh``. Each
script must contain these markers exactly once:

.. code-block:: bash

   # wrfrun:environment
   # wrfrun:command

``wrfrun`` replaces them with the experiment/run identity and the command that
starts the Python entry script. Keep scheduler directives and cluster-specific
environment setup in the template itself. Without a custom script, ``wrfrun``
continues to generate its built-in PBS, Slurm, or LSF script.

Save and list profiles
----------------------

Save the ``v01`` experiment in the local profile library:

.. code-block:: console

   $ wrfrun profile save --experiment v01 --global ideal-building

The library follows the operating system's standard user configuration
location. List its saved profiles with:

.. code-block:: console

   $ wrfrun profile save --list

Remove a profile from the same library with:

.. code-block:: console

   $ wrfrun profile save --remove ideal-building

To transfer a profile to another machine, save it to a ZIP file instead:

.. code-block:: console

   $ wrfrun profile save --experiment v01 ideal-building.zip

Save all experiments, including common configuration:

.. code-block:: console

   $ wrfrun profile save --experiment all all-experiments.zip

Saving again to the same destination replaces an existing profile only when
its recorded host, project path, and experiment match. A different or unknown
source requires explicit confirmation with ``--overwrite``:

.. code-block:: console

   $ wrfrun profile save --global ideal-building --overwrite

The existing archive must still have a format version no greater than the new
one and an older creation time. Replacement is atomic after the new ZIP is fully written. Host
and path are origin hints rather than persistent project identifiers, and the
creation time records when the profile was saved, not when its settings changed.

Load a profile
--------------

``load`` always creates a new project directory and refuses to use an existing
one:

.. code-block:: console

   $ wrfrun profile load --global ideal-building --path ./ideal-building-case
   $ wrfrun profile load ideal-building.zip --path ./ideal-building-case

After loading on another machine, update installation paths, geography data
paths, and input data for that machine before running the project.

Compare a profile
-----------------

Compare a global profile with the current project's configuration:

.. code-block:: console

   $ wrfrun profile compare ideal-building
   $ wrfrun profile compare -e v01 ideal-building
   $ wrfrun profile compare -e all -c /path/to/config.toml ideal-building

The output is a line-based unified diff: ``-`` is the saved profile and ``+``
is the current project. It includes added and deleted files, but ignores the
profile manifest, empty directories, input data, and outputs. Non-UTF-8 files
are reported as binary differences. This is a text comparison, so formatting
and comment changes also appear.

A profile saved for one experiment can be compared with ``common`` or that
experiment. Comparing all experiments, or a different experiment, requires a
profile saved with ``--experiment all``.
