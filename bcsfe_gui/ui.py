"""
All Kivy screens for the Battle Cats Save Editor GUI.

Design choices, stated rather than hidden:

* Cat list uses a plain ScrollView + GridLayout, paged 50 rows at a time,
  instead of RecycleView. ~600 cats in a GridLayout is not the most
  efficient Kivy pattern, but RecycleView's view-recycling interacts
  with per-row TextInput state in ways that are easy to get subtly wrong
  without being able to run the app to check. Paging keeps each screen's
  live widget count small (and therefore fast) while keeping the simpler,
  more obviously-correct widget model. If this is too slow on a real
  device, switching the cat grid to RecycleView is the natural next step.
* Cat and item display names are fetched lazily, in a background thread,
  only on request ("Load names" button) -- they require GameDataGetter to
  download the game's data pack over the network. Nothing here assumes
  network access is available; everything works on raw IDs if it isn't.
* No popup ever claims a write succeeded unless save_file.to_file() (via
  bcsfe_gui.session.write_to_path) returned without raising.
"""

from __future__ import annotations

import os
import traceback

from kivy.app import App
from kivy.clock import Clock
from kivy.lang import Builder
from kivy.properties import StringProperty
from kivy.uix.screenmanager import Screen, ScreenManager, SlideTransition
from kivy.uix.popup import Popup
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button

from bcsfe_gui import session
from bcsfe_gui.fields import BASIC_FIELDS

