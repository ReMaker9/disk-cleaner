"""Resolve Linux directory candidates. No scanning of contents or deletion."""
import json
import os
from pathlib import Path
import platform
import shlex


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
KEYS = {"downloads", "cache", "temp", "thumbnails", "trash", "packages",
        "journal", "crashes", *BROWSERS}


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
            raise ValueError(f"Doppelter JSON-Schlüssel {key!r}")
        result[key] = value
    return result


def read_config(filename):
    data = json.loads(filename.read_text(encoding="utf-8"), object_pairs_hook=distinct_keys)
    if not isinstance(data, dict) or set(data) != {"version", "paths"}:
        raise ValueError("JSON muss version und paths enthalten")
    if type(data["version"]) is not int or data["version"] != 1:
        raise ValueError("Nur JSON-Version 1 wird unterstützt")
    paths = data["paths"]
    if not isinstance(paths, dict):
        raise ValueError("paths muss ein Objekt sein")
    unknown = paths.keys() - KEYS
    if unknown:
        raise ValueError("Unbekannte Kategorie " + ", ".join(sorted(unknown)))
    return paths


def directory(value, home):
    if not isinstance(value, str) or not value or not value.isprintable():
        raise ValueError("Ungültiger Verzeichnisname")
    path = home / value[2:] if value.startswith("~/") else Path(value)
    if not path.is_absolute() or ".." in path.parts or value.startswith("~//"):
        raise ValueError(f"Absoluten Pfad oder ~/… ohne .. angeben ({value!r})")
    if path.resolve() in (Path("/"), home.resolve()):
        raise ValueError(f"Wurzel- und Home-Verzeichnis ausgeschlossen ({value!r})")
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


def discover(release, env, home, overrides):
    """Report source and presence for each candidate, including missing paths."""
    def base(key, default):
        path = Path(env.get(key, ""))
        return path if path.is_absolute() else default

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
                    raise ValueError(f"Ungültige Pfadanzahl für {key}")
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
    add("temp", [base("TMPDIR", "/tmp"), "/tmp", "/var/tmp"], "System")
    cache = add("cache", [base("XDG_CACHE_HOME", home / ".cache")], "XDG")
    cache_source = "JSON cache" if "cache" in overrides else "XDG"
    add("thumbnails", [root / "thumbnails" for root in cache], cache_source)
    add("trash", [base("XDG_DATA_HOME", home / ".local/share") / "Trash/files"], "XDG")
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


def report_for(overrides):
    try:
        release = platform.freedesktop_os_release()
    except OSError:
        release = {}
    return discover(release, os.environ, Path.home(), overrides)


def print_report(report, as_json):
    if as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    print(report["distribution"], "·", report["package_manager"] or "Paketverwaltung unbekannt")
    for key, entry in report["paths"].items():
        print(f"{key:12}  {entry['source']}")
        for item in entry["directories"]:
            status = "vorhanden" if item["is_directory"] else "nicht gefunden"
            print(f"  {item['path']}  ({status})")
