# Disk Cleaner for Linux

[Deutsch](README.md) · [Download 1.2.0](https://github.com/ReMaker9/disk-cleaner/releases/tag/v1.2.0) · [License](LICENSE) · [Third-party credits](THIRD_PARTY.md)

Disk Cleaner shows how much space you could reclaim from browser caches, thumbnails, old downloads and other files. Check the categories, review the file list and confirm before deleting anything. **Deletion is permanent.** An explicitly enabled native schedule runs without confirmation.

![Disk Cleaner showing the results of a scan](docs/screenshots/overview.png)

[Retention settings](docs/screenshots/retention.png) · [Detected paths](docs/screenshots/paths.png) · [Command line](docs/screenshots/terminal.png)

## Choose a package

| Feature | Standalone Flatpak | Native DEB |
| --- | --- | --- |
| Browser caches, thumbnails and selected app caches | Allowed folders only | Yes |
| Downloads and trash | Off by default | Off by default |
| GTK 4 interface, CLI, JSON configuration | Yes | Yes |
| Package archives, system temporary folders, journals and crash reports | Unavailable | Yes, with administrator approval when required |
| Scheduled cleanup | Unavailable | User systemd timer |

The standalone Flatpak is distributed via GitHub. Disk Cleaner has not been accepted into Flathub. Version 1.2.0 adds English to the desktop interface and command line. Version 1.1.0 uses German. Check the version before installing.

### Flatpak

Download the [x86_64 bundle](https://github.com/ReMaker9/disk-cleaner/releases/download/v1.2.0/disk-cleaner_1.2.0_x86_64.flatpak) and run these commands in the directory containing the file. The GNOME 51 runtime is installed separately if required.

```sh
flatpak install --user --or-update ./disk-cleaner_1.2.0_x86_64.flatpak
flatpak run --env=LANGUAGE=en io.github.remaker9.DiskCleaner
flatpak run --env=LANGUAGE=en io.github.remaker9.DiskCleaner clean --dry-run
flatpak info --show-permissions io.github.remaker9.DiskCleaner
```

**Close affected applications and browsers first.** Flatpak cannot reliably tell which files are open outside its sandbox. The application has read/write access to the Downloads folder, trash and specific cache directories, even if a category is unchecked. It does not request network access or unrestricted access to your home directory. Custom paths do not grant any additional access.

The app follows the system language. Use `--env=LANGUAGE=de` for German. Use `flatpak uninstall --user io.github.remaker9.DiskCleaner` to remove the standalone app.

### Linux Mint, Ubuntu and Debian

```sh
sudo apt install ./disk-cleaner_1.2.0_all.deb
LANGUAGE=en disk-cleaner
```

Run Disk Cleaner as a regular user. The native package includes a privileged helper for protected files. PolicyKit handles authorization after you confirm your selection. Disk Cleaner never asks you to enter a password in its own window. To uninstall, disable the schedule first and then run `sudo apt remove disk-cleaner`.

## Review files and set retention

1. Scan and check the categories. The total is based on logical file sizes. The space actually reclaimed can vary.
2. Open **Retention** in Flatpak or **Rules & schedule** in the native version. Choose 7 or 14 days separately for downloads and caches. File age uses the last modification time. **Apply** also saves your selection for the CLI.
3. Choose **Review selection**. The window shows up to 1,000 entries. Use `clean --dry-run` for the full list. Confirm only after checking the paths.

Only completed, non-hidden files directly in Downloads are considered. Files in subfolders, recognized partial downloads, links and files changed since the scan are skipped. The trash has **no age limit**. Empty trash folders may remain. Browser cleanup targets known cache subdirectories in Chrome, Firefox, Chromium, Brave, Edge, Vivaldi and Opera. Selected app caches include fontconfig, Mesa and pip.

The native version also checks selected package archives, temporary files ending in `.tmp` or `.temp`, crash reports and archived journals older than 30 days. It skips browsers it detects running. Detection of open files is limited to visible processes.

## Command line

The examples use the native package. For Flatpak, replace `disk-cleaner` with `flatpak run --env=LANGUAGE=en io.github.remaker9.DiskCleaner` and use only accessible files. The confirmation word is **YES** in English and **JA** in German.

```sh
export LANGUAGE=en
disk-cleaner paths --json
disk-cleaner config show
disk-cleaner clean --dry-run
disk-cleaner clean --dry-run --only downloads firefox
disk-cleaner clean --only firefox chrome
```

## Custom paths

Use **Paths & JSON** to inspect folders or load a trusted JSON configuration. A CLI `--config` file only applies to that invocation. Do not feed the output of `paths --json` back as a configuration file.

```json
{
  "version": 1,
  "paths": {
    "firefox": "~/.cache/mozilla/firefox",
    "downloads": null,
    "trash": null
  }
}
```

Each entry replaces all detected locations for its category. Omit a key for automatic detection, supply an absolute path or a path starting with `~/`, or use `null` to disable a category. Lists are allowed except for the single cache root. Never point a trash rule at a folder you want to keep. Avoid full browser profiles. The root directory, your home directory itself, duplicate keys and parent traversal are rejected.

| Keys | Purpose |
| --- | --- |
| `downloads`, `trash`, `cache`, `thumbnails` | User folders and cache root |
| `chrome`, `firefox`, `chromium`, `brave`, `edge`, `vivaldi`, `opera` | Browser cache folders |
| `temp`, `packages`, `journal`, `crashes` | Native package only |

The cleaner reads the distribution ID and related IDs from os-release. It recognizes APT, DNF, pacman and Zypper families. Unknown distributions still get user paths. Browser paths include common native, Flatpak and Snap locations. Setting `cache` to `null` disables derived paths unless overridden individually.

Use the [Mint example](examples/linux-mint.json) for native Firefox and Chrome or the [Ubuntu example](examples/ubuntu.json) for Firefox and Chromium installed as snaps. Choose according to the browser installation method.

```sh
disk-cleaner paths --config examples/linux-mint.json --json
disk-cleaner clean --config examples/ubuntu.json --dry-run --only firefox chromium
```

## Native scheduling

Select daily, specific weekdays, weekly or monthly. A missing day of the month falls back to the last day. The user timer runs while the user service is available. Missed runs are not replayed. Automatic runs skip protected files and stop when target paths change. Check with `disk-cleaner schedule status`.

The native settings file defaults to `~/.config/disk-cleaner/settings.json`. The standalone Flatpak keeps its own settings in `~/.var/app/io.github.remaker9.DiskCleaner/config/disk-cleaner/settings.json`.

## Build and test

Use Python 3.10 or later, GTK 4.8 or later, PyGObject, Pycairo, the GI Cairo bindings and GNU gettext. The Flatpak build also uses Flatpak, GNOME Platform 51, desktop-file-utils, appstream and appstream-compose. Run from the project directory.

```sh
mkdir -p locale/en/LC_MESSAGES
msgfmt --check po/en.po -o locale/en/LC_MESSAGES/disk-cleaner.mo
LANGUAGE=en ./disk-cleaner
./build-deb
./build-flatpak
TEST_FLATPAK_BUNDLE="$PWD/dist/disk-cleaner_1.2.0_$(flatpak --default-arch).flatpak" /usr/bin/python3 -B -m unittest -v
```

The optional bundle test uses a temporary installation and generated files. The build scripts compile the English catalogue automatically.

## Rights and provenance

The [MIT license](LICENSE) applies to project code, examples, the application icon and written documentation to the extent that ReMaker9 can grant these rights. Preserve the copyright and permission notice when redistributing copies or substantial portions. **Screenshots are excluded.** No additional license is granted for ReMaker9’s image contributions. The English screenshots show [GNOME Project](https://www.gnome.org/) Adwaita icons. See [credits and third-party licenses](THIRD_PARTY.md) for icon-specific terms, including CC BY-SA 3.0 US and 4.0. Third-party trademarks remain with their respective owners.

Generative AI was used extensively for the application, packaging, documentation and English translation. The standalone build and machine-generated translations are not a Flathub submission.