KV = """
<HeaderBar@BoxLayout>:
    size_hint_y: None
    height: dp(48)
    spacing: dp(6)
    padding: dp(6), 0

<StatusLabel@Label>:
    size_hint_y: None
    height: dp(28)
    color: 0.85, 0.85, 0.85, 1

<LoadingScreen>:
    BoxLayout:
        orientation: "vertical"
        padding: dp(24)
        spacing: dp(12)
        Label:
            text: "Battle Cats Save Editor"
            font_size: "22sp"
        Label:
            id: status_label
            text: root.status_text
            color: 0.8, 0.8, 0.8, 1

<HomeScreen>:
    BoxLayout:
        orientation: "vertical"
        padding: dp(24)
        spacing: dp(14)
        Label:
            text: "Battle Cats Save Editor"
            font_size: "22sp"
            size_hint_y: None
            height: dp(40)
        StatusLabel:
            id: status_label
            text: root.status_text
        Button:
            text: "Open save file..."
            size_hint_y: None
            height: dp(52)
            on_release: root.go_to_file_picker()
        Button:
            text: "About / what this does"
            size_hint_y: None
            height: dp(44)
            on_release: root.show_about()
        Widget:

<FilePickScreen>:
    BoxLayout:
        orientation: "vertical"
        padding: dp(10)
        spacing: dp(8)
        Label:
            text: "Pick your SAVE_DATA file"
            size_hint_y: None
            height: dp(32)
        Label:
            text_size: self.width, None
            size_hint_y: None
            height: self.texture_size[1]
            font_size: "12sp"
            color: 0.75, 0.75, 0.75, 1
            text: ("Android's storage rules may hide the game's own save folder from this list. If browsing doesn't reach it, copy SAVE_DATA somewhere visible first (e.g. with a file manager), or type/paste the full path below.")
        FileChooserListView:
            id: chooser
            path: root.start_path
            filters: ["*"]
        TextInput:
            id: manual_path
            size_hint_y: None
            height: dp(44)
            multiline: False
            hint_text: "or type/paste a full file path here"
        BoxLayout:
            size_hint_y: None
            height: dp(50)
            spacing: dp(8)
            Button:
                text: "Back"
                on_release: root.go_back()
            Button:
                text: "Load this file"
                on_release: root.load_selected()

<CountryCodeScreen>:
    BoxLayout:
        orientation: "vertical"
        padding: dp(16)
        spacing: dp(10)
        Label:
            text: "Couldn't auto-detect the save's region.\\nPick the country code it belongs to:"
            halign: "center"
            size_hint_y: None
            height: dp(60)
        ScrollView:
            GridLayout:
                id: cc_grid
                cols: 1
                size_hint_y: None
                height: self.minimum_height
                spacing: dp(4)
        Button:
            text: "Cancel"
            size_hint_y: None
            height: dp(44)
            on_release: root.go_back()

<HubScreen>:
    BoxLayout:
        orientation: "vertical"
        padding: dp(16)
        spacing: dp(10)
        Label:
            id: summary_label
            text: root.summary_text
            size_hint_y: None
            height: dp(70)
            halign: "center"
            text_size: self.width, None
        Button:
            text: "Basic Items (cat food, XP, tickets, NP...)"
            size_hint_y: None
            height: dp(52)
            on_release: root.go_basic_items()
        Button:
            text: "Cats (unlock / levels)"
            size_hint_y: None
            height: dp(52)
            on_release: root.go_cats()
        Button:
            text: "Save / Export"
            size_hint_y: None
            height: dp(52)
            on_release: root.go_save()
        Widget:
        Button:
            text: "Close file (back to home)"
            size_hint_y: None
            height: dp(44)
            on_release: root.go_home()

<BasicItemsScreen>:
    BoxLayout:
        orientation: "vertical"
        padding: dp(10)
        spacing: dp(6)
        HeaderBar:
            Button:
                text: "< Back"
                size_hint_x: None
                width: dp(90)
                on_release: root.go_back()
            Label:
                text: "Basic Items"
        ScrollView:
            GridLayout:
                id: fields_grid
                cols: 1
                size_hint_y: None
                height: self.minimum_height
                spacing: dp(4)
                padding: dp(4)
        BoxLayout:
            size_hint_y: None
            height: dp(50)
            Button:
                text: "Apply all changes"
                on_release: root.apply_all()

<CatsScreen>:
    BoxLayout:
        orientation: "vertical"
        padding: dp(10)
        spacing: dp(6)
        HeaderBar:
            Button:
                text: "< Back"
                size_hint_x: None
                width: dp(90)
                on_release: root.go_back()
            Label:
                text: "Cats"
        BoxLayout:
            size_hint_y: None
            height: dp(44)
            spacing: dp(6)
            Button:
                text: "Load names (needs internet)"
                on_release: root.load_names()
            Button:
                text: "Unlock all on this page"
                on_release: root.unlock_all_page()
        ScrollView:
            GridLayout:
                id: cats_grid
                cols: 1
                size_hint_y: None
                height: self.minimum_height
                spacing: dp(2)
        BoxLayout:
            size_hint_y: None
            height: dp(50)
            spacing: dp(8)
            Button:
                text: "< Prev page"
                on_release: root.prev_page()
            Label:
                id: page_label
                text: root.page_text
            Button:
                text: "Next page >"
                on_release: root.next_page()

<SaveScreen>:
    BoxLayout:
        orientation: "vertical"
        padding: dp(16)
        spacing: dp(10)
        HeaderBar:
            Button:
                text: "< Back"
                size_hint_x: None
                width: dp(90)
                on_release: root.go_back()
            Label:
                text: "Save / Export"
        Label:
            id: path_label
            text: root.path_text
            text_size: self.width, None
            size_hint_y: None
            height: dp(60)
        TextInput:
            id: save_as_path
            hint_text: "Save-as path (leave blank to overwrite original)"
            multiline: False
            size_hint_y: None
            height: dp(44)
        Label:
            text_size: self.width, None
            size_hint_y: None
            height: self.texture_size[1]
            font_size: "12sp"
            color: 0.75, 0.75, 0.75, 1
            text: "A timestamped backup of the original file is written next to it before any overwrite."
        Button:
            text: "Write save file"
            size_hint_y: None
            height: dp(52)
            on_release: root.do_save()
        Label:
            id: result_label
            text: root.result_text
            text_size: self.width, None
            size_hint_y: None
            height: dp(80)
"""

Builder.load_string(KV)


def show_popup(title: str, message: str, tb: str = ""):
    content = BoxLayout(orientation="vertical", spacing=8, padding=8)
    body = Label(text=message, text_size=(380, None))
    content.add_widget(body)
    if tb:
        from kivy.uix.scrollview import ScrollView

        sv = ScrollView(size_hint_y=0.6)
        tb_label = Label(text=tb, text_size=(380, None), size_hint_y=None, font_size="11sp")
        tb_label.bind(texture_size=lambda i, v: setattr(i, "height", v[1]))
        sv.add_widget(tb_label)
        content.add_widget(sv)
    close_btn = Button(text="OK", size_hint_y=None, height=44)
    content.add_widget(close_btn)
    popup = Popup(title=title, content=content, size_hint=(0.9, 0.7))
    close_btn.bind(on_release=popup.dismiss)
    popup.open()


