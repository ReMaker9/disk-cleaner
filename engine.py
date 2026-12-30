"""Plan regular files, then revalidate their identities immediately before removal."""
from collections import Counter
from dataclasses import dataclass, field
import fcntl
import json
import os
from pathlib import Path
import stat
import subprocess
import time

from cleaner_paths import tr, ntr, ENGLISH, BROWSERS, PACKAGES, FLATPAK, KEYS

ALL_LABELS = dict(packages=tr('Paketcache'), temp=tr('Temporäre Dateien'), thumbnails=tr('Vorschaubilder'),
              cache=tr('Anwendungs-Cache'), journal=tr('Systemprotokolle'), crashes=tr('Absturzberichte'),
              downloads=tr('Downloads'), trash=tr('Papierkorb'), chrome="Google Chrome",
              firefox="Mozilla Firefox", chromium="Chromium", brave="Brave",
              edge="Microsoft Edge", vivaldi="Vivaldi", opera="Opera")
LABELS = {key: value for key, value in ALL_LABELS.items() if key in KEYS}
DEFAULT = [key for key in LABELS if key not in ("downloads", "trash", "packages", "journal", "crashes")]
ADMIN = {"packages", "journal", "crashes"}
HELPER = "/usr/lib/disk-cleaner/system-clean"
DAY = 86400
DIR_FLAGS = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY
PARTIAL = (".part", ".crdownload", ".partial", ".download", ".tmp", ".aria2", ".opdownload")
APP_DIRS = ("fontconfig", "mesa_shader_cache", "mesa_shader_cache_db",
            "mesa_shader_cache_sf", "pip/http", "pip/http-v2", "pip/wheels")
BROWSER_NAMES = {"google-chrome": "chrome", "chrome": "chrome", "chrome-browser": "chrome",
                 "chromium-browser": "chromium", "brave-browser": "brave",
                 "msedge": "edge", "microsoft-edge": "edge", "firefox-bin": "firefox",
                 "firefox-esr": "firefox", "vivaldi-bin": "vivaldi", "opera-stable": "opera"}


def file_count(n):
    return ntr("{count} Datei", "{count} Dateien", n).format(count=n)


