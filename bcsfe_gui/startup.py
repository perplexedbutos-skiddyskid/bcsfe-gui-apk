"""
Startup glue between the vendored `bcsfe` core library (from BCSFE-Python,
src/bcsfe, unmodified) and the Kivy app.

This re-implements, in GUI form, exactly what bcsfe.__main__.migrate() and
bcsfe.__main__.main() do for the CLI (verified by reading those two
functions in the supplied source) -- EXCEPT we never import bcsfe.__main__
itself, because that module calls main() unconditionally at import time
(it ends with a bare `main()` call at module scope). Importing it would
immediately try to run the TUI event loop. So we only import `bcsfe` and
`bcsfe.core` and drive the same two steps ourselves:

  1. copy the package's bundled `files/` (locales, themes) into a writable,
     per-install data directory, once per version (bcsfe.copy_to_data_dir).
  2. call core.core_data.init_data() to build Config/Logger/LocalManager/etc.

All paths are redirected into the Android app's private, writable storage
(App.user_data_dir) via core.set_data_dir_path/set_config_path/set_log_path
*before* step 2 runs, so this never touches os.environ["HOME"] (which may
not be meaningfully set under python-for-android) and never needs any
storage permission.

Known limitation, stated plainly: this has not been run inside an actual
built APK or against a real device -- it is written directly from reading
bcsfe's own startup code, not from an observed run. Treat first-run
behaviour (especially the resource copy) as the first thing to check if
the app fails to start.
"""

from __future__ import annotations

import importlib.resources as resources
import traceback


class StartupError(Exception):
    """Raised when bcsfe core data cannot be initialized. Carries the
    original traceback text so the UI can show something debuggable
    instead of a bare crash."""

    def __init__(self, message: str, tb: str):
        super().__init__(message)
        self.tb = tb


def initialize_bcsfe(app_data_dir: str) -> None:
    """Point the vendored bcsfe core at `app_data_dir` and bring it up.

    `app_data_dir` should be the Kivy App's `user_data_dir` (private,
    writable, survives app updates, wiped on uninstall -- the right place
    for editor config/locale/theme/log data on Android).

    Must be called exactly once, before any other bcsfe.core API is used,
    and from a background thread (it does file I/O: on first run / first
    launch after a version bump it copies the bundled locale+theme files,
    which is a few hundred small files).
    """
    import bcsfe
    from bcsfe import core, __app_name__, __version__

    data_path = core.Path(app_data_dir)
    core.set_data_dir_path(data_path)
    core.set_config_path(data_path.add("config.yaml"))
    core.set_log_path(data_path.add("bcsfe_gui.log"))

    try:
        version_path = data_path.add("version.txt")
        need_copy = True
        if version_path.exists():
            try:
                need_copy = version_path.read().to_str().strip() != __version__
            except Exception:
                need_copy = True

        if need_copy:
            package_files = resources.files(__app_name__).joinpath("files")
            bcsfe.copy_to_data_dir(package_files, package_files)
            version_path.write(core.Data(__version__))

        core.core_data.init_data()

        # No console on Android: any bcsfe y/n prompt (e.g. "use alternative
        # game data repo?") would call input() and raise EOFError. Answer no.
        from bcsfe.cli import dialog_creator

        dialog_creator.yes_no_key = lambda *args, **kwargs: False
    except Exception as e:  # noqa: BLE001 - we want to surface this to the UI
        raise StartupError(str(e), traceback.format_exc()) from e