class LoadingScreen(Screen):
    status_text = StringProperty("Starting up...")

    def on_pre_enter(self, *args):
        Clock.schedule_once(lambda dt: self.start_init(), 0.1)

    def start_init(self):
        from bcsfe_gui.startup import initialize_bcsfe, StartupError

        app = App.get_running_app()

        def work():
            try:
                initialize_bcsfe(app.user_data_dir)
                Clock.schedule_once(lambda dt: self.finish_ok())
            except StartupError as e:
                Clock.schedule_once(lambda dt: self.finish_error(str(e), e.tb))
            except Exception as e:  # noqa: BLE001
                Clock.schedule_once(lambda dt: self.finish_error(str(e), traceback.format_exc()))

        session.run_in_background(work)

    def finish_ok(self):
        self.manager.current = "home"

    def finish_error(self, message, tb):
        self.status_text = "Startup failed."
        show_popup("Startup failed", message, tb)


class HomeScreen(Screen):
    status_text = StringProperty("No save file loaded.")

    def go_to_file_picker(self):
        self.manager.current = "file_pick"

    def show_about(self):
        show_popup(
            "About",
            "GUI front-end for the bcsfe (BCSFE-Python) save editor core, "
            "built for Android via Kivy/buildozer.\n\n"
            "This edits a local SAVE_DATA file you provide. It does not talk "
            "to the game's servers except for optional, on-demand item/cat "
            "name lookups, which need internet and are never required to "
            "edit or save.\n\n"
            "Back up your save before editing. A timestamped backup is also "
            "made automatically next to the original before any overwrite.",
        )


class FilePickScreen(Screen):
    start_path = StringProperty(os.path.expanduser("~"))

    def on_pre_enter(self, *args):
        for candidate in (
            "/storage/emulated/0",
            "/sdcard",
            os.path.expanduser("~"),
        ):
            if os.path.isdir(candidate):
                self.start_path = candidate
                break

    def go_back(self):
        self.manager.current = "home"

    def load_selected(self):
        manual = self.ids.manual_path.text.strip()
        if manual:
            path_str = manual
        else:
            sel = self.ids.chooser.selection
            if not sel:
                show_popup("No file selected", "Pick a file in the list, or type a path.")
                return
            path_str = sel[0]
        self._try_load(path_str, country_code=None)

    def _try_load(self, path_str: str, country_code):
        app = App.get_running_app()
        try:
            sess = session.load_from_path(path_str, country_code)
        except session.NeedsCountryCode:
            cc_screen = self.manager.get_screen("country_code")
            cc_screen.pending_path = path_str
            self.manager.current = "country_code"
            return
        except session.SessionError as e:
            show_popup("Could not load save", str(e), e.tb)
            return
        except Exception as e:  # noqa: BLE001
            show_popup("Could not load save", str(e), traceback.format_exc())
            return

        app.session = sess
        hub = self.manager.get_screen("hub")
        hub.refresh_summary()
        self.manager.current = "hub"


class CountryCodeScreen(Screen):
    pending_path = StringProperty("")

    def on_pre_enter(self, *args):
        grid = self.ids.cc_grid
        grid.clear_widgets()
        try:
            choices = session.country_code_choices()
        except Exception as e:  # noqa: BLE001
            show_popup("Error", f"Could not list country codes: {e}")
            choices = []
        for cc_obj, code_str in choices:
            btn = Button(text=code_str, size_hint_y=None, height=44)
            btn.bind(on_release=lambda inst, cc=cc_obj: self.pick(cc))
            grid.add_widget(btn)

    def pick(self, cc_obj):
        picker = self.manager.get_screen("file_pick")
        picker._try_load(self.pending_path, cc_obj)

    def go_back(self):
        self.manager.current = "file_pick"


class HubScreen(Screen):
    summary_text = StringProperty("")

    def refresh_summary(self):
        app = App.get_running_app()
        sf = app.session.save_file
        try:
            cc = sf.cc.get_code()
        except Exception:
            cc = "?"
        try:
            gv = sf.game_version.to_string()
        except Exception:
            gv = "?"
        self.summary_text = (
            f"Loaded: {app.session.loaded_path.to_str()}\n"
            f"Country code: {cc}   Game version: {gv}"
        )

    def go_basic_items(self):
        self.manager.get_screen("basic_items").refresh()
        self.manager.current = "basic_items"

    def go_cats(self):
        self.manager.get_screen("cats").refresh()
        self.manager.current = "cats"

    def go_save(self):
        self.manager.get_screen("save").refresh()
        self.manager.current = "save"

    def go_home(self):
        app = App.get_running_app()
        app.session = None
        self.manager.current = "home"


