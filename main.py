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

from kivy.app import App

from bcsfe_gui.ui import build_screen_manager


class BCSFEApp(App):
    title = "Battle Cats Save Editor"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.session = None  # set once a save file is loaded; see bcsfe_gui.session

    def build(self):
        return build_screen_manager()


if __name__ == "__main__":
    BCSFEApp().run()
