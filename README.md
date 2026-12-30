# Disk Cleaner · Datenträgerbereinigung für Linux

Disk Cleaner zeigt, wie viel Platz sich mit alten Cache-Dateien, temporären Dateien und optionalen Downloads gewinnen lässt. Wähle die Kategorien in GTK 4 oder verwende die Kommandozeile. Die Analyse löscht nichts. Erst nach deiner Bestätigung werden die ausgewählten Dateien dauerhaft entfernt. Ein in der nativen Ausgabe ausdrücklich aktivierter Zeitplan läuft ohne erneute Bestätigung.

[English](README.en.md) · [Download 1.2.0](https://github.com/ReMaker9/disk-cleaner/releases/tag/v1.2.0) · [Flatpak installieren](#flatpak) · [Lizenzübersicht](#lizenz) · [MIT-Lizenz](LICENSE) · [Bildrechte und Drittanbieter](THIRD_PARTY.md) · [Pfadbeispiele für Mint und Ubuntu](#pfadbeispiele-für-linux-mint-und-ubuntu) · [Anpassung für Bots und andere Distributionen](#anpassung-für-bots-und-andere-distributionen)

![Übersicht der Datenträgerbereinigung mit Größen pro Kategorie und Browser](vorschau.png)

Die Aufnahmen der nativen Ausgabe und die [zweisprachigen Flatpak-Aufnahmen](docs/screenshots) zeigen isolierte Testdateien und sind von der MIT-Lizenz ausgenommen. Für die abgebildeten Symbole von Mint-Y und GNOME Adwaita gelten [eigene Lizenzbedingungen](#lizenz).

Angezeigt wird die Summe der Dateigrößen. Der tatsächlich frei werdende Platz kann je nach Dateisystem und Laufwerk abweichen.

## Sprachen und Vorschau

Version 1.2.0 unterstützt Deutsch und Englisch. Die Sprache richtet sich nach der Umgebung. Bei der englischen Oberfläche lautet das Bestätigungswort in der CLI `YES`, bei der deutschen `JA`.

[Übersicht](docs/screenshots/de-overview.png) · [Aufbewahrung](docs/screenshots/de-retention.png) · [Pfade](docs/screenshots/de-paths.png) · [Terminal](docs/screenshots/de-terminal.png)

```sh
flatpak run --env=LANGUAGE=en io.github.remaker9.DiskCleaner
flatpak run --env=LANGUAGE=de io.github.remaker9.DiskCleaner
```

## Flatpak

Lade [Disk Cleaner 1.2.0 für x86_64](https://github.com/ReMaker9/disk-cleaner/releases/download/v1.2.0/disk-cleaner_1.2.0_x86_64.flatpak) herunter. Öffne das Terminal im Download-Ordner. Die Installation erfolgt für dein Benutzerkonto. Die GNOME-Laufzeit 51 wird bei Bedarf über Flathub bezogen.

```sh
flatpak install --user --or-update ./disk-cleaner_1.2.0_x86_64.flatpak
flatpak run io.github.remaker9.DiskCleaner
```

**Schließe vor der Bereinigung die betroffenen Browser und Programme.** Die [Sandbox](https://docs.flatpak.org/en/latest/sandbox-permissions.html) kann laufende Programme und offene Dateien auf dem Host nicht zuverlässig erkennen. Die Vorschau löscht nichts.

| Funktion | Flatpak | Natives DEB |
| --- | --- | --- |
| Browser-Cache, ausgewählte Anwendungs-Caches, Vorschaubilder | Ja, in freigegebenen Ordnern | Ja |
| Downloads und Papierkorb | Optional, standardmäßig aus | Optional, standardmäßig aus |
| 7 oder 14 Tage Aufbewahrung, GTK und CLI | Ja | Ja |
| Eigene JSON-Pfade | Nur innerhalb der Freigaben | Mit den Rechten des Benutzerkontos |
| Temporäre Systemordner, Paketcache, Journal, Absturzberichte | Nein | Ja, bei Bedarf mit PolicyKit |
| Automatische Zeitpläne | Nein | Ja, über systemd |

Unter **Aufbewahrung** speicherst du Auswahl und Fristen. Die Flatpak-Einstellungen liegen getrennt unter `~/.var/app/io.github.remaker9.DiskCleaner/config/disk-cleaner/`. Unter **Pfade & JSON** kannst du eine JSON-Datei auswählen. Eigene Pfade erweitern keine Zugriffsrechte.

```sh
flatpak run io.github.remaker9.DiskCleaner paths --json
flatpak run io.github.remaker9.DiskCleaner clean --dry-run --only firefox chrome
flatpak run io.github.remaker9.DiskCleaner config show
flatpak info --show-permissions io.github.remaker9.DiskCleaner
```

Das [Manifest](io.github.remaker9.DiskCleaner.json) gibt den Download-Ordner, den Papierkorb und einzelne Cache-Ordner zum Lesen und Schreiben frei. Die Freigaben gelten schon beim Start, auch wenn eine Kategorie abgewählt ist. Das Paket fordert weder pauschalen Home-Zugriff noch Netzwerkzugriff an. Die im Folgenden beschriebenen Systemfunktionen und Zeitpläne beziehen sich auf die native Ausgabe.

Disk Cleaner ist noch nicht bei Flathub gelistet. Diese [Einzeldatei](https://docs.flatpak.org/en/latest/single-file-bundles.html) wird über GitHub verteilt. Für Updates lade das neue Bundle herunter und verwende `flatpak install --user --or-update ./DATEINAME.flatpak` mit dessen Dateinamen. Entfernen mit `flatpak uninstall --user io.github.remaker9.DiskCleaner`.

## Natives DEB für Linux Mint, Ubuntu und Debian

Lade das [DEB-Paket](https://github.com/ReMaker9/disk-cleaner/releases/latest) herunter und öffne es mit der Paketverwaltung. Alternativ im Download-Ordner ausführen.

```sh
sudo apt install ./disk-cleaner_1.2.0_all.deb
disk-cleaner
```

Starte die Anwendung selbst ohne sudo. Der Menüeintrag heißt **Datenträgerbereinigung**. Das DEB enthält den Systemhelfer für geschützte Dateien und eine PolicyKit-Regel. Zum Entfernen erst die Automatik abschalten und anschließend `sudo apt remove disk-cleaner` ausführen. Die persönlichen Einstellungen verbleiben im Benutzerkonto.

## Start aus dem Quellcode

Vorausgesetzt werden Python 3.10 oder neuer und für die Oberfläche GTK ab 4.8, PyGObject, Cairo und die Cairo-Anbindung für PyGObject. Das CLI verwendet die Python-Standardbibliothek. Die Zeitsteuerung braucht systemd im Benutzerkonto.

```sh
git clone https://github.com/ReMaker9/disk-cleaner.git
cd disk-cleaner
mkdir -p locale/en/LC_MESSAGES
msgfmt --check po/en.po -o locale/en/LC_MESSAGES/disk-cleaner.mo
./disk-cleaner
```

Mit `./build-deb` entsteht unter Debian und Mint das Paket in `dist/`. Für die Benutzerdateien genügt der Start aus den Quellen. Für geschützte Systemdateien ist der installierte Helfer erforderlich. Bei der Auswahl eines geschützten Eintrags startet die Anwendung nach deiner Bestätigung [pkexec](https://polkit.pages.freedesktop.org/polkit/pkexec.1.html). Der Systemdialog fragt die Administratorfreigabe ab. Die Anwendung nimmt keine Passwörter entgegen.

### Flatpak selbst bauen

Beide Paketformate benötigen zum Bauen GNU gettext. Der lokale Flatpak-Build nutzt Flatpak, Python 3, desktop-file-utils, appstream und appstream-compose. Die reine Python-Anwendung benötigt für diesen Build nur die installierte GNOME-Laufzeit. Der Befehl für die Laufzeit setzt ein eingerichtetes Flathub-Repository voraus.

```sh
flatpak install flathub org.gnome.Platform//51
./build-flatpak
TEST_FLATPAK_BUNDLE="$PWD/dist/disk-cleaner_1.2.0_$(flatpak --default-arch).flatpak" /usr/bin/python3 -B -m unittest -v
```

Der zusätzliche Pakettest installiert das Bundle in einem temporären Verzeichnis und verwendet eigens erzeugte Testdaten. Für die zweisprachige Ausgabe verwende `./build-flatpak`. Das bestehende [lokale Manifest](io.github.remaker9.DiskCleaner.json) ist KI-unterstützt entstanden und für eine Flathub-Einreichung ungeeignet.

## Pfadbeispiele für Linux Mint und Ubuntu

Wähle die Vorlage nach der **Installationsart deiner Browser**. Auch unter Ubuntu kann Firefox als normales Paket installiert sein. Beide Vorlagen lassen Disk Cleaner den APT-Cache und die temporären Ordner automatisch ermitteln. Downloads und Papierkorb sind mit `null` deaktiviert.

Die folgenden Befehle laufen im geklonten Projektordner. Sie zeigen nur Pfade und eine Vorschau. Schließe die Browser vorher. Die native Ausgabe überspringt erkannte laufende Browser.

### Linux Mint mit Firefox und Google Chrome als native Pakete

Die [Mint-Vorlage](examples/linux-mint.json) verwendet `~/.cache/mozilla/firefox` und `~/.cache/google-chrome`. Bei einem abweichenden `XDG_CACHE_HOME` kannst du die beiden Browser-Schlüssel weglassen, damit die automatische Erkennung den konfigurierten Cache-Ordner verwendet.

```sh
./disk-cleaner paths --config examples/linux-mint.json --json
./disk-cleaner clean --config examples/linux-mint.json --dry-run --only firefox chrome packages
```

### Ubuntu mit Firefox und Chromium als Snaps

Die [Ubuntu-Vorlage](examples/ubuntu.json) verwendet `~/snap/firefox/common/.cache/mozilla/firefox` und `~/snap/chromium/common/.cache/chromium`.

```sh
./disk-cleaner paths --config examples/ubuntu.json --json
./disk-cleaner clean --config examples/ubuntu.json --dry-run --only firefox chromium packages
```

### Anpassung für Bots und andere Distributionen

1. **System erkennen.** Lies `./disk-cleaner paths --json` im Zielkonto aus. Prüfe `id`, `package_manager` und je Kategorie `paths.<kategorie>.directories[]`. Ein vorhandenes Verzeichnis hat `is_directory: true`. Das Feld `source` zeigt auch bereits gespeicherte Pfadvorgaben.
2. **Nur Abweichungen eintragen.** Verwende als Ausgangspunkt `{"version": 1, "paths": {}}`. Ein fehlender Schlüssel nutzt die automatische Erkennung. Ein eigener Eintrag ersetzt alle automatisch erkannten Pfade dieser Kategorie. Trage bei mehreren Installationen eine Liste ein. Verwende nur Cache-Ordner, keine Browserprofile. Das Format für [eigene Pfade](#eigene-pfade) unterscheidet sich vom JSON-Bericht.
3. **Vorschau prüfen.** Nutze `paths --config DATEI --json` und danach `clean --config DATEI --dry-run --only KATEGORIE`. Die Pfadvorlage allein begrenzt die Kategorieauswahl nicht. Ohne `--only` gilt die gespeicherte Auswahl. Bei unklaren Pfaden die Kategorie auslassen und die Vorschau zur Prüfung vorlegen.

## Was wird entfernt?

| Kategorie | Auswahl und Grenzen |
| --- | --- |
| Downloads | Standardmäßig aus. Nur reguläre, nicht versteckte Dateien direkt im Ordner, älter als 14 oder 7 Tage. Unterordner und bekannte Endungen laufender Downloads bleiben erhalten. |
| Temporäre Dateien | Eigene Dateien mit Endung `.tmp` oder `.temp` direkt im jeweiligen temporären Verzeichnis. |
| Browser | Bekannte Verzeichnisse für Web-, Grafik- und Code-Caches von Firefox, Chrome, Chromium, Brave, Edge, Vivaldi und Opera. Schließe die Browser vorher. Erkannte laufende Browser werden ausgelassen. |
| Anwendungs-Cache und Vorschaubilder | Ausgewählte Unterordner von Fontconfig, Mesa und pip sowie PNG-Vorschaubilder. |
| Paketcache | Alte Paketarchive. Bei APT nur komplette `.deb`-Dateien direkt unter `/var/cache/apt/archives` mit Prüfung der Archivsperre. |
| Systemprotokolle und Absturzberichte | Archivierte Journaldateien mit einem Alter über 30 Tagen sowie erkannte Absturzdateien. Nur bei der Analyse lesbare Verzeichnisse werden erfasst. |
| Papierkorb | Standardmäßig aus. Reguläre Dateien ohne Altersgrenze, einschließlich Dateien in Unterordnern. Leere Ordner können zurückbleiben. |

Für temporäre Dateien, Browser-, Anwendungs- und Paket-Caches, Vorschaubilder und Absturzberichte gilt die letzte Änderung vor mehr als 7 oder 14 Tagen. Downloads haben eine separate Frist. Die Einstellungen gelten beim nächsten Scan. Symbolische Links, mehrfach verlinkte Dateien und seit dem Scan veränderte Dateien werden übersprungen. Die Prüfung auf offene Dateien ist auf sichtbare Prozesse beschränkt.

**Prüfe eigene Pfade sorgfältig.** Verwende nur vertrauenswürdige JSON-Dateien. Ein als Papierkorb eingetragener Ordner wird ohne Altersgrenze berücksichtigt. Die Oberfläche zeigt bis zu 1.000 Dateinamen vor dem Löschen. Die vollständige Liste erhältst du in der CLI mit `clean --dry-run`.

## Regeln und Zeitplan der nativen Ausgabe

Unter **Regeln & Zeitplan** speichert **Übernehmen** die aktuell markierten Kategorien, beide Fristen und den Zeitplan. Änderungen der Häkchen allein gelten für den manuellen Lauf. Die Einstellungen liegen unter `$XDG_CONFIG_HOME/disk-cleaner/settings.json`, normalerweise in `~/.config/disk-cleaner/`.

[Regeln und Zeitplan](einstellungen.png) · [Pfade und JSON](pfade.png) · [Terminal](terminal.png)

Die Automatik ist anfangs ausgeschaltet. Du kannst einen täglichen Termin, mehrere Wochentage, einen wöchentlichen Termin oder einen Monatstag mit Uhrzeit wählen. Fehlt der gewählte Kalendertag, gilt der Monatsletzte. Der Benutzertimer `disk-cleaner.timer` läuft bei aktivem systemd-Benutzerdienst. Verpasste Läufe werden nicht nachgeholt. Bei geänderten Zielpfaden stoppt der automatische Lauf, bis du die Regeln erneut speicherst. Geschützte Systemdateien werden automatisch übersprungen.

## Kommandozeile

Im Quellordner steht vor dem Befehl `./`. Nach Installation des DEB genügt `disk-cleaner`.

```sh
disk-cleaner clean --dry-run
disk-cleaner clean --dry-run --only packages
disk-cleaner clean --only firefox chrome
disk-cleaner clean --config pfade.json --dry-run
disk-cleaner config show
disk-cleaner schedule status
```

Ohne `--only` verwendet `clean` die gespeicherte Auswahl. Für das Löschen musst du auf Deutsch `JA` oder auf Englisch `YES` eingeben. `--config` ersetzt die eigenen Pfadangaben für den Aufruf. Die JSON-Datei enthält nur die unten aufgeführten Pfadschlüssel.

## Pfade auslesen

```sh
disk-cleaner paths
disk-cleaner paths --config pfade.json
disk-cleaner paths --config pfade.json --json
```

Unter **Pfade & JSON** kannst du eine [JSON-Datei](pfade.json) laden, alle Pfade prüfen und die Werte dauerhaft übernehmen. **Automatisch** entfernt die eigenen Pfadangaben beim Speichern. Der JSON-Bericht von `paths --json` enthält zusätzlich die Herkunft und den Verzeichnisstatus.

### Automatische Erkennung

Die native CLI liest die Systemkennung aus [os-release](https://www.freedesktop.org/software/systemd/man/latest/os-release.html). Sie prüft zuerst `ID` und dann die verwandten Distributionen in `ID_LIKE`. Daraus wählt sie die üblichen Paketcache-Verzeichnisse. Eine abweichende Paketmanager-Konfiguration wird nicht eingelesen. In diesem Fall kannst du `packages` selbst setzen.

| Beispiele | Paketverwaltung | Geprüfte Standardpfade |
| --- | --- | --- |
| Debian, Ubuntu, Mint, Pop!_OS | APT | `/var/cache/apt/archives` |
| Fedora, RHEL, Rocky Linux, AlmaLinux | [DNF](https://dnf5.readthedocs.io/en/stable/misc/caching.7.html) | `/var/cache/libdnf5`, `/var/cache/dnf` |
| Arch Linux, Manjaro, EndeavourOS | [pacman](https://man.archlinux.org/man/core/pacman/pacman.conf.5.en) | `/var/cache/pacman/pkg` |
| openSUSE, SLES | [Zypper](https://manpages.opensuse.org/Leap-16.0/zypper/zypper.8.en.html) | `/var/cache/zypp/packages` |

Bei unbekannten Systemen bleibt die Liste der Paketpfade leer. Die Benutzerverzeichnisse werden unabhängig davon ermittelt. Die CLI berücksichtigt die [XDG-Verzeichnisse](https://specifications.freedesktop.org/basedir/latest/), die Einstellung `XDG_DOWNLOAD_DIR` in `user-dirs.dirs` und `TMPDIR`. Für Browser prüft sie typische Cache-Verzeichnisse einschließlich möglicher Flatpak-Pfade sowie Snap-Pfade für Firefox und Chromium. Abweichende Profile kannst du einzeln angeben.

### Eigene Pfade

```json
{
  "version": 1,
  "paths": {
    "downloads": "~/Transfer",
    "temp": ["~/Temp", "/var/tmp"]
  }
}
```

Die Datei ersetzt nur die aufgeführten Einträge für diesen Aufruf. Erlaubt sind ein absoluter Pfad, ein Pfad mit `~/`, eine Liste von Pfaden oder `null` zum Deaktivieren. Für `cache` gibt es höchstens einen Basispfad. Wurzelverzeichnis, gesamtes Home-Verzeichnis und Pfadteile mit `..` werden abgelehnt. Ein unbekannter oder doppelter Schlüssel führt zu einer Fehlermeldung.

| Schlüssel | Bedeutung |
| --- | --- |
| `downloads`, `temp`, `trash` | Downloads, temporäre Ordner, Dateien im Papierkorb |
| `cache`, `thumbnails` | Benutzer-Cache und Vorschaubilder |
| `packages`, `journal`, `crashes` | Paketcache, Systemjournal, Absturzberichte |
| `firefox`, `chrome`, `chromium`, `brave`, `edge`, `vivaldi`, `opera` | Cache-Verzeichnisse pro Browser |

`cache` legt auch die Basis für Vorschaubilder und reguläre Browser-Caches fest. Die separaten App-Pfade bleiben bei einem geänderten Basisordner erhalten. Mit `"cache": null` entfallen alle davon abgeleiteten Einträge einschließlich der App-Pfade. Ein expliziter Eintrag für den jeweiligen Browser oder `thumbnails` hat immer Vorrang.

## Kompatibilität und Tests

Disk Cleaner ist als [Flatpak](#flatpak) und DEB verfügbar. Beide prüfen auch typische Cache-Pfade von Browsern aus Flatpak und Snap. Ein eigenes Snap-Paket ist nicht enthalten.

Getestet auf Linux Mint 27 mit GTK 4.22 und als Flatpak für x86_64 mit GNOME 51. Die Pfaderkennung der übrigen Distributionen wird mit Testdaten geprüft. Die automatisierten Tests verwenden temporäre Dateien, simulierte Administratorfreigaben und systemd-analyze für die Kalenderregeln.

```sh
/usr/bin/python3 -B -m unittest -v
```

## Lizenz

**Code und Dokumentation** stehen unter der [MIT-Lizenz](LICENSE), soweit ReMaker9 daran Rechte einräumen kann. Das gilt auch für Tests, Konfigurationsbeispiele, Paketdateien und das [eigene App-Symbol](packaging/disk-cleaner.svg). Code, Paketierung, Dokumentation und die englische Übersetzung wurden in erheblichem Umfang mit generativer KI erstellt.

Du darfst diese Bestandteile ändern, weitergeben und kommerziell nutzen. Behalte bei Kopien oder wesentlichen Teilen den Urheberrechts- und den Lizenzvermerk bei. Am einfachsten gibst du die Datei [LICENSE](LICENSE) mit. Im DEB ab Version 1.0.1 findest du den vollständigen Text unter `/usr/share/doc/disk-cleaner/copyright`. Im Flatpak liegt er unter `/app/share/licenses/io.github.remaker9.DiskCleaner/LICENSE`.

**Alle Screenshots sind von MIT ausgenommen.** ReMaker9 erteilt für eigene Bildanteile keine zusätzliche Lizenz. Wenn du nur die MIT-lizenzierten Projektdateien übernehmen möchtest, lass `vorschau.png`, `einstellungen.png`, `pfade.png`, `terminal.png` und den Ordner `docs/screenshots/` weg.

| Abgebildete Symbole | Urheberhinweis | Lizenz der Symbole |
| --- | --- | --- |
| [Mint-Y](https://github.com/linuxmint/mint-y-icons/blob/master/debian/copyright), u. a. Browser und Ordner | © 2015 Sam Hewitt und Alexey Varfolomeev | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/legalcode.de) |
| [Adwaita](https://github.com/GNOME/adwaita-icon-theme/tree/50.0), u. a. Festplatte und Webbrowser | © 2002–2014 [GNOME Project](https://www.gnome.org/) | [CC BY-SA 3.0 US](https://creativecommons.org/licenses/by-sa/3.0/us/legalcode.en) |
| Adwaita, Pfeil `pan-down-symbolic` | [GNOME Project](https://www.gnome.org/), laut Paketvermerk möglicherweise Jakub Steiner | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/legalcode.de) |

GTK hat die Symbole für die Anzeige skaliert und teilweise eingefärbt. Die [Bildnachweise](THIRD_PARTY.md#bildschirmaufnahmen) erläutern die Quellen und Bedingungen für die Weiterverwendung. Die Lizenzen der Symbole gelten nicht pauschal für die gesamten Screenshots.

Das DEB enthält weder die Screenshots noch die Symbolthemen. Es nutzt die [Systemkomponenten](THIRD_PARTY.md#externe-systemkomponenten) der Linux-Installation. Für diese gelten die jeweiligen Lizenzen. Rechte an [fremden Marken](THIRD_PARTY.md#namen-und-marken) sind von MIT ausgenommen.