class BasicItemFieldRow(BoxLayout):
    def __init__(self, field, session_obj, **kwargs):
        super().__init__(orientation="horizontal", size_hint_y=None, height=52, spacing=6, **kwargs)
        self.field = field
        self.session_obj = session_obj
        self.add_widget(Label(text=field.label, size_hint_x=0.55, halign="left", text_size=(None, None)))
        from kivy.uix.textinput import TextInput

        self.input = TextInput(
            text=str(session.get_basic_value(session_obj, field.attr)),
            multiline=False,
            input_filter="int",
            size_hint_x=0.45,
        )
        self.add_widget(self.input)

    def apply(self):
        text = self.input.text.strip() or "0"
        try:
            value = int(text)
        except ValueError:
            value = 0
        clamped, was_clamped = session.set_basic_value(self.session_obj, self.field.attr, value)
        self.input.text = str(clamped)
        return was_clamped


class BasicItemsScreen(Screen):
    def refresh(self):
        app = App.get_running_app()
        grid = self.ids.fields_grid
        grid.clear_widgets()
        self.rows = []
        for field in BASIC_FIELDS:
            row = BasicItemFieldRow(field, app.session)
            self.rows.append(row)
            grid.add_widget(row)

    def apply_all(self):
        any_clamped = False
        for row in self.rows:
            if row.apply():
                any_clamped = True
        msg = "Applied to the in-memory save. Go to Save/Export to write it to disk."
        if any_clamped:
            msg += "\n\nOne or more values were out of range and were clamped to fit."
        show_popup("Applied", msg)

    def go_back(self):
        self.manager.current = "hub"


class CatRowWidget(BoxLayout):
    def __init__(self, row, session_obj, **kwargs):
        super().__init__(orientation="horizontal", size_hint_y=None, height=44, spacing=4, **kwargs)
        self.row = row
        self.session_obj = session_obj

        from kivy.uix.checkbox import CheckBox
        from kivy.uix.textinput import TextInput

        self.name_label = Label(
            text=self._label_text(), size_hint_x=0.4, halign="left", text_size=(None, None)
        )
        self.add_widget(self.name_label)

        self.unlocked_box = CheckBox(active=row.unlocked, size_hint_x=0.15)
        self.unlocked_box.bind(active=self.on_unlock_toggle)
        self.add_widget(self.unlocked_box)

        self.base_input = TextInput(
            text=str(row.base_level), multiline=False, input_filter="int", size_hint_x=0.2
        )
        self.add_widget(self.base_input)

        self.plus_input = TextInput(
            text=str(row.plus_level), multiline=False, input_filter="int", size_hint_x=0.2
        )
        self.add_widget(self.plus_input)

        apply_btn = Button(text="Set", size_hint_x=0.15)
        apply_btn.bind(on_release=lambda *_: self.apply_levels())
        self.add_widget(apply_btn)

    def _label_text(self):
        name = self.row.name
        if name:
            return f"#{self.row.cat_id} {name}"
        return f"Cat #{self.row.cat_id}"

    def set_name(self, name):
        self.row.name = name
        self.name_label.text = self._label_text()

    def on_unlock_toggle(self, instance, value):
        try:
            session.set_cat_unlocked(self.session_obj, self.row.cat_id, bool(value))
        except session.SessionError as e:
            show_popup("Error", str(e))

    def apply_levels(self):
        try:
            base = int(self.base_input.text.strip() or "0")
            plus = int(self.plus_input.text.strip() or "0")
        except ValueError:
            show_popup("Error", "Levels must be whole numbers.")
            return
        try:
            cb, cp, clamped = session.set_cat_levels(self.session_obj, self.row.cat_id, base, plus)
        except session.SessionError as e:
            show_popup("Error", str(e))
            return
        self.base_input.text = str(cb)
        self.plus_input.text = str(cp)
        if clamped:
            show_popup("Clamped", "Level values were out of range (0-65535) and were clamped.")


