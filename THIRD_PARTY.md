# Lizenzen und Quellen von Disk Cleaner

## Umfang der Projektlizenz

ReMaker9 veröffentlicht den eigenen Quellcode, die Tests, die Konfigurationsbeispiele, die Paketdateien, das selbst erstellte App-Symbol (`packaging/disk-cleaner.svg`) und die Textdokumentation unter der [MIT-Lizenz](https://github.com/ReMaker9/disk-cleaner/blob/main/LICENSE), soweit ReMaker9 daran Rechte einräumen kann. Die Lizenz umfasst keine Rechte Dritter. Teile des Projekts wurden mit generativer KI erstellt.

Im DEB ab Version 1.0.1 liegt der vollständige MIT-Text in `/usr/share/doc/disk-cleaner/copyright`. Die vorliegenden Hinweise stehen dort in `THIRD_PARTY.md`.

Im Flatpak befinden sich der MIT-Text unter `/app/share/licenses/io.github.remaker9.DiskCleaner/LICENSE` und diese Hinweise unter `/app/share/doc/io.github.remaker9.DiskCleaner/THIRD_PARTY.md`. Die [GNOME-Laufzeit](https://docs.flatpak.org/en/latest/available-runtimes.html) wird separat installiert. Sie stellt Python, GTK, GLib, PyGObject, Cairo und Pycairo bereit. Für diese Komponenten gelten deren eigene Lizenzen. Das Bundle enthält keine Screenshots, Systemhelfer, PolicyKit-Regeln oder Kopien dieser Bibliotheken.

## Bildschirmaufnahmen

Die vier Dateien `vorschau.png`, `einstellungen.png`, `pfade.png` und `terminal.png` sowie alle PNG-Dateien unter `docs/screenshots/` sind von der MIT-Lizenz ausgenommen. ReMaker9 vergibt für die eigenen Anteile an diesen Aufnahmen keine zusätzliche Lizenz. Bestehende Rechte an einzelnen Bildbestandteilen und gesetzliche Nutzungsbefugnisse bleiben unberührt.

Die vier deutschen Aufnahmen im Hauptverzeichnis zeigen die GTK-Oberfläche unter Linux Mint mit dem Symbolthema Mint-Y 1.9.9 und dessen Rückgriff auf Adwaita 50.0. GTK hat die Symbole für die Anzeige skaliert und symbolische Grafiken teilweise in den Farben der Oberfläche dargestellt. Die Aufnahmen zeigen die Grafiken im Kontext der Anwendung. Die Originaldateien der Symbolthemen sind weder im Repository noch im DEB enthalten. Die Aufnahmen gehören zum Quellarchiv. Das DEB verwendet zur Laufzeit das installierte Symbolthema und liefert das eigene App-Symbol separat mit.

Die acht deutschen und englischen [Flatpak-Aufnahmen](https://github.com/ReMaker9/disk-cleaner/tree/main/docs/screenshots) zeigen die laufende Anwendung mit isolierten Testdateien unter Linux. Die Symbole stammen aus [Adwaita 51.0](https://download.gnome.org/sources/adwaita-icon-theme/51/) der GNOME-Laufzeit. Die Zuordnung lautet [GNOME Project](https://www.gnome.org/), [CC BY-SA 3.0 US](https://creativecommons.org/licenses/by-sa/3.0/us/legalcode.en) gemäß der Datei `/usr/share/licenses/adwaita-icon-theme/COPYING` der Laufzeit. Den gesonderten Hinweis zum Pfeilsymbol siehe unten. GTK skaliert und färbt die Symbole. Die Browserinitialen stammen aus dem Programm. Die Screenshots wurden nach der Aufnahme nicht bearbeitet.

| Sichtbare Bestandteile | Quelle und Urheberhinweise | Lizenz der ursprünglichen Symbole |
| --- | --- | --- |
| Mint-Y, unter anderem farbige Browser-, Ordner- und Anwendungssymbole | [Linux Mint, Mint-Y](https://github.com/linuxmint/mint-y-icons) · Copyright 2015 Sam Hewitt und Alexey Varfolomeev. Der [Paketvermerk](https://github.com/linuxmint/mint-y-icons/blob/master/debian/copyright) nennt die Bilddateien unter `usr/share/icons/*` gesondert. | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/legalcode.de) |
| Adwaita, unter anderem `drive-harddisk-symbolic` und `web-browser-symbolic` | © 2002–2014 [GNOME Project](https://www.gnome.org/) · [Adwaita Icon Theme 50.0](https://github.com/GNOME/adwaita-icon-theme/tree/50.0). Die [Lizenzangabe des Projekts](https://raw.githubusercontent.com/GNOME/adwaita-icon-theme/50.0/COPYING) nennt LGPLv3 oder CC BY-SA 3.0 US. Hier wird die CC-Option ausgewiesen. | [CC BY-SA 3.0 US](https://creativecommons.org/licenses/by-sa/3.0/us/legalcode.en) |
| Adwaita, Pfeil `pan-down-symbolic` | [GNOME Project](https://www.gnome.org/). Das Paket `adwaita-icon-theme` 50.0-1 führt den Pfeil gesondert auf und nennt Jakub Steiner als möglichen Urheber. | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/legalcode.de) |

Wer diese Symbole weiterverwendet, sollte die jeweils geltenden Bedingungen für Namensnennung, Quellenverweis, Kennzeichnung von Änderungen und Weitergabe von Bearbeitungen beachten. Die Lizenzangaben zu einzelnen Symbolen gewähren keine pauschale Lizenz für die vollständigen Bildschirmaufnahmen.

Der Schriftstil verwendet installierte Systemschriften, darunter [Ubuntu](https://canonical.com/legal/font-licence) von Canonical, [Noto Sans](https://github.com/notofonts/latin-greek-cyrillic) als Ausweichschrift und die lokal konfigurierte Monospace-Schrift. Schriftdateien sind nicht enthalten.

## Externe Systemkomponenten

Disk Cleaner verwendet die folgenden Komponenten aus der Linux-Installation. Das DEB enthält keine Kopien dieser Bibliotheken oder Systemprogramme. Die Übersicht nennt die wesentlichen Lizenzen der geprüften Pakete unter Linux Mint 27. Einzelne Dateien können abweichende Bedingungen haben. Die vollständigen Paketvermerke stehen unter `/usr/share/doc/<Paketname>/copyright`.

| Komponente | Verwendung | Lizenzhinweise und Paketnamen |
| --- | --- | --- |
| [Python 3](https://docs.python.org/3/license.html) | Interpreter und Standardbibliothek | PSF License Version 2 und die dort genannten historischen und komponentenspezifischen Hinweise · `python3` |
| [GTK 4 und GDK](https://github.com/GNOME/gtk/blob/main/COPYING), [GLib und GIO](https://github.com/GNOME/glib/blob/main/COPYING) | Oberfläche und Ereignisverarbeitung | GNU LGPL, je nach Komponente 2.0 oder 2.1 und spätere Versionen, weitere Einzelhinweise in `libgtk-4-1`, `gir1.2-gtk-4.0`, `libglib2.0-0t64` |
| [PyGObject](https://pygobject.gnome.org/) | Python-Anbindung für GTK und Cairo | LGPL-2.1-or-later · `python3-gi`, `python3-gi-cairo` |
| [Cairo](https://www.cairographics.org/) und [Pycairo](https://pycairo.readthedocs.io/en/latest/) | Speicherdiagramm | LGPL-2.1-only oder MPL-1.1 · `libcairo2`, `python3-cairo` |
| [polkit](https://github.com/polkit-org/polkit) | Administratorfreigabe über `pkexec` | LGPL-2.0-or-later und Expat für Paketbestandteile · `pkexec`, `polkitd` |
| [systemd](https://github.com/systemd/systemd) | Benutzertimer über `systemctl`, Prüfung mit `systemd-analyze` | Überwiegend LGPL-2.1-or-later, weitere Einzelhinweise im Paket `systemd` |

## Namen und Marken

Die Namen und Zeichen der Distributionen, Browser und Projekte dienen der Zuordnung der unterstützten Programme und Verzeichnisse. Disk Cleaner ist ein unabhängiges Projekt. Die Nennung bedeutet keine offizielle Unterstützung durch die jeweiligen Anbieter. Die Projektlizenz räumt keine Rechte an fremden Marken ein.
