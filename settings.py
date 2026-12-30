"""Per-user preferences and an opt-in systemd user timer."""
from contextlib import suppress
import json
import os
from pathlib import Path
import subprocess
import tempfile

from engine import LABELS, DEFAULT
from cleaner_paths import tr, FLATPAK, KEYS, report_for

CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
if not CONFIG.is_absolute():
    CONFIG = Path.home() / ".config"
FILE = CONFIG / "disk-cleaner/settings.json"
UNITS = CONFIG / "systemd/user"
MODES = {"daily": tr('Täglich'), "days": tr('Wochentage'), "weekly": tr('Wöchentlich'), "monthly": tr('Monatlich')}
DAYS = (tr('Mo'), tr('Di'), tr('Mi'), tr('Do'), tr('Fr'), tr('Sa'), tr('So'))
EN = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
TIMER = "disk-cleaner.timer"
SERVICE = "disk-cleaner.service"
LAUNCHER = Path(__file__).resolve().with_name("disk-cleaner")
DEFAULTS = dict(selected=DEFAULT, downloads_days=14, cache_days=7, enabled=False,
                mode="days", days=[0, 2, 4], weekday=0, monthday=1, hour=9, minute=0,
                paths={}, pinned={})


def validate(s):
    if (not isinstance(s, dict) or s.keys() != DEFAULTS.keys()
            or any(type(s[k]) is not type(v) for k, v in DEFAULTS.items())
            or not all(isinstance(k, str) and k in LABELS for k in s["selected"])
            or s["paths"].keys() - KEYS or s["mode"] not in MODES
            or s["downloads_days"] not in (7, 14) or s["cache_days"] not in (7, 14)
            or s["weekday"] not in range(7) or not 1 <= s["monthday"] <= 31
            or not 0 <= s["hour"] < 24 or not 0 <= s["minute"] < 60
            or any(type(d) is not int or d not in range(7) for d in s["days"])):
        raise ValueError(tr('Ungültige Einstellungen'))
    if FLATPAK and s["enabled"]:
        raise ValueError(tr('Zeitpläne sind nur in der nativen Ausgabe verfügbar.'))
    if s["mode"] == "days" and not s["days"]:
        raise ValueError(tr('Mindestens einen Wochentag auswählen.'))
    if s["enabled"] and not s["selected"]:
        raise ValueError(tr('Mindestens eine Kategorie auswählen.'))


def load():
    s = json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else DEFAULTS.copy()
    validate(s)
    return s


def calendar(s):
    validate(s)
    hour = f"{s['hour']:02}:{s['minute']:02}:00"
    mode = s["mode"]
    if mode == "monthly":
        day = s["monthday"]
        if day == 31:
            return ["*-*~01 " + hour]
        result = [f"*-*-{day:02} " + hour]
        if day == 30:
            result.append("*-02~01 " + hour)
        if day == 29:
            # Timer wakes on the 28th and 29th. The runner checks February's last day.
            result.append("*-02-28 " + hour)
        return result
    days = s["days"] if mode == "days" else [s["weekday"]]
    prefix = "" if mode == "daily" else ",".join(EN[d] for d in days) + " "
    return [prefix + "*-*-* " + hour]


def summary(s):
    if not s["enabled"]:
        return tr('Zeitplan aus')
    mode = s["mode"]
    label = MODES[mode]
    if mode == "days":
        label = " ".join(DAYS[d] for d in s["days"])
    elif mode == "weekly":
        label = tr("Jeden {day}").format(day=DAYS[s["weekday"]])
    elif mode == "monthly":
        label = tr('Am {day}. des Monats').format(day=s['monthday'])
    return tr('{label} · {hour:02}:{minute:02} Uhr').format(label=label, hour=s['hour'], minute=s['minute'])


def targets(report, selected):
    return {k: [d["path"] for d in report["paths"][k]["directories"]] for k in selected}


def atomic(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf-8") as f:
        f.write(content)
    os.replace(f.name, path)


def control(*args):
    result = subprocess.run(["systemctl", "--user", *args], capture_output=True, text=True, timeout=20)
    if result.returncode:
        raise ValueError(result.stderr.strip() or tr('Zeitplan konnte nicht eingerichtet werden.'))


def units(s):
    launcher = str(LAUNCHER).replace("%", "%%").replace("$", "$$")
    service = '[Unit]\nDescription=Disk Cleaner\n[Service]\nType=oneshot\nNoNewPrivileges=yes\n'
    service += f"ExecStart={json.dumps(launcher, ensure_ascii=False)} scheduled\n"
    timer = "[Unit]\nDescription=Disk Cleaner\n[Timer]\n" + "".join(
        "OnCalendar=" + value + "\n" for value in calendar(s))
    return service, timer + "AccuracySec=1min\n[Install]\nWantedBy=timers.target\n"


def save(s):
    validate(s)
    report = report_for(s["paths"])
    old = load()
    s["pinned"] = targets(report, s["selected"]) if s["enabled"] else {}
    if not s["enabled"] and not old["enabled"]:
        atomic(FILE, json.dumps(s, indent=2, ensure_ascii=False) + "\n")
        return

    # Pause the previous run policy before replacing a live timer. Fail closed
    # if systemd rejects an update or the settings cannot be written.
    disabled = dict(s, enabled=False, pinned={})
    atomic(FILE, json.dumps(disabled, indent=2, ensure_ascii=False) + "\n")
    if not s["enabled"]:
        control("disable", "--now", TIMER)
        return
    try:
        service, timer = units(s)
        atomic(UNITS / SERVICE, service)
        atomic(UNITS / TIMER, timer)
        control("daemon-reload")
        control("enable", TIMER)
        control("restart", TIMER)
        atomic(FILE, json.dumps(s, indent=2, ensure_ascii=False) + "\n")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        with suppress(OSError, ValueError, subprocess.SubprocessError):
            control("disable", "--now", TIMER)
        raise ValueError(tr('Automatik bleibt ausgeschaltet. {error}').format(error=error)) from error
