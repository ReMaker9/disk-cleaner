"""Resolve Linux directory candidates. No scanning of contents or deletion."""
import gettext
import json
import os
from pathlib import Path
import platform
import shlex

# German is the source language. Keep paths, JSON and CLI switches locale-independent.
_catalog = gettext.translation("disk-cleaner", Path(__file__).resolve().parent / "locale", fallback=True)
tr = _catalog.gettext
ntr = _catalog.ngettext
ENGLISH = _catalog.info().get("language") == "en"

FLATPAK = Path("/.flatpak-info").is_file()
APP_ID = "io.github.remaker9.DiskCleaner"
if FLATPAK and os.environ.get("FLATPAK_ID") == "io.github.remaker9.disk-cleaner":
    APP_ID = os.environ["FLATPAK_ID"]
NATIVE_ONLY = {"packages", "temp", "journal", "crashes"}
FLATPAK_WARNING = tr('Schließe vor dem Löschen alle betroffenen Programme und Browser. Flatpak kann offene Dateien außerhalb der Sandbox nicht zuverlässig erkennen.')

# Directory candidates, never a list of files or a recursive cleanup allowlist.
PACKAGES = {
    "APT": ("debian ubuntu linuxmint pop raspbian kali elementary zorin",
            ["/var/cache/apt/archives"]),
    "DNF": ("fedora rhel centos rocky almalinux ol amzn",
            ["/var/cache/libdnf5", "/var/cache/dnf"]),
    "pacman": ("arch archarm manjaro endeavouros garuda cachyos",
               ["/var/cache/pacman/pkg"]),
    "Zypper": ("opensuse opensuse-leap opensuse-tumbleweed suse sles sled",
               ["/var/cache/zypp/packages"]),
}
BROWSERS = {
    "chrome": ("google-chrome", "com.google.Chrome"),
    "firefox": ("mozilla/firefox", "org.mozilla.firefox"),
    "chromium": ("chromium", "org.chromium.Chromium"),
    "brave": ("BraveSoftware/Brave-Browser", "com.brave.Browser"),
    "edge": ("microsoft-edge", "com.microsoft.Edge"),
    "vivaldi": ("vivaldi", "com.vivaldi.Vivaldi"),
    "opera": ("opera", "com.opera.Opera"),
}
KEYS = {"downloads", "cache", "thumbnails", "trash", *BROWSERS}
if not FLATPAK:
    KEYS.update(NATIVE_ONLY)


def package_defaults(release):
    for name in [release.get("ID", ""), *release.get("ID_LIKE", "").split()]:
        for manager, (ids, paths) in PACKAGES.items():
            if name in ids.split():
                return manager, paths
    return None, []


def distinct_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(tr('Doppelter JSON-Schlüssel {key!r}').format(key=key))
        result[key] = value
    return result


def read_config(filename):
    data = json.loads(filename.read_text(encoding="utf-8"), object_pairs_hook=distinct_keys)
    if not isinstance(data, dict) or set(data) != {"version", "paths"}:
        raise ValueError(tr('JSON muss version und paths enthalten'))
    if type(data["version"]) is not int or data["version"] != 1:
        raise ValueError(tr('Nur JSON-Version 1 wird unterstützt'))
    paths = data["paths"]
    if not isinstance(paths, dict):
        raise ValueError(tr('paths muss ein Objekt sein'))
    if FLATPAK:
        for key in NATIVE_ONLY.intersection(paths):
            if paths.pop(key) is not None:
                raise ValueError(tr('{key} ist nur in der nativen Ausgabe verfügbar.').format(key=key))
    unknown = paths.keys() - KEYS
    if unknown:
        raise ValueError(tr('Unbekannte Kategorie ') + ", ".join(sorted(unknown)))
    return paths


def directory(value, home):
    if not isinstance(value, str) or not value or not value.isprintable():
        raise ValueError(tr('Ungültiger Verzeichnisname'))
    path = home / value[2:] if value.startswith("~/") else Path(value)
    if not path.is_absolute() or ".." in path.parts or value.startswith("~//"):
        raise ValueError(tr('Absoluten Pfad oder ~/… ohne .. angeben ({value!r})').format(value=value))
    if path.resolve() in (Path("/"), home.resolve()):
        raise ValueError(tr('Wurzel- und Home-Verzeichnis ausgeschlossen ({value!r})').format(value=value))
    return path


