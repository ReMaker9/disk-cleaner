"""GTK 4 desktop application. The same planner is used by the CLI and timer."""
import math
from pathlib import Path
import shutil
import subprocess
from threading import Thread

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk

from cleaner_paths import tr, source_label, APP_ID, BROWSERS, FLATPAK, FLATPAK_WARNING, report_for, read_config
from engine import file_count, ALL_LABELS, LABELS, Plan, scan, execute, human, HELPER
import settings

ICONS = ("system-software-package-manager", "folder", "multimedia-photo-viewer",
         "disk-usage-analyzer", "utilities-log-viewer", "mintreport", "folder-download",
         "user-trash-full", "google-chrome", "firefox", "chromium", "brave", "microsoft-edge",
         "vivaldi", "opera")
COLORS = ("#74e0ad", "#77b4ff", "#be9df9", "#f1b76e")
LEGEND = (tr('Benutzer-Cache') if FLATPAK else tr('System'), tr('Browser-Cache'), tr('Downloads'), tr('Papierkorb'))
RULES_TITLE = tr('Aufbewahrung') if FLATPAK else tr('Regeln & Zeitplan')


def box(vertical=False, gap=0, css=None):
    widget = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,
                     spacing=gap)
    if css:
        widget.add_css_class(css)
    return widget


def label(text="", css=None, expand=False, wrap=False):
    w = Gtk.Label(label=text, xalign=0, hexpand=expand, wrap=wrap, use_markup=False)
    if css:
        w.add_css_class(css)
    return w


def button(text, cb, css=None):
    w = Gtk.Button(label=text)
    w.connect("clicked", lambda *_: cb())
    if css:
        w.add_css_class(css)
    return w


def line(*children, css=None, gap=10):
    r = box(gap=gap, css=css)
    for child in children:
        r.append(child)
    return r


def icon(name, size=22):
    theme = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
    if FLATPAK:
        # Host themes may link to files outside the sandbox.
        if name in ICONS[8:]:
            mark = Gtk.Label(label={"google-chrome": "G", "firefox": "F", "chromium": "C",
                                    "brave": "B", "microsoft-edge": "E", "vivaldi": "V", "opera": "O"}[name], valign=Gtk.Align.CENTER)
            mark.add_css_class("browser-mark")
            mark.add_css_class(name)
            mark.set_size_request(size, size)
            return mark
        name = {"multimedia-photo-viewer": "image-x-generic-symbolic",
                "disk-usage-analyzer": "folder-symbolic", "drive-harddisk": "drive-harddisk-symbolic",
                "folder-download": "folder-download-symbolic", "user-trash-full": "user-trash-symbolic"}.get(name, name)
    elif not theme.has_icon(name):
        name = "application-x-executable" if name in ICONS[:8] else "web-browser"
    img = Gtk.Image.new_from_icon_name(name)
    img.set_pixel_size(size)
    return img


def panel(name):
    w = box(True, css="panel")
    w.append(label(name, "paneltitle"))
    return w


def scroll(content):
    sw = Gtk.ScrolledWindow(vexpand=True)
    sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    sw.set_child(content)
    return sw


def dropdown(choices, index):
    combo = Gtk.DropDown.new_from_strings(choices)
    combo.set_selected(index)
    return combo