def human(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1000 or unit == "TB":
            return (f"{n:.0f}" if unit == "B" or (unit != "GB" and n % 1 == 0) else f"{n:.2f}").replace(".", "." if ENGLISH else ",") + " " + unit
        n /= 1000


def busy():
    """Best-effort check for running browsers and files opened by this user."""
    active, files = set(), set()
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            if proc.stat().st_uid != os.getuid():
                continue
            name = (proc / "comm").read_text().strip().lower()
            active.add(BROWSER_NAMES.get(name, name))
            for fd in (proc / "fd").iterdir():
                try:
                    info = fd.stat()
                    if stat.S_ISREG(info.st_mode):
                        files.add((info.st_dev, info.st_ino))
                except OSError:
                    pass
        except (OSError, UnicodeError):
            continue
    return active, files


def open_dir(path):
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError(tr('Kein absoluter Pfad'))
    fd = os.open("/", DIR_FLAGS)
    try:
        for part in path.parts[1:]:
            child = os.open(part, DIR_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise


def signature(s):
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_uid


@dataclass(frozen=True)
class Item:
    key: str
    path: Path
    identity: tuple
    admin: bool = False

    @property
    def size(self):
        return self.identity[2]


@dataclass
class Plan:
    items: list = field(default_factory=list)
    sizes: Counter = field(default_factory=Counter)
    notes: set = field(default_factory=set)

    def selected(self, keys):
        return [i for i in self.items if i.key in keys]


def allowed(key, rel):
    parts = rel.parts
    name = rel.name.lower()
    if key == "downloads":
        return len(parts) == 1 and not name.startswith(".") and not name.endswith(PARTIAL)
    if key == "temp":
        return len(parts) == 1 and not name.startswith(".") and name.endswith((".tmp", ".temp"))
    if key == "thumbnails":
        return name.endswith(".png")
    if key == "crashes":
        return name.endswith((".crash", ".dmp", ".core")) or name.startswith("core.")
    if key == "journal":
        return "@" in name and name.endswith(".journal")
    if key == "packages":
        return name.endswith((".deb", ".rpm", ".pkg.tar.zst", ".pkg.tar.xz"))
    if key in BROWSERS:
        parents = parts[:-1]
        if key == "firefox":
            return parents[-2:] == ("cache2", "entries")
        return (parents[-2:] == ("Cache", "Cache_Data") or
                parents[-1:] in (("Cache",), ("GPUCache",)) or
                parents[-2:] in (("Code Cache", "js"), ("Code Cache", "wasm")))
    return key in ("trash", "cache")


def walk(root, key, plan):
    try:
        fd = open_dir(root)
    except FileNotFoundError:
        return
    except OSError:
        plan.notes.add(tr('{category} · {path} nicht zugänglich oder verlinkt').format(category=LABELS[key], path=root))
        return
    try:
        dev = os.fstat(fd).st_dev
        for base, folders, names, current in os.fwalk(".", dir_fd=fd, follow_symlinks=False):
            if os.fstat(current).st_dev != dev:
                folders.clear()
                continue
            if key in BROWSERS and base == ".":
                # The profile cache may contain much more than web cache data.
                folders[:] = [n for n in folders if not n.startswith(".")]
            if key in ("temp", "downloads") or len(Path(base).parts) >= 16:
                folders.clear()
            for name in names:
                try:
                    s = os.stat(name, dir_fd=current, follow_symlinks=False)
                except OSError:
                    continue
                if stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_dev == dev:
                    yield root / base / name, s
    except OSError:
        plan.notes.add(tr('{category} · {path} nur teilweise lesbar').format(category=LABELS[key], path=root))
    finally:
        os.close(fd)


def scan(report, settings, *, now=None, activity=None, keys=None):
    plan = Plan()
    seen = set()
    now = time.time() if now is None else now
    active, opened = busy() if activity is None else activity
    for key in LABELS:
        if keys is not None and key not in keys:
            continue
        if key in BROWSERS and key in active:
            plan.notes.add(tr('{browser} läuft und wird übersprungen.').format(browser=LABELS[key]))
            continue
        days = {"downloads": settings["downloads_days"], "trash": 0, "journal": 30}.get(
            key, settings["cache_days"])
        for entry in report["paths"][key]["directories"]:
            root = Path(entry["path"])
            if root in (Path.home(), Path("/"), Path("/home"), Path("/var"), Path("/usr"),
                        Path("/etc"), Path("/run"), Path("/opt"), Path("/mnt")):
                plan.notes.add(tr('{category} · Zu allgemeiner Pfad {path}').format(category=LABELS[key], path=root))
                continue
            if key in ("trash", "downloads") and (root in (Path("/tmp"), Path("/var/tmp"))
                    or any(root.is_relative_to(Path.home() / folder) for folder in
                           (".ssh", ".gnupg", ".aws", ".config", ".mozilla"))):
                plan.notes.add(tr('{category} · Geschützter Pfad {path}').format(category=LABELS[key], path=root))
                continue
            if not entry["is_directory"]:
                continue
            # Never recursively sweep a whole cache, browser profile or temp directory.
            bases = [root / part for part in APP_DIRS] if key == "cache" else [root]
            for base in bases:
                for path, s in walk(base, key, plan):
                    if not allowed(key, path.relative_to(root)):
                        continue
                    ident = signature(s)
                    if ident[:2] in seen or ident[:2] in opened or s.st_mtime >= now - days * DAY:
                        continue
                    if key == "downloads" and Path(str(path) + ".aria2").exists():
                        continue
                    privileged = s.st_uid != os.getuid() or not os.access(path.parent, os.W_OK)
                    if privileged and (key not in ADMIN or s.st_uid != 0 or
                                       not system_path(key, path)):
                        continue
                    seen.add(ident[:2])
                    plan.items.append(Item(key, path, ident, privileged))
                    plan.sizes[key] += s.st_size
    return plan


def system_path(key, path):
    """Fixed system locations only. Never accept custom privileged roots."""
    if key == "journal":
        return (path.parent.parent in (Path("/var/log/journal"), Path("/run/log/journal"))
                and len(path.parent.name) == 32 and allowed(key, path))
    if key == "crashes":
        return (path.parent in (Path("/var/crash"), Path("/var/lib/systemd/coredump"))
                and allowed(key, path))
    if key != "packages":
        return False
    if path.parent == Path("/var/cache/apt/archives"):
        return path.suffix == ".deb"
    if path.parent == Path("/var/cache/pacman/pkg"):
        return path.name.endswith((".pkg.tar.zst", ".pkg.tar.xz"))
    return (path.suffix == ".rpm" and
            (path.is_relative_to("/var/cache/zypp/packages") or
             (path.parent.name == "packages" and
              any(path.is_relative_to(root) for root in PACKAGES["DNF"][1]))))


def remove_checked(item):
    fd = open_dir(item.path.parent)
    try:
        s = os.stat(item.path.name, dir_fd=fd, follow_symlinks=False)
        if (not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or signature(s) != item.identity
                or s.st_uid != os.getuid()):
            return False
        os.unlink(item.path.name, dir_fd=fd)
        return True
    finally:
        os.close(fd)


def execute(items, cache_days, *, unattended=False):
    """An authorization failure stops the entire request before any local deletion."""
    if os.getuid() == 0:
        raise PermissionError(tr('Bitte als normaler Benutzer ausführen.'))
    admin = [i for i in items if i.admin]
    if FLATPAK and (admin or unattended):
        raise ValueError(tr('Flatpak erlaubt nur manuelle Bereinigungen eigener Dateien.'))
    removed = size = 0
    if admin and not unattended:
        if not Path(HELPER).is_file():
            raise ValueError(tr('Für Systemdateien das DEB-Paket installieren oder die Systemkategorien abwählen.'))
        request = [[i.key, str(i.path), i.identity] for i in admin]
        response = subprocess.run(["/usr/bin/pkexec", HELPER, str(cache_days)],
                                  input=json.dumps(request), capture_output=True, text=True)
        if response.returncode:
            raise ValueError(tr('Freigabe abgebrochen oder Systembereinigung fehlgeschlagen. Bitte neu analysieren.'))
        removed, size = json.loads(response.stdout)
    active, opened = busy()
    for item in items:
        if item.admin or (item.key in BROWSERS and item.key in active) or item.identity[:2] in opened:
            continue
        try:
            if item.key == "downloads" and Path(str(item.path) + ".aria2").exists():
                continue
            if remove_checked(item):
                size += item.size
                removed += 1
                if item.key == "trash" and item.path.parent.parts[-2:] == ("Trash", "files"):
                    info = item.path.parent.parent / "info" / (item.path.name + ".trashinfo")
                    remove_checked(Item("trash", info, signature(info.lstat())))
        except OSError:
            continue
    return removed, size, len(items) - removed


def system_cleanup(request, days):
    """Called exclusively by the installed, root-owned helper."""
    if os.getuid() != 0 or days not in (7, 14):
        raise ValueError(tr('Ungültige Anfrage'))
    now = time.time()
    items = []
    for key, raw, ident in request:
        path = Path(raw)
        if ".." in path.parts or not system_path(key, path) or ident[5] != 0:
            raise ValueError(tr('Kein zulässiger Systempfad'))
        if ident[3] / 1e9 < now - (30 if key == "journal" else days) * DAY:
            items.append(Item(key, path, tuple(ident), True))
    lock = None
    try:
        if any(i.path.suffix == ".deb" for i in items):
            lock = os.open("/var/cache/apt/archives/lock", os.O_RDWR | os.O_NOFOLLOW)
            fcntl.lockf(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        _, opened = busy()
        count = size = 0
        for item in items:
            try:
                if item.identity[:2] not in opened and remove_checked(item):
                    count += 1
                    size += item.size
            except OSError:
                continue
        return count, size
    finally:
        if lock is not None:
            os.close(lock)
