"""
Entry point for python-for-android / buildozer.

Intentionally does NOT import bcsfe or bcsfe.core at module scope: bcsfe's
own package __init__ pulls in the whole bcsfe.cli package too (see
bcsfe/core/__init__.py's `from bcsfe.cli import color, dialog_creator`),
and some of bcsfe's core objects (Config, Logger, LocalManager, ...) read
from disk paths that are only set correctly once bcsfe_gui.startup has
pointed them at this app's private storage. All of that is deferred until
LoadingScreen.start_init() runs, after the Kivy app (and App.user_data_dir)
actually exists.
"""

import traceback

from kivy.app import App
from kivy.base import ExceptionHandler, ExceptionManager
from kivy.logger import Logger

from bcsfe_gui.ui import build_screen_manager, show_popup


class ShowError(ExceptionHandler):
    """Shows an uncaught UI error instead of closing the app."""

    def handle_exception(self, inst):
        tb = "".join(traceback.format_exception(type(inst), inst, inst.__traceback__))
        Logger.error(tb)
        show_popup("Unexpected error", f"{type(inst).__name__}: {inst}", tb)
        return ExceptionManager.PASS


ExceptionManager.add_handler(ShowError())


class BCSFEApp(App):
    title = "Battle Cats Save Editor"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.session = None  # set once a save file is loaded; see bcsfe_gui.session

    def build(self):
        return build_screen_manager()


if __name__ == "__main__":
    BCSFEApp().run()