class CatsScreen(Screen):
    page_text = StringProperty("")
    PAGE_SIZE = 50

    def refresh(self):
        app = App.get_running_app()
        sess = app.session
        self.page = 0
        self.all_rows = []
        self.row_widgets = []
        self.ids.cats_grid.clear_widgets()
        self.page_text = "Loading drop data..."

        def work():
            ok = session.load_chara_drop(sess)

            def done(dt):
                if app.session is not sess:
                    return
                self._reload_rows()
                if not ok:
                    show_popup(
                        "Drop data unavailable",
                        "Could not load the game's drop table. You can still unlock "
                        "cats, but their stage-drop flags will not be set.",
                    )

            Clock.schedule_once(done)

        session.run_in_background(work)

    def _reload_rows(self):
        app = App.get_running_app()
        self.all_rows = session.list_cat_rows(app.session)
        self._render_page()

    def _render_page(self):
        app = App.get_running_app()
        grid = self.ids.cats_grid
        grid.clear_widgets()
        start = self.page * self.PAGE_SIZE
        end = start + self.PAGE_SIZE
        page_rows = self.all_rows[start:end]
        self.row_widgets = []
        for row in page_rows:
            w = CatRowWidget(row, app.session)
            self.row_widgets.append(w)
            grid.add_widget(w)
        total_pages = max(1, (len(self.all_rows) + self.PAGE_SIZE - 1) // self.PAGE_SIZE)
        self.page_text = f"Page {self.page + 1} / {total_pages}  (cats {start}-{min(end, len(self.all_rows)) - 1})"

    def next_page(self):
        total_pages = max(1, (len(self.all_rows) + self.PAGE_SIZE - 1) // self.PAGE_SIZE)
        if self.page + 1 < total_pages:
            self.page += 1
            self._render_page()

    def prev_page(self):
        if self.page > 0:
            self.page -= 1
            self._render_page()

    def unlock_all_page(self):
        app = App.get_running_app()
        for w in self.row_widgets:
            w.unlocked_box.active = True  # triggers on_unlock_toggle per row
        show_popup("Done", "All cats on this page are set to unlocked in memory.")

    def load_names(self):
        app = App.get_running_app()
        ids = [w.row.cat_id for w in self.row_widgets]
        widgets_by_id = {w.row.cat_id: w for w in self.row_widgets}

        def work():
            names = session.load_all_cat_names(app.session, ids)

            def apply_names(dt):
                for cid, name in names.items():
                    w = widgets_by_id.get(cid)
                    if w:
                        w.set_name(name)
                if not names:
                    show_popup(
                        "No names loaded",
                        "Could not fetch cat names (likely no internet access, or the "
                        "game data pack hasn't been downloaded for this save's region "
                        "yet). Editing by ID still works fine.",
                    )

            Clock.schedule_once(apply_names)

        session.run_in_background(work)

    def go_back(self):
        self.manager.current = "hub"


class SaveScreen(Screen):
    path_text = StringProperty("")
    result_text = StringProperty("")

    def refresh(self):
        app = App.get_running_app()
        self.path_text = f"Original file: {app.session.loaded_path.to_str()}"
        self.result_text = ""

    def go_back(self):
        self.manager.current = "hub"

    def do_save(self):
        app = App.get_running_app()
        sess = app.session
        target_text = self.ids.save_as_path.text.strip()
        target = target_text or sess.loaded_path.to_str()

        try:
            backup_path = session.make_backup(sess)
        except session.SessionError as e:
            self.result_text = f"Backup failed, nothing was written: {e}"
            show_popup("Backup failed", str(e), e.tb)
            return

        try:
            session.write_to_path(sess, target)
        except session.SessionError as e:
            self.result_text = f"Write failed: {e}\nBackup is safe at: {backup_path}"
            show_popup("Write failed", str(e), e.tb)
            return

        self.result_text = f"Saved to: {target}\nBackup of original: {backup_path}"


def build_screen_manager() -> ScreenManager:
    sm = ScreenManager(transition=SlideTransition())
    sm.add_widget(LoadingScreen(name="loading"))
    sm.add_widget(HomeScreen(name="home"))
    sm.add_widget(FilePickScreen(name="file_pick"))
    sm.add_widget(CountryCodeScreen(name="country_code"))
    sm.add_widget(HubScreen(name="hub"))
    sm.add_widget(BasicItemsScreen(name="basic_items"))
    sm.add_widget(CatsScreen(name="cats"))
    sm.add_widget(SaveScreen(name="save"))
    return sm