def downloads(config_home, home):
    try:
        lines = (config_home / "user-dirs.dirs").read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return [home / "Downloads"], "Standard"
    # Never execute user-dirs.dirs or substitute arbitrary shell variables.
    for line in reversed(lines):
        key, sep, raw = line.partition("=")
        if sep and key.strip() == "XDG_DOWNLOAD_DIR":
            words = shlex.split(raw, comments=True)
            if len(words) != 1:
                return [], "XDG ungültig"
            target = words[0]
            if target == "$HOME" or target.startswith("$HOME/"):
                target = str(home) + target[5:]
            if not target or Path(target) == home:
                return [], "XDG deaktiviert"
            return [directory(target, home)], "XDG"
    return [home / "Downloads"], "Standard"


def discover(release, env, home, overrides, *, flatpak=False):
    """Report source and presence for each candidate, including missing paths."""
    def base(key, default):
        # Flatpak writes the permitted user-dirs.dirs into its private config.
        # Caches and trash, in contrast, are mounted at their host paths.
        if flatpak and key in ("XDG_CACHE_HOME", "XDG_DATA_HOME"):
            key = "HOST_" + key
        path = Path(env.get(key, ""))
        return path if path.is_absolute() else default

    if flatpak and NATIVE_ONLY.intersection(overrides):
        raise ValueError(tr('Systempfade sind in der Flatpak-Ausgabe nicht verfügbar.'))
    manager, packages = package_defaults(release)
    entries = {}

    def add(key, defaults, source="Standard"):
        if key in overrides:
            value = overrides[key]
            if value is None:
                defaults, source = [], "JSON deaktiviert"
            else:
                defaults = value if isinstance(value, list) else [value]
                if not defaults or (key == "cache" and len(defaults) != 1):
                    raise ValueError(tr('Ungültige Pfadanzahl für {category}').format(category=key))
                source = "JSON"
        paths = list(dict.fromkeys(directory(str(p) if isinstance(p, Path) else p, home)
                                   for p in defaults))
        entries[key] = {"source": source, "directories": [
            {"path": str(p), "is_directory": p.is_dir()} for p in paths
        ]}
        return paths

    if "downloads" in overrides:
        add("downloads", [])
    else:
        add("downloads", *downloads(base("XDG_CONFIG_HOME", home / ".config"), home))
    if not flatpak:
        add("temp", [base("TMPDIR", "/tmp"), "/tmp", "/var/tmp"], "System")
    cache = add("cache", [base("XDG_CACHE_HOME", home / ".cache")], "XDG")
    cache_source = "JSON cache" if "cache" in overrides else "XDG"
    add("thumbnails", [root / "thumbnails" for root in cache], cache_source)
    add("trash", [base("XDG_DATA_HOME", home / ".local/share") / "Trash/files"], "XDG")
    if not flatpak:
        add("packages", packages, manager or "Unbekannt")
        add("journal", ["/var/log/journal", "/run/log/journal"])
        add("crashes", ["/var/crash", "/var/lib/systemd/coredump"])
    for key, (folder, app) in BROWSERS.items():
        candidates = [root / folder for root in cache]
        if cache:
            candidates.append(home / ".var/app" / app / "cache" / folder)
            if key in ("firefox", "chromium"):
                candidates.append(home / "snap" / key / "common/.cache" / folder)
        add(key, candidates, cache_source + " / App" if cache else cache_source)
    return {"distribution": release.get("PRETTY_NAME") or release.get("ID", "Linux"),
            "id": release.get("ID"), "package_manager": manager, "paths": entries}


def host_release(path):
    release = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.partition("=")
        if sep and key in {"PRETTY_NAME", "ID", "ID_LIKE"}:
            values = shlex.split(value)
            if len(values) == 1:
                release[key] = values[0]
    return release


def report_for(overrides):
    try:
        release = host_release(Path("/run/host/os-release")) if FLATPAK else platform.freedesktop_os_release()
    except (OSError, ValueError):
        release = {}
    return discover(release, os.environ, Path.home(), overrides, flatpak=FLATPAK)


def source_label(source):
    return {"Standard": tr("Standard"), "System": tr("System"),
            "XDG ungültig": tr("XDG ungültig"), "XDG deaktiviert": tr("XDG deaktiviert"),
            "JSON deaktiviert": tr("JSON deaktiviert"), "Unbekannt": tr("Unbekannt")}.get(source, source)


def print_report(report, as_json):
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    print(report["distribution"], "·", report["package_manager"] or tr('Paketverwaltung unbekannt'))
    for key, entry in report["paths"].items():
        print(f"{key:12}  {source_label(entry['source'])}")
        for item in entry["directories"]:
            status = tr('vorhanden') if item["is_directory"] else tr('nicht gefunden')
            print(f"  {item['path']}  ({status})")