class Window(Gtk.ApplicationWindow):
    def __init__(self, app, s):
        super().__init__(application=app, title=tr('Datenträgerbereinigung'))
        if FLATPAK:
            self.add_css_class("flatpak")
            self.set_default_size(928, 626)
        else:
            self.set_default_size(1100, 798)
        style = Gtk.CssProvider()
        style.load_from_path(str(Path(__file__).with_name("style.css")))
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), style, 800)
        self.s = s
        self.plan = Plan()
        self.busy = False
        self.report = report_for(s["paths"])
        app_icon = APP_ID if FLATPAK else "disk-cleaner"
        self.set_icon_name(app_icon)
        header = Gtk.HeaderBar(show_title_buttons=True)
        header.set_title_widget(Gtk.Box())
        header.pack_start(line(icon(app_icon if Gtk.IconTheme.get_for_display(
            Gdk.Display.get_default()).has_icon(app_icon) else "accessories-system-cleaner"),
            label(tr('Datenträgerbereinigung') + (" · Flatpak" if FLATPAK else ""), "strong")))
        self.nav = line(button(RULES_TITLE, self.rules), button(tr('Pfade & JSON'), self.paths),
                        button(tr('Terminal (CLI)'), self.terminal), gap=7)
        header.pack_end(self.nav)
        self.set_titlebar(header)
        self.root = box(True)
        self.set_child(self.root)
        self.main = box(True)
        self.root.append(self.main)
        content = box(True, 9 if FLATPAK else 12, "body")
        self.main.append(scroll(content))
        self.ring = Gtk.DrawingArea(content_width=132, content_height=124 if FLATPAK else 142)
        self.ring.set_draw_func(self.draw_ring)
        self.status = label(tr('Analyse läuft …'), "green")
        self.amount = label("–", "amount")
        totals = box(True, 3)
        totals.set_valign(Gtk.Align.CENTER)
        for w in (self.status, self.amount, label(tr('können freigegeben werden'), "muted")):
            totals.append(w)
        legend = box(True, 8)
        legend.set_valign(Gtk.Align.CENTER)
        self.legend = []
        for i, name in enumerate(LEGEND):
            val = label("", "strong")
            self.legend.append(val)
            legend.append(line(label("●", f"color{i}"), label(name, "muted", True), val))
        legend.set_size_request(200 if FLATPAK else 222, -1)
        disk = box(True, 15)
        disk.set_valign(Gtk.Align.CENTER)
        disk.set_size_request(196 if FLATPAK else 230, -1)
        disk.append(line(icon("drive-harddisk"), label(self.report["distribution"], "strong")))
        self.disk_usage = Gtk.ProgressBar()
        self.free = label("", "muted")
        disk.append(self.disk_usage)
        disk.append(self.free)
        content.append(line(self.ring, totals, box_spacer(), legend, box_spacer(),
                            Gtk.Separator(orientation=Gtk.Orientation.VERTICAL), disk,
                            css="summary", gap=12 if FLATPAK else 24))
        tables = box(gap=18)
        tables.set_homogeneous(True)
        self.checks, self.sizes, self.headers, self.hints = {}, {}, [], {}
        for is_browser, title in enumerate((tr('Eigene Dateien') if FLATPAK else tr('System & Dateien'), tr('Browser-Cache'))):
            card = box(True, css="panel")
            tables.append(card)
            val = label("", "color1" if is_browser else "green")
            self.headers.append(val)
            card.append(line(icon("web-browser-symbolic" if is_browser else "drive-harddisk-symbolic"),
                             label(title, "strong", True), val, css="paneltitle"))
            rows = box(True)
            rows.set_homogeneous(True)
            rows.set_vexpand(True)
            card.append(rows)
            for (key, name), image in zip(ALL_LABELS.items(), ICONS):
                if key not in LABELS or (key in BROWSERS) != is_browser:
                    continue
                if key == "packages" and self.report["package_manager"]:
                    name = tr("{manager}-Paketcache").format(manager=self.report["package_manager"])
                check = Gtk.CheckButton(active=key in self.s["selected"], hexpand=True)
                self.checks[key] = check
                self.sizes[key] = label("", "muted")
                self.hints[key] = label("", "hint")
                inner = line(icon(image, 25), label(name), self.hints[key], label("", expand=True),
                             self.sizes[key], gap=11)
                check.set_child(inner)
                check.connect("toggled", self.update)
                rows.append(line(check, css="data"))
        content.append(tables)
        self.schedule = button("", self.rules)
        self.notes = button(tr('Hinweise'), lambda: self.message(tr('Analyse'), "\n".join(sorted(self.plan.notes))))
        content.append(line(icon("security-high-symbolic", 19),
                            label(FLATPAK_WARNING if FLATPAK else tr('Cookies, Verlauf, Lesezeichen und Passwörter bleiben erhalten.'),
                                  "muted", True, True), self.notes, self.schedule))
        self.selected = label("", "total")
        self.count = label("", "hint")
        bottom = box(True, 3)
        bottom.append(self.selected)
        bottom.append(self.count)
        self.refresh = button(tr('Erneut analysieren'), self.analyze)
        self.clean = button(tr('Auswahl bereinigen …'), self.confirm, "primary")
        self.main.append(line(bottom, box_spacer(), self.refresh, self.clean, css="footer"))
        self.connect("close-request", lambda *_: self.busy and self.cleaning)
        self.cleaning = False
        self.analyze()

    def draw_ring(self, area, cr, width, height):
        cr.translate(width / 2, height / 2)
        def color(hexcolor):
            cr.set_source_rgb(*(int(hexcolor[i:i+2], 16) / 255 for i in (1, 3, 5)))
        angle = -math.pi / 2
        cr.set_line_width(10)
        values = getattr(self, "values", [])
        color("#41464e")
        cr.arc(0, 0, 55, 0, 2 * math.pi)
        cr.stroke()
        for value, shade in zip(values, COLORS):
            if value:
                end = angle + 2 * math.pi * value / sum(values)
                gap = min((end-angle) / 4, .035) if value != sum(values) else 0
                color(shade)
                cr.arc(0, 0, 55, angle + gap, end - gap)
                cr.stroke()
                angle = end
        color(COLORS[0])
        cr.set_line_width(7)
        cr.set_line_cap(1)
        cr.move_to(1, -3)
        cr.line_to(21, -24)
        cr.stroke()
        cr.move_to(-9, -6)
        cr.line_to(9, 10)
        cr.line_to(1, 23)
        cr.curve_to(-13, 23, -22, 16, -26, 10)
        cr.curve_to(-18, 9, -12, 4, -9, -6)
        cr.fill()
        for x, y, r in [(-16,-17,8),(-4,-25,4),(22,10,5)]:
            for a, b in [(0,-1),(.26,-.26),(1,0),(.26,.26),(0,1),(-.26,.26),(-1,0),(-.26,-.26)]:
                cr.line_to(x + r*a, y + r*b)
            cr.fill()

    def message(self, title, text, accept=None, action=tr('Bestätigen')):
        dialog = Gtk.Dialog(title=title, transient_for=self, modal=True)
        dialog.set_default_size(535, -1)
        dialog.add_button(tr('Abbrechen') if accept else tr('Schließen'), Gtk.ResponseType.CANCEL)
        if accept:
            dialog.add_button(action, Gtk.ResponseType.OK).add_css_class("primary")
        body = box(True, 14, "body")
        notice = label(text, wrap=True)
        notice.set_max_width_chars(72)
        body.append(notice)
        dialog.get_content_area().append(body)
        def response(d, value):
            d.destroy()
            if value == Gtk.ResponseType.OK and accept:
                accept()
        dialog.connect("response", response)
        dialog.present()
        return body

    def background(self, work, done, cleaning=False):
        self.busy, self.cleaning = True, cleaning
        self.main.set_sensitive(False)
        self.nav.set_sensitive(False)
        self.status.set_text(tr('Bereinigung läuft …') if cleaning else tr('Analyse läuft …'))
        def finish(result, error):
            self.busy = False
            self.main.set_sensitive(True)
            self.nav.set_sensitive(True)
            if error:
                self.status.set_text(tr('Vorgang angehalten'))
                self.message(tr('Hinweis'), str(error))
                if cleaning:
                    self.analyze()
            else:
                done(result)
            return False
        def worker():
            try:
                result = work()
            except Exception as error:
                GLib.idle_add(finish, None, error)
            else:
                GLib.idle_add(finish, result, None)
        Thread(target=worker, daemon=True).start()

    def analyze(self):
        def work():
            report = report_for(self.s["paths"])
            return report, scan(report, self.s)
        def show(result):
            self.report, self.plan = result
            usage = shutil.disk_usage(settings.CONFIG if FLATPAK else Path.home())
            self.disk_usage.set_fraction(usage.used / usage.total)
            self.free.set_text(tr('{free} frei von {total}').format(free=human(usage.free), total=human(usage.total)))
            self.status.set_text(tr('Analyse abgeschlossen'))
            self.notes.set_visible(bool(self.plan.notes))
            self.schedule.set_label(tr('Flatpak-Zugriff') if FLATPAK else settings.summary(self.s))
            self.schedule.set_tooltip_text(tr('Gespeicherte Kategorien · ') + ", ".join(
                LABELS[k] for k in self.s["selected"]))
            self.update()
        self.background(work, show)

    def keys(self):
        return [k for k, w in self.checks.items() if w.get_active()]

    def update(self, *_):
        keys = self.keys()
        amounts = self.plan.sizes
        browser = sum(amounts[k] for k in BROWSERS)
        total = sum(amounts.values())
        self.values = (total-browser-amounts["downloads"]-amounts["trash"], browser,
                       amounts["downloads"], amounts["trash"])
        self.amount.set_text(human(total))
        self.ring.queue_draw()
        for w, size in zip(self.legend, self.values):
            w.set_text(human(size))
        for w, size in zip(self.headers, [total-browser, browser]):
            w.set_text(human(size))
        for k, w in self.sizes.items():
            w.set_text(human(amounts[k]))
        for k, age in (("downloads", self.s["downloads_days"]), ("temp", self.s["cache_days"]),
                       ("journal", 30)):
            if k in self.hints:
                self.hints[k].set_text(tr('älter als {days} Tage').format(days=age))
        self.selected.set_text(human(sum(amounts[k] for k in keys)))
        self.count.set_text(tr('{selected} von {total} ausgewählt').format(selected=len(keys), total=len(LABELS)))
        self.clean.set_sensitive(any(i.key in keys for i in self.plan.items))

    def confirm(self):
        items = self.plan.selected(self.keys())
        notes = [tr('{files} ({size}) endgültig löschen?').format(files=file_count(len(items)), size=human(sum((i.size for i in items))))]
        keys = {i.key for i in items}
        if FLATPAK:
            notes.append(FLATPAK_WARNING)
        if "downloads" in keys:
            notes.append(tr('Downloads älter als {days} Tage sind enthalten.').format(days=self.s['downloads_days']))
        if "trash" in keys:
            notes.append(tr('Auch Dateien im Papierkorb werden entfernt.'))
        if any(i.admin for i in items):
            notes.append(tr('Systemdateien benötigen eine Administratorfreigabe über PolicyKit.'))
        body = self.message(tr('Auswahl prüfen'), "\n\n".join(notes), lambda: self.remove(items), tr('Jetzt löschen'))
        files = Gtk.TextView(editable=False, cursor_visible=False, monospace=True)
        shown = items[:1000]
        files.get_buffer().set_text("\n".join(
            f"{human(i.size)}   {str(i.path)!r}" for i in shown) +
            (tr('\n… und {files} mehr').format(files=file_count(len(items) - 1000)) if len(items)>1000 else ""))
        view = scroll(files)
        view.set_size_request(565, 235)
        body.append(view)

    def remove(self, items):
        def result(data):
            count, size, skipped = data
            self.message(tr('Bereinigung abgeschlossen'),
                         tr('{files} gelöscht · {size}\n{skipped} übersprungen').format(files=file_count(count), size=human(size), skipped=skipped))
            self.analyze()
        self.background(lambda: execute(items, self.s["cache_days"]), result, True)

    def page(self, name, subtitle, save=None):
        self.nav.set_visible(False)
        self.main.set_visible(False)
        self.page_root = box(True)
        self.root.append(self.page_root)
        content = box(True, 16, "body")
        self.page_root.append(scroll(content))
        content.append(label(name, "title"))
        content.append(label(subtitle, "muted", wrap=True))
        columns = box(gap=18)
        columns.set_homogeneous(True)
        content.append(columns)
        actions = line(box_spacer(), button(tr('Abbrechen') if save else tr('Zur Übersicht'), self.back),
                       css="footer")
        if save:
            actions.append(button(tr('Übernehmen'), save, "primary"))
        self.page_root.append(actions)
        return columns

    def back(self):
        self.root.remove(self.page_root)
        self.main.set_visible(True)
        self.nav.set_visible(True)

    def persist(self, s):
        def commit():
            try:
                settings.save(s)
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                self.message(tr('Einstellungen konnten nicht gespeichert werden'), str(error))
                return
            self.s = s
            self.back()
            self.analyze()
        try:
            settings.validate(s)
            report = report_for(s["paths"])
        except (OSError, ValueError) as error:
            self.message(tr('Einstellungen prüfen'), str(error))
            return
        if s["enabled"]:
            paths = settings.targets(report, s["selected"])
            names = ", ".join(LABELS[k] for k in s["selected"])
            msg = tr('{schedule}\n\nOhne Rückfrage löschen für\n{categories}\n\nGeschützte Systemdateien werden übersprungen.').format(schedule=settings.summary(s), categories=names)
            if "downloads" in paths:
                msg += tr('\n\nDownloads älter als {days} Tage\n').format(days=s['downloads_days']) + "\n".join(paths["downloads"])
            if "trash" in paths:
                msg += tr('\n\nDateien im Papierkorb ohne Altersgrenze\n') + "\n".join(paths["trash"])
            self.message(tr('Zeitplan bestätigen'), msg, commit, tr('Automatik aktivieren'))
        else:
            commit()

    def rules(self):
        s = self.s
        dl, cache = [dropdown([tr('7 Tage'), tr('14 Tage')], int(s[k] == 14))
                     for k in ("downloads_days", "cache_days")]
        if FLATPAK:
            def save_manual():
                self.persist(dict(s, selected=self.keys(), downloads_days=7*(1+dl.get_selected()),
                                  cache_days=7*(1+cache.get_selected())))
            columns = self.page(RULES_TITLE, tr('Übernehmen speichert die Fristen und die aktuelle Auswahl auch für die CLI.'), save_manual)
            left, right = panel(tr('Dateien behalten')), panel(tr('Flatpak-Zugriff'))
            columns.append(left)
            columns.append(right)
            left.append(line(label(tr('Downloads'), expand=True), dl, css="row"))
            left.append(line(label(tr('Caches und Vorschaubilder'), expand=True), cache, css="row"))
            left.append(label(tr('Maßgeblich ist die letzte Änderung. Im Download-Ordner werden nur abgeschlossene Dateien auf der obersten Ebene berücksichtigt. Für den Papierkorb gilt keine Frist.'), "explain", wrap=True))
            right.append(label(tr('Flatpak bereinigt freigegebene Benutzerordner. Die verfügbaren Verzeichnisse siehst du unter „Pfade & JSON“.'), "explain", wrap=True))
            right.append(label(tr('Für Systemdateien, temporäre Systemordner und Zeitpläne nutze die native Ausgabe.'), "explain", wrap=True))
            right.append(label(FLATPAK_WARNING, "explain", wrap=True))
            return
        auto = Gtk.Switch(active=s["enabled"], valign=Gtk.Align.CENTER)
        mode = dropdown(list(settings.MODES.values()), list(settings.MODES).index(s["mode"]))
        days = [Gtk.ToggleButton(label=name, active=i in s["days"]) for i, name in enumerate(settings.DAYS)]
        week = dropdown(list(settings.DAYS), s["weekday"])
        def spin(key, lo, hi):
            w = Gtk.SpinButton.new_with_range(lo, hi, 1)
            if key in ("hour", "minute"):
                def padded(spin):
                    spin.set_text(f"{spin.get_value_as_int():02d}")
                    return True
                w.connect("output", padded)
            w.set_value(s[key])
            w.set_wrap(True)
            if key in ('hour', 'minute'):
                padded(w)
            return w
        month, hh, mm = spin("monthday", 1, 31), spin("hour", 0, 23), spin("minute", 0, 59)
        def save():
            self.persist(dict(s, selected=self.keys(), downloads_days=7*(1+dl.get_selected()),
                cache_days=7*(1+cache.get_selected()), enabled=auto.get_active(),
                mode=list(settings.MODES)[mode.get_selected()], weekday=week.get_selected(),
                monthday=month.get_value_as_int(), days=[i for i,w in enumerate(days) if w.get_active()],
                hour=hh.get_value_as_int(), minute=mm.get_value_as_int()))
        columns = self.page(tr('Regeln & Zeitplan'), tr('Übernehmen speichert auch die aktuelle Kategorieauswahl für CLI und Zeitplan.'), save)
        left, right = panel(tr('Aufbewahrung')), panel(tr('Zeitplan'))
        columns.append(left)
        columns.append(right)
        for title, combo, hint in [
            (tr('Downloads'), dl, tr('Nur abgeschlossene Dateien direkt im Downloads-Ordner. Unterordner bleiben erhalten.')),
            (tr('Temporäre Dateien & Cache'), cache, tr('Gilt auch für Paketcache, Browser, Vorschaubilder und Absturzberichte.'))]:
            left.append(line(label(title, "strong", True), combo, css="row"))
            left.append(label(hint, "explain", wrap=True))
        left.append(label(tr('Maßgeblich ist die letzte Änderung. Für archivierte Systemprotokolle gelten 30 Tage.'), "explain", wrap=True))
        left.append(label(tr('Der Papierkorb hat keine Aufbewahrungsfrist.'), "explain", wrap=True))
        right.append(line(label(tr('Automatisch bereinigen'), "strong", True), auto, css="row"))
        right.append(line(label(tr('Häufigkeit'), expand=True), mode, css="row"))
        by_day = line(*days, css="row", gap=5)
        by_week = line(label(tr('Wochentag'), expand=True), week, css="row")
        by_month = line(label(tr('Tag im Monat'), expand=True), month, css="row")
        month_hint = label(tr('Fehlt der gewählte Tag, gilt der Monatsletzte.'), "explain", wrap=True)
        for w in (by_day, by_week, by_month, month_hint):
            right.append(w)
        def switch(*_):
            for i, w in enumerate((by_day, by_week, by_month), 1):
                w.set_visible(mode.get_selected() == i)
            month_hint.set_visible(by_month.get_visible())
        mode.connect("notify::selected", switch)
        switch()
        right.append(line(label(tr('Uhrzeit'), expand=True), hh, label(":"), mm, css="row"))
        right.append(label(tr('{count} Kategorien ausgewählt. Die Automatik läuft in deiner Sitzung ohne Administratorrechte.').format(count=len(self.keys())), "explain", wrap=True))

    def paths(self):
        state = self.s.copy()
        def apply():
            self.persist(dict(state, selected=self.keys()))
        columns = self.page(tr('Pfade & JSON'), tr('Eigene Pfade ersetzen die angegebenen Einträge. Alle anderen werden automatisch ermittelt.'), apply)
        left, right = panel(tr('Pfadquelle')), panel(tr('Verzeichnisse'))
        columns.append(left)
        columns.append(right)
        source = label("", "explain", wrap=True)
        view = Gtk.TextView(editable=False, wrap_mode=Gtk.WrapMode.CHAR, cursor_visible=False)
        view.set_size_request(300, 390)
        def show(overrides):
            try:
                report = report_for(overrides)
            except (OSError, ValueError, RuntimeError) as error:
                self.message(tr('Pfade prüfen'), str(error))
                return
            state["paths"] = overrides
            source.set_text(report["distribution"] + " · " + (report["package_manager"] or "Linux")
                            + (tr('\nEigene Pfade aus JSON') if overrides else tr('\nAutomatische Erkennung')))
            lines = []
            for key, entry in report["paths"].items():
                lines.append(LABELS[key] + " · " + source_label(entry["source"]))
                for item in entry["directories"]:
                    path = Path(item["path"])
                    shown = str(path)
                    if FLATPAK and path.is_relative_to(Path.home()):
                        shown = "~/" + str(path.relative_to(Path.home()))
                    lines.append(("✓  " if item["is_directory"] else "–  ") + shown)
                lines.append("")
            view.get_buffer().set_text("\n".join(lines))
        def choose():
            dialog = Gtk.FileChooserNative.new(tr('JSON-Datei auswählen'), self, Gtk.FileChooserAction.OPEN, tr('Öffnen'), tr('Abbrechen'))
            def response(d, value):
                if value == Gtk.ResponseType.ACCEPT:
                    try:
                        show(read_config(Path(d.get_file().get_path())))
                    except (OSError, ValueError, TypeError) as error:
                        self.message(tr('JSON-Datei prüfen'), str(error))
                d.destroy()
            dialog.connect("response", response)
            dialog.show()
        left.append(line(button(tr('Automatisch'), lambda: show({})), button(tr('JSON-Datei öffnen …'), choose), css="row"))
        left.append(source)
        left.append(label(tr('Prüfe jeden Pfad vor dem Übernehmen. Dabei wird auch die aktuelle Kategorieauswahl gespeichert.'), "explain", wrap=True))
        left.append(label(tr('✓  sichtbar     –  fehlt oder ist nicht freigegeben') if FLATPAK else tr('✓  vorhanden     –  nicht gefunden'), "explain"))
        right.append(scroll(view))
        show(state["paths"])

    def terminal(self):
        columns = self.page(tr('Terminal (CLI)'), tr('Im Terminal gelten die zuletzt gespeicherten Regeln und Kategorien.'))
        left, right = panel(tr('Befehle')), panel(tr('Gespeicherte Einstellungen'))
        columns.append(left)
        columns.append(right)
        commands = [(tr('Pfade anzeigen'), "paths"), (tr('Eigene Pfade prüfen'), "paths --config pfade.json"),
                           (tr('Dateien ohne Löschung anzeigen'), "clean --dry-run"), (tr('Mit Bestätigung bereinigen'), "clean"),
                           (tr('Regeln anzeigen'), "config show")]
        cmd = "disk-cleaner" if shutil.which("disk-cleaner") else "./disk-cleaner"
        if FLATPAK:
            columns.set_homogeneous(False)
            left.set_size_request(522, -1)
            right.set_hexpand(True)
            cmd = "flatpak run " + APP_ID
            commands[1] = (tr('Pfade als JSON'), "paths --json")
        else:
            commands.append((tr('Zeitplan prüfen'), "schedule status"))
        for name, args in commands:
            left.append(label(name, "caption"))
            w = label(cmd + " " + args, "code")
            w.set_wrap(True)
            w.set_selectable(True)
            left.append(w)
        for title, text in [(tr('Kategorien'), str(len(self.s["selected"]))),
                            (tr('Downloads'), tr('{days} Tage').format(days=self.s['downloads_days'])),
                            (tr('Cache') if FLATPAK else tr('Temp / Cache'), tr('{days} Tage').format(days=self.s['cache_days']))]:
            right.append(line(label(title, "muted", True), label(text), css="row"))
        if FLATPAK:
            right.append(label(FLATPAK_WARNING, "explain", wrap=True))
        else:
            right.append(line(label(tr('Systemhelfer'), "muted", True), label(tr('Installiert') if Path(HELPER).is_file() else tr('Nicht installiert')), css="row"))
            right.append(label(settings.summary(self.s), "explain", wrap=True))
        right.append(label(tr('Mit --only kannst du einzelne Kategorien angeben, etwa clean --dry-run --only downloads firefox.'), "explain", wrap=True))


def box_spacer():
    return Gtk.Box(hexpand=True)


def run(s):
    app = Gtk.Application(application_id=APP_ID, flags=Gio.ApplicationFlags.NON_UNIQUE)
    def activate(application):
        Window(application, s).present()
    app.connect("activate", activate)
    return app.run([])
