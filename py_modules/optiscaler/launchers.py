"""Resolution of non-Steam launcher shortcuts to the games they launch.

NonSteamLaunchers adds every store launcher — Epic, Battle.net, Ubisoft, EA,
Amazon, GOG — to Steam as a shortcut whose target is the *launcher's* own
executable inside that launcher's Proton prefix, with the game selected by a
URL argument in the launch options (``com.epicgames.launcher://apps/<AppName>``
for Epic, ``uplay://launch/<id>`` for Ubisoft). Managing OptiScaler in the
launcher's own folder hooks the launcher's UI — harmless at best and an
assertion dialog at worst — while the game, which lives elsewhere in the same
prefix, gets nothing.

This module resolves such a shortcut to a folder that actually holds games:

* Epic is exact. The launcher keeps a JSON manifest per installed game under
  ``<prefix>/pfx/drive_c/ProgramData/Epic/EpicGamesLauncher/Data/Manifests``,
  and the AppName in the launch options identifies the entry.
* Ubisoft names the game by an install id. The launcher records every install
  in the prefix's registry (``system.reg``) under
  ``...\\Ubisoft\\Launcher\\Installs\\<id>\\InstallDir``; the id in
  ``uplay://launch/<id>`` matches that entry exactly. ``settings.json`` and
  the ``Ubisoft Game Launcher/games`` folder are consulted when the registry
  has nothing.
* EA, Battle.net, Amazon and GOG are matched the same way, by the store's own
  record: EA's registry/``Origin Games`` and ``ProgramData/EA Desktop``,
  Battle.net's ``Battle.net.config`` Games/InstallPath entries and registry,
  GOG's ``GOG.com\\Games\\<id>`` registry keys, ``goggame-*.info`` files and the
  executable path its Galaxy shortcut names, and Amazon's library folder and
  ``GameInstallInfo.sqlite`` (which records the ASIN and the real install
  directory, whatever drive it is on). When the id or name does not match, the
  folder is chosen only if the dedicated games root holds exactly one game.
* Heroic Launcher is native Linux (Flatpak, AppImage or distro package). Its
  shortcuts run a wrapper or ``heroic://`` URI, and the app id names a
  ``GamesConfig/<appid>.json`` whose ``installPath`` is the game folder; the
  per-store ``installed.json`` files are read too, because GamesConfig is only
  written once a game has been configured.
* Xodus Nexus — renamed **Nexus Launcher** in 0.5 and rewritten as a native
  Rust/Slint app in 0.6 — is a native Linux AppImage. Its Steam shortcuts are
  ``/bin/sh`` wrappers around a script the launcher generates
  (``<profile>/shortcuts/launch-game <id>``), and ``launcher-state.json``
  names the game folder. The native launcher's profile lives under
  ``~/.local/share/nexus/profile`` (the Electron one used
  ``~/.config/xodus-nexus``), and games can sit in several libraries. A
  direct ``--launch-game`` shortcut may name a custom ``--profile`` or
  ``--nexus-profile``, whose state file is read instead of the default one's.

Windows paths are mapped through the prefix's own ``dosdevices`` links, not
always through ``drive_c``: a game installed on the SD card is
``Z:\\run\\media\\...`` in the store's records, and that is the folder Wine
actually runs it from.

The one rule that matters here: a launcher's own folder, ``Program Files``,
``drive_c`` or ``ProgramData`` is never an answer. Failures are silent on
purpose and resolve to ``None``, so the UI can ask the user for the folder
rather than writing OptiScaler into a shared directory.
"""

import json
import os
import re
import shlex
import tempfile
from pathlib import Path
from urllib.parse import quote, unquote

# The executables that mean "the target is a launcher, not the game". Every
# spelling a store has shipped belongs here: a shortcut points at whichever one
# its installer left behind, and ``upc.exe`` (the executable Ubisoft Connect
# actually runs) was the one that made Star Wars Outlaws resolve to a folder in
# ``Program Files``.
LAUNCHER_EXES = {
    "epicgameslauncher.exe": "epic",
    "epicgamesupdater.exe": "epic",
    "epicwebhelper.exe": "epic",
    "battle.net.exe": "battlenet",
    "battle.net launcher.exe": "battlenet",
    "agent.exe": "battlenet",
    "blizzardbrowser.exe": "battlenet",
    "ubisoftconnect.exe": "ubisoft",
    "ubisoftconnectinstaller.exe": "ubisoft",
    "ubisoftconnectwebcore.exe": "ubisoft",
    "ubisoftgamelauncher.exe": "ubisoft",
    "ubisoftgamelauncher64.exe": "ubisoft",
    "uplay.exe": "ubisoft",
    "uplaywebcore.exe": "ubisoft",
    "upc.exe": "ubisoft",
    "eadesktop.exe": "ea",
    "eabackgroundservice.exe": "ea",
    "ealauncher.exe": "ea",
    # NonSteamLaunchers launches every EA game through the helper inside the
    # EA Desktop folder, not through EADesktop.exe itself.
    "ealaunchhelper.exe": "ea",
    "origin.exe": "ea",
    "originclient.exe": "ea",
    "amazon games.exe": "amazon",
    "amazon games launcher.exe": "amazon",
    "galaxy.exe": "gog",
    "galaxyclient.exe": "gog",
    "goggalaxy.exe": "gog",
}

# The URL schemes the launchers use to say which game to start. A scheme that
# is not in this table is not evidence of a launcher: the old fallback mapped
# everything it did not recognise onto ``generic``, which then scanned the
# launcher's prefix and could land in ``Program Files``.
LAUNCHER_URIS = (
    ("com.epicgames.launcher://", "epic"),
    ("uplay://", "ubisoft"),
    ("origin2://", "ea"),
    ("origin://", "ea"),
    ("bnet://", "battlenet"),
    ("amazon-games://", "amazon"),
    ("gog://", "gog"),
    ("heroic://", "heroic"),
)
LAUNCHER_URI_PREFIXES = tuple(prefix for prefix, _ in LAUNCHER_URIS)

# Xodus Nexus / Nexus Launcher: a native Linux launcher, so its shortcut is
# /bin/sh running a script it generated, with the game named by an id. The
# Electron launcher (through 0.5.1) used a 16-hex id; the native Rust/Slint
# launcher (0.6+) uses the store id plus a digest, e.g.
# ``9NK8947Z28XL-decb5a6e0b2b8a7a5f59f74fd0d4e2ed``.
XODUS_SHORTCUT = re.compile(r"([^\s'\"]*shortcuts/launch-(game|nexus))")
XODUS_DIRECT = re.compile(r"--launch-game(?:=|\s+)['\"]?([^\s'\"]+)")
XODUS_PROFILE = re.compile(r"--(?:nexus-)?profile(?:=|\s+)['\"]?([^'\"\s]+)")
XODUS_LEGACY_GAME_ID = re.compile(r"\b([0-9a-f]{16})\b")
XODUS_STATE = "launcher-state.json"
# The Electron profile (kept for launcher-state import and old shortcuts).
XODUS_DEFAULT_PROFILE = Path(".config") / "xodus-nexus"
# The native launcher keeps its own profile under the XDG data directory:
# ``<data>/nexus/profile`` in 0.6.1+, ``<data>/nexus/rust-profiles/default/service``
# in the first native AppImage builds.
NEXUS_DATA_PROFILE = Path("nexus") / "profile"
NEXUS_INITIAL_PROFILE = Path("nexus") / "rust-profiles" / "default" / "service"
# Any token a launch script can name a game by. Both launchers validate their
# ids as alphanumerics and dashes, so this only has to keep flags and shell
# placeholders out -- the caller checks that it is the token after the script.
XODUS_GAME_ID_FORMAT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{2,63}$")

# Nexus Launcher sets its own ``dxgi`` override (native) so the dxgi.dll in a
# game's folder is what loads, whichever proxy the wiki recommends. dxgi.dll
# is therefore the one filename a Nexus game can load OptiScaler from.
NEXUS_REQUIRED_PROXY = "dxgi.dll"

# Where each launcher's prefix keeps installed games, relative to drive_c.
# Only dedicated games roots are listed. ``Program Files``, ``drive_c`` and the
# launcher's own folder are deliberately absent: they are shared directories,
# and scanning one is how ``iexplore.exe`` became a "game" on a real Deck.
LAUNCHER_GAME_ROOTS = {
    "epic": ["Program Files/Epic Games", "Program Files (x86)/Epic Games"],
    "battlenet": [],
    "ubisoft": ["Program Files (x86)/Ubisoft/Ubisoft Game Launcher/games",
                "Program Files/Ubisoft/Ubisoft Game Launcher/games"],
    "ea": ["Program Files/EA Games", "Program Files (x86)/EA Games",
           "Program Files (x86)/Origin Games", "Program Files/Origin Games",
           "Program Files/Electronic Arts", "Program Files (x86)/Electronic Arts"],
    "amazon": ["Program Files/Amazon Games/Library",
               "Program Files (x86)/Amazon Games/Library"],
    "gog": ["Program Files (x86)/GOG Galaxy/Games",
            "Program Files/GOG Galaxy/Games",
            "Program Files (x86)/GOG.com/Games",
            "Program Files/GOG.com/Games",
            "GOG Games", "Program Files/GOG Games"],
}

EPIC_MANIFESTS = "ProgramData/Epic/EpicGamesLauncher/Data/Manifests"
BATTLE_NET_CONFIGS = (
    "ProgramData/Battle.net/Battle.net.config",
)
EA_DESKTOP_DATA = ("ProgramData/EA Desktop", "ProgramData/Origin")

# Windows folders that are never themselves a game install. A game may live
# *inside* Program Files (``Program Files/Epic Games/Alan Wake``) but the folder
# called ``Program Files`` is a container, not a target.
SHARED_DIR_NAMES = {
    "program files", "program files (x86)", "programdata", "drive_c",
    "windows", "windows nt", "system32", "syswow64", "winsxs",
    "common files", "internet explorer", "users", "user", "public",
    "ubisoft", "ubisoft game launcher", "ubisoft connect",
    "games", "library",
    "epic games", "epic games launcher", "origin games", "ea games",
    "electronic arts", "ea desktop", "gog games", "gog galaxy",
    "amazon games", "battle.net", "blizzard entertainment",
}

# Names that are never a game's renderer, wherever they turn up.
NON_GAME_EXES = {
    "iexplore.exe", "explorer.exe", "rundll32.exe", "cmd.exe", "regsvr32.exe",
    "msiexec.exe", "notepad.exe", "control.exe", "wscript.exe", "cscript.exe",
    "taskmgr.exe", "dllhost.exe", "svchost.exe", "conhost.exe",
    "winlogon.exe", "userinit.exe", "smss.exe", "wininit.exe",
    "upc.exe", "ubisoftconnect.exe", "ubisoftgamelauncher.exe",
    "ubisoftgamelauncher64.exe", "ubisoftconnectwebcore.exe",
    "uplay.exe", "uplaywebcore.exe",
    "eadesktop.exe", "eabackgroundservice.exe", "ealauncher.exe",
    "ealaunchhelper.exe", "eaconnect_microsoft.exe", "eaupdater.exe",
    "igoproxy.exe", "igoproxy64.exe", "originclientservice.exe",
    "origin.exe", "originclient.exe", "battle.net.exe",
    "battle.net launcher.exe", "agent.exe", "blizzardbrowser.exe",
    "epicgameslauncher.exe", "epicgamesupdater.exe", "epicwebhelper.exe",
    "amazon games.exe", "amazon games launcher.exe",
    "galaxy.exe", "galaxyclient.exe", "goggalaxy.exe",
    "dosbox.exe", "dosbox-x.exe", "dosbox-staging.exe",
    "steam.exe", "steamwebhelper.exe", "gameoverlayui.exe",
    "unins000.exe", "unins001.exe",
}

# The id a store URL names, by scheme.
UBISOFT_LAUNCH_URI = re.compile(r"uplay://launch/([^/?'\"&\s]+)", re.I)
EPIC_APP_URI = re.compile(r"com\.epicgames\.launcher://apps/([^?'\"&\s]+)")
EA_OFFER_URI = re.compile(r"(?:origin2?://[^\s'\"]*?(?:offerIds?|gameId|contentId)=|"
                          r"origin://launch/)([^&?'\"\s]+)", re.I)
BNET_PRODUCT_URI = re.compile(r"bnet://(?:launch|game)/([^/?'\"&\s]+)", re.I)
BNET_EXEC = re.compile(r"--exec\s*=\s*[\"']?launch\s+([A-Za-z0-9_]+)", re.I)
# NonSteamLaunchers writes ``amazon-games://play/<asin>``; the query form is
# what other tools use. Both name the same product-asin the launcher's SQLite
# library records.
AMAZON_ID_URI = re.compile(
    r"amazon-games://(?:(?:[^\s'\"]*?(?:gameId|productId|appId|id)=)"
    r"|(?:(?:play|library|games)/))([^&?'\"\s/]+)", re.I)
GOG_ID_URI = re.compile(r"gog://(?:launch/|game/)?([0-9]+)", re.I)
# GOG Galaxy's own shortcuts (and NonSteamLaunchers' copies of them) name the
# game with ``/gameId=`` and, more usefully, spell the executable's Windows
# path outright.
GOG_GAME_ID_OPT = re.compile(r"(?:^|[\s/])gameId\s*=\s*(\d+)", re.I)
GOG_PATH_OPT = re.compile(r"(?:^|\s)/path\s*=\s*\"([^\"]+)\"", re.I)
HEROIC_APP_URI = re.compile(r"heroic://[^\s'\"]*?(?:appName|app_name|appid|appId|id)=([^&?'\"\s]+)", re.I)
HEROIC_APP_ENV = re.compile(r"HEROIC_APP_NAME\s*=\s*[\"']?([^\"'\s]+)")
HEROIC_LAUNCH = re.compile(r"(?:--launch|--game)\s+[\"']?([^\"'\s]+)", re.I)


def _prefix_root(path):
    """The pfx directory a path sits inside, or None."""
    if not path:
        return None
    try:
        parts = Path(path).resolve().parts
    except OSError:
        return None
    for i in range(len(parts) - 2):
        if parts[i] == "compatdata" and parts[i + 2] == "pfx":
            root = Path(*parts[:i + 3])
            if root.is_dir():
                return root
    return None


def _prefix_drive_c(path):
    """The drive_c of the Proton prefix a path sits inside, or None."""
    root = _prefix_root(path)
    if root is None:
        return None
    drive_c = root / "drive_c"
    return drive_c if drive_c.is_dir() else None


def _drive_root(drive, drive_c):
    """The filesystem root behind a Windows drive letter inside a prefix.

    ``C:`` is ``drive_c``; every other letter is whatever the prefix's
    ``dosdevices`` says it is -- usually a Wine ``d: -> ../drive_d`` link, or
    ``z: -> /`` for the Linux filesystem. Reading the prefix's own mapping is
    the only way a game installed on an SD card (``Z:\\run\\media\\...``) or a
    second drive resolves to the folder Wine actually runs it from. Guessing
    ``drive_c`` for every letter is what made those paths look absent.
    """
    drive = drive.lower()
    if drive == "c":
        return drive_c
    link = drive_c.parent / "dosdevices" / f"{drive}:"
    try:
        if link.exists():
            resolved = link.resolve()
            return resolved if resolved.is_dir() else None
    except OSError:
        return None
    # Wine's Z: is the Unix root by convention even when a prefix was written
    # without the link; every other letter needs its own mapping.
    if drive == "z":
        return Path("/")
    return None


def _windows_path(location, drive_c):
    """``C:\\Program Files\\X`` mapped into the prefix's own drive."""
    text = (location or "").replace("\\", "/").strip().strip('"')
    # Registry/manifest paths occasionally carry the Win32 extended prefix.
    text = re.sub(r"^//\?/", "", text)
    parts = [p for p in text.split("/") if p]
    root = drive_c
    if parts and len(parts[0]) == 2 and parts[0][1] == ":":
        root = _drive_root(parts[0][0], drive_c)
        parts = parts[1:]
        if root is None:
            return None
    if not parts:
        return None
    return root.joinpath(*parts)


def _unescape_registry(text):
    """Undo the backslash doubling in Wine's registry text."""
    return text.replace("\\\\", "\\").replace('\\"', '"')


def _registry_sections(path):
    """[(section, {value name: value})] from a Wine ``system.reg``.

    The file is Wine's own textual registry: section headers in brackets and
    ``"name"="value"`` pairs below them. Only the values this module needs are
    kept, because the file is tens of kilobytes and read on a shortcut lookup.
    """
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    sections = []
    current = None
    values = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(";"):
            continue
        if line.startswith("["):
            # Wine writes the section's last-write time after the bracket:
            # "[Software\\...\\1234] 1770000000".
            end = line.find("]")
            if end > 0:
                if current is not None:
                    sections.append((current, values))
                current = _unescape_registry(line[1:end])
                values = {}
            continue
        if current is None or not line.startswith('"') or "=" not in line:
            continue
        name, _, value = line.partition("=")
        name = _unescape_registry(name.strip().strip('"'))
        value = value.strip()
        if len(value) >= 2 and value[0] == '"' and value[-1] == '"':
            value = _unescape_registry(value[1:-1])
        values[name] = value
    if current is not None:
        sections.append((current, values))
    return sections


def _install_path_from_values(values, keys):
    for key in keys:
        for name, value in values.items():
            if name.lower() == key.lower() and value:
                return value
    return None


def _game_entry(path, name=None, source="", game_id=None):
    """A resolved game folder, or None when the path is not a game-like dir."""
    if not path:
        return None
    path = Path(path)
    if not path.is_dir() or not _looks_like_game_dir(path):
        return None
    return {
        "name": name or path.name,
        "path": str(path),
        "source": source,
        "game_id": game_id,
    }


def _directory_exes(folder):
    """Executable names directly in *folder*, without following symlinks."""
    try:
        entries = list(Path(folder).iterdir())
    except OSError:
        return []
    return [entry.name.lower() for entry in entries
            if entry.is_file() and entry.suffix.lower() == ".exe"]


def _looks_like_game_dir(path):
    """Whether *path* looks like one game's install folder.

    This is the guard that keeps a shared directory out of the answer. A
    folder called ``Program Files`` or ``Ubisoft Game Launcher`` may contain a
    launcher exe and a hundred subfolders, and none of that is a game. A real
    game folder has an executable that is not a launcher/system binary, or a
    conventional shipping folder below it.
    """
    path = Path(path)
    if not path.is_dir() or path.name.lower() in SHARED_DIR_NAMES:
        return False
    if any(name not in NON_GAME_EXES for name in _directory_exes(path)):
        return True
    # Windows paths are case-insensitive and games scatter their binary into
    # conventionally named folders ("Bin", "Binaries/Win64", "Game/Binaries").
    # A depth-limited walk finds it whatever the casing, without turning a
    # store's install root into a "game" because one of its tools lives there.
    depth_root = len(path.parts)
    for dirpath, dirnames, filenames in os.walk(path):
        current = Path(dirpath)
        if len(current.parts) - depth_root >= 3:
            dirnames[:] = []
        dirnames[:] = [d for d in dirnames
                       if not d.startswith(".") and d.lower() not in SHARED_DIR_NAMES]
        for filename in filenames:
            if filename.lower().endswith(".exe") and filename.lower() not in NON_GAME_EXES:
                return True
    return False


def _child_dirs(root):
    try:
        return sorted((entry for entry in Path(root).iterdir()
                       if entry.is_dir() and not entry.name.startswith(".")),
                      key=lambda item: item.name.lower())
    except OSError:
        return []


def _normalize_name(text):
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def _name_tokens(text):
    return {token for token in re.split(r"[^a-z0-9]+", (text or "").lower())
            if token}


def _name_matches(entry, wanted):
    if not wanted:
        return False
    have = _normalize_name(entry.get("name"))
    want = _normalize_name(wanted)
    if not have or not want:
        return False
    if have == want or have.startswith(want) or want.startswith(have):
        return True
    # Store titles carry prefixes and editions the folder does not:
    # "Tom Clancy's Rainbow Six Siege" against a "Rainbow Six Siege" folder,
    # "New World: Aeternum" against "New World". One title's words containing
    # the other's is the same statement as the prefix test above, at word
    # granularity, and it still refuses two unrelated games.
    have_words = _name_tokens(entry.get("name"))
    want_words = _name_tokens(wanted)
    return bool(have_words and want_words
                and (have_words <= want_words or want_words <= have_words))


def _pick_entry(entries, game_id=None, name=None):
    """Choose one entry by id or name; only an unqualified list is unambiguous.

    The single-candidate fallback is for a caller that named nothing at all --
    a store with exactly one installed game. When an id *or* a name was given
    and neither matches, this list is not evidence of that game: handing back
    the only other entry is how a Ubisoft shortcut for a game on the SD card
    installed OptiScaler into a different game on the internal drive.
    """
    unique = {}
    for entry in entries:
        if not entry:
            continue
        try:
            key = str(Path(entry["path"]).resolve())
        except OSError:
            key = entry["path"]
        unique.setdefault(key, entry)
    entries = list(unique.values())
    if game_id:
        wanted = str(game_id).lower()
        matches = [entry for entry in entries
                   if str(entry.get("game_id") or "").lower() == wanted]
        if len(matches) == 1:
            return matches[0]
    if name:
        matches = [entry for entry in entries if _name_matches(entry, name)]
        if len(matches) == 1:
            return matches[0]
        if matches:
            return None
    if game_id or name:
        return None
    if len(entries) == 1:
        return entries[0]
    return None


def _entries_from_roots(launcher, drive_c, source):
    """Game-like immediate children of the launcher's dedicated game roots."""
    out = []
    for rel in LAUNCHER_GAME_ROOTS.get(launcher, []):
        root = drive_c.joinpath(*Path(rel).parts)
        if not root.is_dir():
            continue
        # A dedicated games root is a container, not a game; only children that
        # look like one are candidates. The root itself is eligible only when a
        # game was installed directly into it and it is not a shared name.
        for child in _child_dirs(root):
            entry = _game_entry(child, source=source)
            if entry:
                out.append(entry)
        entry = _game_entry(root, source=source)
        if entry:
            out.append(entry)
    return out


def _safe_root_entry(launcher, drive_c, name=None, source=None):
    """The single game under a dedicated root, or None when it is ambiguous.

    Never falls through to ``Program Files`` or ``drive_c``: those are shared
    containers, and picking a child of one at random is how a launcher shortcut
    used to install OptiScaler next to ``iexplore.exe``.
    """
    entries = _entries_from_roots(launcher, drive_c, source or f"{launcher}-prefix")
    return _pick_entry(entries, name=name)


def _epic_games(drive_c):
    """[(app_name, display_name, install_dir)] for one Epic prefix."""
    out = []
    manifests = drive_c / EPIC_MANIFESTS
    if not manifests.is_dir():
        return out
    try:
        files = sorted(manifests.glob("*.item"))
    except OSError:
        return out
    for item in files:
        try:
            data = json.loads(item.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError):
            continue
        app_name = data.get("AppName")
        location = data.get("InstallLocation")
        if not app_name or not location:
            continue
        install = _windows_path(location, drive_c)
        if install and install.is_dir():
            out.append((app_name, data.get("DisplayName") or app_name, install))
    return out


def _epic_game(command, drive_c, name=None):
    match = EPIC_APP_URI.search(command)
    games = _epic_games(drive_c)
    if match:
        wanted = unquote(match.group(1))
        for app_name, display, install in games:
            if app_name == wanted:
                entry = _game_entry(install, display or name, "epic", wanted)
                if entry:
                    return entry
    entries = [_game_entry(install, display, "epic", app_name)
               for app_name, display, install in games]
    pick = _pick_entry(entries, name=name)
    if pick:
        return pick
    return _safe_root_entry("epic", drive_c, name, "epic-prefix")


def _ubisoft_installs(drive_c):
    """[(install_id, install_dir, display_name)] from the prefix's registry."""
    pfx = drive_c.parent
    out = []
    for section, values in _registry_sections(pfx / "system.reg"):
        match = re.search(
            r"(?:^|\\)Software\\(?:WOW6432Node\\)?Ubisoft\\Launcher\\Installs\\([^\\]+)$",
            section, re.I)
        if not match:
            continue
        install_id = section.rsplit("\\", 1)[-1]
        location = _install_path_from_values(values, ("InstallDir", "Install Location"))
        path = _windows_path(location, drive_c)
        if path and path.is_dir():
            display = _install_path_from_values(values, ("DisplayName", "Display Name"))
            out.append((install_id, path, display or ""))
    # Ubisoft moved the install list into settings.json in some versions. It
    # names the games folder rather than a game, so it is used as a root only.
    for settings in _ubisoft_settings_files(drive_c):
        try:
            data = json.loads(settings.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError):
            continue
        for key, value in _walk_pairs(data):
            if "install" not in key.lower() or not isinstance(value, str):
                continue
            path = _windows_path(value, drive_c)
            if path and path.is_dir():
                for child in _child_dirs(path):
                    out.append((None, child, ""))
    return out


def _ubisoft_settings_files(drive_c):
    for rel in ("Program Files (x86)/Ubisoft/Ubisoft Game Launcher/settings.json",
                "Program Files/Ubisoft/Ubisoft Game Launcher/settings.json",
                "ProgramData/Ubisoft/Ubisoft Game Launcher/settings.json"):
        path = drive_c.joinpath(*Path(rel).parts)
        if path.is_file():
            yield path


def _walk_pairs(node):
    """[(key, value)] from nested JSON, without assuming its shape."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield str(key), value
            yield from _walk_pairs(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk_pairs(value)


def _ubisoft_entries(drive_c):
    entries = []
    for install_id, path, display in _ubisoft_installs(drive_c):
        entry = _game_entry(path, display or None, "ubisoft-registry", install_id)
        if entry:
            entries.append(entry)
    entries.extend(_entries_from_roots("ubisoft", drive_c, "ubisoft-prefix"))
    return entries


def _ubisoft_game(command, drive_c, name=None):
    match = UBISOFT_LAUNCH_URI.search(command)
    game_id = unquote(match.group(1)) if match else None
    pick = _pick_entry(_ubisoft_entries(drive_c), game_id, name)
    return pick or _safe_root_entry("ubisoft", drive_c, name, "ubisoft-prefix")


def _ea_installs(drive_c):
    """[(section leaf, install_dir)] from EA/Origin's registry records."""
    pfx = drive_c.parent
    out = []
    for section, values in _registry_sections(pfx / "system.reg"):
        if not re.search(r"(?:^|\\)(?:EA Games|Electronic Arts|Origin)(?:\\|$)", section, re.I):
            continue
        location = _install_path_from_values(
            values, ("Install Dir", "InstallDir", "Install Location", "InstallLocation"))
        path = _windows_path(location, drive_c)
        if path and path.is_dir():
            out.append((section.rsplit("\\", 1)[-1], path))
    return out


def _ea_entries(drive_c):
    entries = []
    for leaf, path in _ea_installs(drive_c):
        entry = _game_entry(path, source="ea-registry", game_id=leaf)
        if entry:
            entries.append(entry)
    # EA Desktop and the older Origin client both keep manifests under
    # ProgramData. Only keys that look like an install path are read, so a log
    # or a settings file cannot turn into a game.
    for rel in EA_DESKTOP_DATA:
        base = drive_c.joinpath(*Path(rel).parts)
        if not base.is_dir():
            continue
        for path in list(base.rglob("*.json"))[:200]:
            try:
                data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
            except (OSError, ValueError):
                continue
            for key, value in _walk_pairs(data):
                if not isinstance(value, str) or "install" not in key.lower():
                    continue
                candidate = _windows_path(value, drive_c)
                entry = _game_entry(candidate, source="ea-config")
                if entry:
                    entries.append(entry)
    entries.extend(_entries_from_roots("ea", drive_c, "ea-prefix"))
    return entries


def _ea_game(command, drive_c, name=None):
    match = EA_OFFER_URI.search(command)
    game_id = unquote(match.group(1)) if match else None
    pick = _pick_entry(_ea_entries(drive_c), game_id, name)
    return pick or _safe_root_entry("ea", drive_c, name, "ea-prefix")


def _battle_net_configs(drive_c):
    paths = [drive_c.joinpath(*Path(rel).parts) for rel in BATTLE_NET_CONFIGS]
    try:
        users = list((drive_c / "users").iterdir())
    except OSError:
        users = []
    for user in users:
        paths.append(user / "AppData" / "Roaming" / "Battle.net" / "Battle.net.config")
    return paths


def _battle_net_entries(drive_c):
    entries = []
    for config in _battle_net_configs(drive_c):
        if not config.is_file():
            continue
        try:
            data = json.loads(config.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError):
            continue
        # Battle.net.config nests products under Games; each product has an
        # InstallPath. The product code is the key, which is what a bnet://
        # or --exec="launch WOW" argument names.
        for product, values in (data.get("Games") or {}).items():
            if not isinstance(values, dict):
                continue
            location = _install_path_from_values(
                values, ("InstallPath", "Install Path", "InstallLocation"))
            path = _windows_path(location, drive_c)
            entry = _game_entry(path, source="battlenet-config", game_id=str(product))
            if entry:
                entries.append(entry)
        for product, value in _walk_pairs(data):
            if not isinstance(value, str) or "install" not in product.lower():
                continue
            entry = _game_entry(_windows_path(value, drive_c), source="battlenet-config")
            if entry:
                entries.append(entry)
    # The registry keeps the same InstallPath for clients that never wrote a
    # config file.
    pfx = drive_c.parent
    for section, values in _registry_sections(pfx / "system.reg"):
        if not re.search(r"(?:^|\\)Blizzard Entertainment\\([^\\]+)$", section, re.I):
            continue
        location = _install_path_from_values(values, ("InstallPath", "Install Path"))
        path = _windows_path(location, drive_c)
        entry = _game_entry(path, source="battlenet-registry",
                            game_id=section.rsplit("\\", 1)[-1])
        if entry:
            entries.append(entry)
    return entries


def _battle_net_game(command, drive_c, name=None):
    match = BNET_PRODUCT_URI.search(command) or BNET_EXEC.search(command)
    game_id = unquote(match.group(1)) if match else None
    return _pick_entry(_battle_net_entries(drive_c), game_id, name)


def _amazon_sqlite_games(drive_c):
    """[(product_asin, title, install_dir)] from Amazon's own install database.

    Amazon can put its library on any drive and under more than one root, so
    the folder scan below is a guess. ``GameInstallInfo.sqlite`` is what the
    launcher itself reads: one row per game with ``ProductAsin`` (the id in
    ``amazon-games://play/<id>``) and ``InstallDirectory``. Opened read-only
    so a running launcher keeps working even if it holds the database.
    """
    import sqlite3

    out = []
    try:
        users = list((drive_c / "users").iterdir())
    except OSError:
        users = []
    for user in users:
        database = user.joinpath(
            "AppData", "Local", "Amazon Games", "Data", "Games", "Sql",
            "GameInstallInfo.sqlite")
        if not database.is_file():
            continue
        try:
            connection = sqlite3.connect(
                "file:" + quote(str(database)) + "?mode=ro", uri=True, timeout=1)
            connection.row_factory = sqlite3.Row
            try:
                rows = connection.execute("SELECT * FROM DbSet").fetchall()
            finally:
                connection.close()
        except sqlite3.Error:
            continue
        for row in rows:
            values = {str(key).lower(): row[key] for key in row.keys()}
            installed = values.get("installed")
            if installed not in (None, "") and str(installed).strip().lower() \
                    in ("0", "false", "no"):
                continue
            location = (values.get("installdirectory")
                        or values.get("install_directory")
                        or values.get("installpath"))
            asin = values.get("productasin") or values.get("id")
            title = values.get("producttitle") or values.get("title")
            path = _windows_path(location, drive_c)
            if path and path.is_dir():
                out.append((str(asin) if asin else None,
                            str(title) if title else None, path))
    return out


def _amazon_entries(drive_c):
    entries = []
    for asin, title, path in _amazon_sqlite_games(drive_c):
        entry = _game_entry(path, title, "amazon-sqlite", asin)
        if entry:
            entries.append(entry)
    entries.extend(_entries_from_roots("amazon", drive_c, "amazon-prefix"))
    return entries


def _amazon_game(command, drive_c, name=None):
    match = AMAZON_ID_URI.search(command)
    game_id = unquote(match.group(1)) if match else None
    pick = _pick_entry(_amazon_entries(drive_c), game_id, name)
    return pick or _safe_root_entry("amazon", drive_c, name, "amazon-prefix")


def _gog_entries(drive_c):
    entries = []
    pfx = drive_c.parent
    for section, values in _registry_sections(pfx / "system.reg"):
        match = re.search(r"(?:^|\\)GOG\.com\\Games\\([^\\]+)$", section, re.I)
        if not match:
            continue
        game_id = section.rsplit("\\", 1)[-1]
        location = _install_path_from_values(values, ("path", "install path", "InstallDir"))
        path = _windows_path(location, drive_c)
        display = _install_path_from_values(values, ("gameName", "Game Name", "name"))
        entry = _game_entry(path, display, "gog-registry", game_id)
        if entry:
            entries.append(entry)
    # A GOG install carries a goggame-<id>.info file at its root. That is the
    # exact id from gog://, even when Galaxy never wrote a registry key.
    for rel in LAUNCHER_GAME_ROOTS["gog"]:
        root = drive_c.joinpath(*Path(rel).parts)
        if not root.is_dir():
            continue
        for child in _child_dirs(root):
            infos = list(child.glob("goggame-*.info"))
            game_id = None
            display = None
            for info in infos:
                try:
                    data = json.loads(info.read_text(encoding="utf-8", errors="replace"))
                except (OSError, ValueError):
                    continue
                game_id = str(data.get("rootGameId") or data.get("gameId") or "") or None
                display = data.get("name") or display
                break
            entry = _game_entry(child, display, "gog", game_id)
            if entry:
                entries.append(entry)
    entries.extend(_entries_from_roots("gog", drive_c, "gog-prefix"))
    return entries


def _gog_game(command, drive_c, name=None):
    match = GOG_ID_URI.search(command) or GOG_GAME_ID_OPT.search(command)
    game_id = unquote(match.group(1)) if match else None
    # Galaxy shortcuts written by NonSteamLaunchers spell the executable's
    # Windows path: ``/command=runGame /gameId=<id> /path="C:\\...\\game.exe"``.
    # That is exact, so it beats matching a title against a folder name.
    path_match = GOG_PATH_OPT.search(command)
    if path_match:
        executable = _windows_path(path_match.group(1), drive_c)
        if (executable and executable.is_file()
                and executable.name.lower() not in NON_GAME_EXES):
            entry = _game_entry(executable.parent, name, "gog-launch", game_id)
            if entry:
                return entry
    pick = _pick_entry(_gog_entries(drive_c), game_id, name)
    return pick or _safe_root_entry("gog", drive_c, name, "gog-prefix")


def _heroic_roots(home):
    roots = [Path(home) / ".config" / "heroic",
             Path(home) / ".var" / "app" / "com.heroicgameslauncher.hgl"
             / "config" / "heroic"]
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        roots.append(Path(xdg) / "heroic")
    seen = []
    for root in roots:
        try:
            resolved = root.resolve()
        except OSError:
            continue
        if resolved.is_dir() and resolved not in seen:
            seen.append(resolved)
    return seen


def _read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        return None


def _nested_install_path(item):
    """The install path Heroic keeps on a library/installed entry."""
    if not isinstance(item, dict):
        return None
    install = (item.get("install_path") or item.get("installPath")
               or item.get("installationpath") or item.get("path"))
    if isinstance(install, str) and install:
        return install
    nested = item.get("install")
    if isinstance(nested, dict):
        for key in ("install_path", "installPath", "path"):
            value = nested.get(key)
            if isinstance(value, str) and value:
                return value
    return None


def _heroic_apps(home):
    """[(app_id, title, install_path)] from Heroic's own records.

    GamesConfig is written once a game has been configured, so a freshly
    installed game can have no file there. Heroic's per-store installed records
    are the canonical list -- the same ones NonSteamLaunchers reads -- and they
    are consulted after GamesConfig so the richest title still wins.
    """
    out = []
    for root in _heroic_roots(home):
        configs = root / "GamesConfig"
        if configs.is_dir():
            for path in sorted(configs.glob("*.json")):
                data = _read_json(path)
                if data is None:
                    continue
                app_id = path.stem
                title = None
                install = None
                for key, value in _walk_pairs(data):
                    low = key.lower()
                    if isinstance(value, str) and low in (
                            "title", "gametitle", "apptitle"):
                        title = value
                    if isinstance(value, str) and low in (
                            "installpath", "install_path", "install-path",
                            "installationpath"):
                        install = value
                if install:
                    out.append((app_id, title or app_id, install))
        # The library cache carries the same pair for runners whose GamesConfig
        # has not been written yet.
        cache = root / "store_cache"
        if cache.is_dir():
            for path in sorted(cache.glob("*library*.json")):
                data = _read_json(path)
                if data is None:
                    continue
                games = data if isinstance(data, list) else (
                    data.get("games", []) if isinstance(data, dict) else [])
                for item in games:
                    if not isinstance(item, dict):
                        continue
                    app_id = (item.get("app_name") or item.get("appName")
                              or item.get("appid") or item.get("id"))
                    install = _nested_install_path(item)
                    title = item.get("title") or item.get("app_title") or item.get("name")
                    if app_id and install:
                        out.append((str(app_id), title or str(app_id), install))

        # Heroic's installed records, one shape per runner. Game titles are
        # looked up from the matching library cache when the installed entry
        # does not carry one (Nile and GOG in particular).
        legendary = _read_json(root / "legendaryConfig" / "legendary" / "installed.json")
        if isinstance(legendary, dict):
            for app_id, info in legendary.items():
                if not isinstance(info, dict) or info.get("is_dlc"):
                    continue
                install = _nested_install_path(info)
                if install:
                    out.append((str(app_id), info.get("title") or str(app_id), install))

        gog = _read_json(root / "gog_store" / "installed.json")
        gog_installed = gog.get("installed", []) if isinstance(gog, dict) else []
        for info in gog_installed:
            if not isinstance(info, dict) or info.get("is_dlc"):
                continue
            app_id = info.get("appName") or info.get("app_name")
            install = _nested_install_path(info)
            if app_id and install:
                out.append((str(app_id), info.get("title") or str(app_id), install))

        nile_library = _read_json(root / "nile_config" / "nile" / "library.json")
        nile_titles = {}
        if isinstance(nile_library, list):
            for item in nile_library:
                if isinstance(item, dict):
                    nile_titles[str(item.get("id"))] = (
                        (item.get("product") or {}).get("title")
                        if isinstance(item.get("product"), dict) else None)
        nile = _read_json(root / "nile_config" / "nile" / "installed.json")
        for info in nile if isinstance(nile, list) else []:
            if not isinstance(info, dict):
                continue
            app_id = info.get("id")
            install = (_nested_install_path(info) or info.get("path"))
            if app_id and isinstance(install, str) and install:
                out.append((str(app_id), nile_titles.get(str(app_id)) or str(app_id),
                            install))

        sideload = _read_json(root / "sideload_apps" / "library.json")
        sideload_games = sideload.get("games", []) if isinstance(sideload, dict) else []
        for info in sideload_games:
            if not isinstance(info, dict) or not info.get("app_name"):
                continue
            if info.get("is_installed") is False:
                continue
            install = _nested_install_path(info)
            if install:
                out.append((str(info["app_name"]),
                            info.get("title") or str(info["app_name"]), install))
    return out


def _heroic_game(command, home, name=None):
    match = (HEROIC_APP_URI.search(command) or HEROIC_APP_ENV.search(command)
             or HEROIC_LAUNCH.search(command))
    app_id = unquote(match.group(1)) if match else None
    entries = []
    for candidate_id, title, install in _heroic_apps(home):
        entry = _game_entry(install, title, "heroic", candidate_id)
        if entry:
            entries.append(entry)
    return _pick_entry(entries, app_id, name)


def _launcher_from_command(command):
    low = command.lower()
    for prefix, launcher in LAUNCHER_URIS:
        if prefix in low:
            return launcher
    if ("com.heroicgameslauncher.hgl" in low or "heroicgameslauncher" in low
            or "HEROIC_APP_NAME=" in command
            or re.search(r"(?:^|[/\s'\"])heroic(?:[\s'\".]|$)", low)):
        return "heroic"
    return None


def _shortcut_command(exe, options):
    """Everything a shortcut says it runs, as one command line.

    The launch line can arrive in either field: Xodus's own writer puts
    the script it runs in the launch options, while the shortcut Steam
    imports from Xodus's .desktop file keeps the whole Exec line in the
    target field and leaves the launch options empty -- a shortcut has
    to be read as one line to resolve either way.
    """
    return " ".join(part for part in (options or "", exe or "") if part)


def _wrapper_text(exe):
    """The body of a shell wrapper a shortcut points at, when it is one."""
    try:
        path = Path(exe)
        if not path.is_file() or path.stat().st_size > 64 * 1024:
            return ""
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _read_state(state):
    """One launcher-state.json parsed, or None when it is absent or broken."""
    try:
        data = json.loads(Path(state).read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _xodus_state(script):
    """The parsed launcher-state.json of the profile a launch script belongs to."""
    return _read_state(Path(script).parent.parent / XODUS_STATE)


def _xodus_games(data):
    """Every saved-game entry of one launcher-state.json, as a list."""
    games = data.get("games") or []
    if isinstance(games, dict):
        # A profile written as an id-keyed map rather than the current list.
        games = [dict(game, id=game.get("id") or key)
                 for key, game in games.items() if isinstance(game, dict)]
    return [game for game in games if isinstance(game, dict)]


def _install_receipts(profile):
    """The games the native launcher records as completed install receipts.

    The native launcher keeps ``rust-install-<id>.json`` per install in its
    profile; the id is the one its Steam shortcuts name. A receipt also names
    the library folder it was installed into -- libraries are chosen by hand
    and there may be several -- so this is the only place a game's current
    folder can be learned from when the launcher-state row is a legacy import
    pointing at a folder that no longer exists.
    """
    games = []
    try:
        receipts = sorted(Path(profile).glob("rust-install-*.json"))
    except OSError:
        return games
    for receipt in receipts:
        game_id = receipt.name[len("rust-install-"):-len(".json")]
        if not _valid_game_id(game_id):
            continue
        data = _read_state(receipt)
        if not isinstance(data, dict):
            continue
        # Add-on content receipts hang off a base game; they are not games.
        if data.get("kind") == "content" or data.get("parentInstall"):
            continue
        if data.get("state") != "complete":
            continue
        schema = data.get("schema")
        leaf = data.get("directoryName") if schema == 5 else game_id
        library = data.get("library")
        root = library.get("path") if isinstance(library, dict) else None
        if isinstance(root, str) and root and schema in (3, 4, 5):
            folder = Path(root) / str(leaf)
        else:
            folder = Path(profile) / "Games" / str(leaf)
        if not folder.is_dir():
            continue
        games.append({
            "id": game_id,
            "title": data.get("title") or data.get("name") or folder.name,
            "path": str(folder),
            "installState": "ready",
            "storeId": (data.get("storeId") or data.get("base")
                        or data.get("offer") or data.get("productId")),
            "receipt": True,
        })
    return games


def _profile_games(data, profile=None):
    """Every game one profile knows: saved rows plus native install receipts.

    A receipt is the authoritative word on where an install lives (libraries
    can be added and removed), so it updates a saved row with the same id
    instead of being dropped behind it. The row's executable is kept: it is
    the one field the receipt does not record.
    """
    games = _xodus_games(data)
    if profile is None:
        return games
    index = {game.get("id"): position for position, game in enumerate(games)}
    for receipt in _install_receipts(profile):
        position = index.get(receipt.get("id"))
        if position is None:
            index[receipt.get("id")] = len(games)
            games.append(receipt)
            continue
        merged = {**games[position], **receipt}
        if games[position].get("executable"):
            merged["executable"] = games[position]["executable"]
        games[position] = merged
    return games


def _case_child(folder, wanted):
    """The child of *folder* matching *wanted*, case-insensitively as a fallback.

    Windows paths do not care about case; the filesystem the game sits on
    does, and the state file spells the executable the way the game's own
    manifest does -- not always the spelling the folders on disk carry.
    """
    candidate = folder / wanted
    if candidate.exists():
        return candidate
    wanted = wanted.lower()
    try:
        entries = list(folder.iterdir())
    except OSError:
        return None
    for entry in entries:
        if entry.name.lower() == wanted and entry.is_dir():
            return entry
    return None


def _xodus_exe_dir(folder, executable):
    """The folder a Xodus game's executable runs from, or None.

    The state file names the executable the way the game's own manifest
    does, with Windows separators -- and that folder is where OptiScaler
    has to sit. An installed package keeps its executable as an encrypted
    blob no folder scan can find, while the folder the state names is the
    one the launch view puts it in, decrypted, when the game runs.
    """
    if not isinstance(executable, str) or not executable.strip():
        return None
    relative = executable.replace(chr(92), "/").strip().strip("/")
    parts = [part for part in relative.split("/") if part not in ("", ".")]
    if not parts or ".." in parts:
        return None
    current = Path(folder)
    for part in parts[:-1]:
        current = _case_child(current, part)
        if current is None:
            return None
    return current if current.is_dir() else None


def _xodus_game(data, game_id, name=None, profile=None):
    """The installed game a shortcut id names, from the profile.

    The Electron launcher's ids were 16-hex; the native launcher names its
    shortcuts with the install receipt id, and a state row may still be a
    legacy import under a path hash. Both saved rows and native receipts are
    searched. When a row names the game's executable, the folder that
    executable runs from is the one to manage: it is where OptiScaler has
    to sit, and for an installed package it is the only place that
    folder can be learned from at all. Without it the install folder
    answers, as before.
    """
    games = _profile_games(data, profile)
    for game in games:
        if game.get("id") != game_id:
            continue
        folder = game.get("path")
        if folder and Path(folder).is_dir():
            executable = game.get("executable")
            exe_dir = _xodus_exe_dir(folder, executable)
            if executable and exe_dir is None:
                # The state names an executable that is not on disk: the
                # install is incomplete or the manifest is stale. Refuse
                # rather than writing OptiScaler into the game root, where
                # the real renderer may not load it.
                return None
            return {"name": game.get("title") or name or "Nexus Launcher game",
                    "path": str(exe_dir or folder), "source": "xodus"}
    # A shortcut id may be the store id plus a digest while the saved row
    # keeps the store id alone (or the other way round). Only an unambiguous
    # store-id match is accepted.
    store_matches = []
    for game in games:
        store = str(game.get("storeId") or "")
        if store and (game_id == store or game_id.startswith(store + "-")):
            folder = game.get("path")
            if folder and Path(folder).is_dir():
                store_matches.append(folder)
    if len(set(store_matches)) == 1:
        folder = store_matches[0]
        return {"name": name or Path(folder).name, "path": str(folder),
                "source": "xodus"}
    return None


def _valid_game_id(value):
    """Whether a token is shaped like a Nexus game id (old or new)."""
    return bool(value) and bool(XODUS_GAME_ID_FORMAT.match(value))


def _xodus_game_ids(command):
    """The game ids named on a Nexus launch line, in order.

    Read as shell words so the id is the token after the script (or after
    ``--launch-game``), whatever quoting Steam stored. The Electron
    launcher's 16-hex id is accepted as a fallback for lines that are too
    mangled to tokenize.
    """
    try:
        words = shlex.split(command)
    except ValueError:
        words = command.split()
    ids = []
    for index, word in enumerate(words):
        following = words[index + 1] if index + 1 < len(words) else None
        if word.endswith(("shortcuts/launch-game", "--launch-game")):
            candidate = following
        elif word.startswith("--launch-game="):
            candidate = word.split("=", 1)[1]
        else:
            continue
        if _valid_game_id(candidate):
            ids.append(candidate)
    if not ids:
        ids = XODUS_LEGACY_GAME_ID.findall(command)
    return ids


def _xodus_shortcut(command, name=None, home=None):
    """The install folder a Xodus Nexus shortcut's game lives in, or None.

    *command* is the whole line the shortcut runs: the script and the
    game id can sit in the launch options or, after Steam's .desktop
    import, in the target field alone.
    """
    match = XODUS_SHORTCUT.search(command)
    if match:
        data = _xodus_state(match.group(1))
        if data is None:
            return None
        if match.group(2) == "game":
            ids = _xodus_game_ids(command)
            profile = Path(match.group(1)).parent.parent
            return _xodus_game(data, ids[-1], name, profile) if ids else None
        # The launcher's own shortcut is not a game. Returning the shared
        # install root would let the UI pick an arbitrary game under it and
        # write OptiScaler into the wrong folder, so refuse it. The caller
        # asks the user to pick the game instead.
        return None
    # A shortcut that calls the AppImage with --launch-game itself — the way a
    # tool other than Nexus wires it up. The profile may be named on the same
    # line (``--nexus-profile`` in the Electron launcher, ``--profile`` in the
    # native one), and a custom profile keeps its own launcher-state.json, so
    # the default profiles are only the fallback.
    direct = XODUS_DIRECT.search(command)
    if direct:
        ids = _xodus_game_ids(command)
        game_id = direct.group(1) if _valid_game_id(direct.group(1)) else (
            ids[-1] if ids else None)
        if not game_id:
            return None
        bases = []
        profile = XODUS_PROFILE.search(command)
        if profile:
            bases.append(Path(profile.group(1)).expanduser()
                         / "shortcuts" / "launch-game")
        bases += [folder / "shortcuts" / "launch-game"
                  for folder in nexus_profiles(home)]
        for base in bases:
            data = _xodus_state(base)
            if data is not None:
                return _xodus_game(data, game_id, name, base.parent.parent)
    return None


def _data_home(home):
    """The XDG data directory, where the native Nexus profile lives."""
    configured = os.environ.get("XDG_DATA_HOME")
    if configured and os.path.isabs(configured):
        return Path(configured)
    return Path(home) / ".local" / "share"


def nexus_profiles(home=None, extra=()):
    """The Nexus profile folders that can be found without a shortcut.

    The native Rust/Slint launcher (0.6+) keeps its profile under the XDG
    data directory; the first native AppImage builds used a nested
    ``rust-profiles`` layout, and the Electron launcher's profile in
    ``~/.config/xodus-nexus`` is still read because it is what the native
    launcher imports from and old shortcuts still point at. A custom
    ``--profile``/``--nexus-profile`` is only named by the launch line that
    uses it, so the caller passes those in when it already knows one.
    """
    home = Path(home or Path.home())
    # The launcher follows XDG_DATA_HOME, but the plugin's process can have a
    # different environment than the one Steam gave the launcher, so the
    # standard location is asked as well as the configured one.
    data_homes = [_data_home(home), home / ".local" / "share"]
    wanted = []
    for data in data_homes:
        wanted += [data / NEXUS_DATA_PROFILE, data / NEXUS_INITIAL_PROFILE]
    wanted.append(home / XODUS_DEFAULT_PROFILE)
    wanted += [Path(profile).expanduser() for profile in extra if profile]
    seen, profiles = set(), []
    for profile in wanted:
        key = str(profile)
        if key not in seen:
            seen.add(key)
            profiles.append(profile)
    return profiles


def _under(path, root):
    """Whether *path* is *root* or lives inside it."""
    try:
        return Path(os.path.abspath(path)).is_relative_to(Path(os.path.abspath(root)))
    except (TypeError, ValueError, OSError):
        return False


def nexus_game(game_dir, home=None, profiles=()):
    """The Nexus Launcher record that owns a game folder, or None.

    Nexus games are identified by the launcher's own state file rather than
    by the shortcut that opened them: the folder is a game's when the game's
    recorded install root is it or an ancestor. That is what lets the panel
    know the proxy has to be ``dxgi.dll`` even when the folder was reached
    from a custom library instead of from Nexus's shortcut.
    """
    target = Path(game_dir)
    for profile in nexus_profiles(home, profiles):
        data = _read_state(profile / XODUS_STATE)
        if data is None:
            continue
        for game in _profile_games(data, profile):
            folder = game.get("path")
            if not folder or not _under(target, folder):
                continue
            executable = game.get("executable")
            exe_dir = _xodus_exe_dir(folder, executable) if executable else None
            # The Electron launcher discarded the WINEDLLOVERRIDES it
            # inherited; the native one keeps them (and applies the shortcut's
            # own), so the two need different advice about launch options.
            legacy = _under(profile, Path(home or Path.home()) / XODUS_DEFAULT_PROFILE)
            return {
                "profile": str(profile),
                "root": str(folder),
                "title": game.get("title"),
                "exe_dir": str(exe_dir) if exe_dir else None,
                "native": not legacy,
            }
    return None


def is_launcher_shortcut(exe=None, options=""):
    """Whether a shortcut is one of the launchers' wrappers, not a game.

    Every shortcut NonSteamLaunchers adds for a store launcher, and every one
    Xodus Nexus or Heroic generates for itself, runs the launcher rather than
    the game, so the folder its target sits in is the one folder it must never
    be resolved to. This is what lets the caller refuse the plain fallback when
    resolution came back empty, instead of installing OptiScaler next to the
    launcher's own UI.
    """
    exe_name = Path(exe).name.lower() if exe else ""
    command = _shortcut_command(exe, options)
    if LAUNCHER_EXES.get(exe_name):
        return True
    if XODUS_SHORTCUT.search(command) or XODUS_DIRECT.search(command):
        return True
    return _launcher_from_command(command) is not None


def resolve_shortcut(exe, start_dir=None, options="", name=None, home=None):
    """The game folder a launcher shortcut launches, or None.

    A shortcut counts as a launcher shortcut when its target is one of the
    known launcher executables or its launch options carry one of the
    launchers' URL schemes. The launcher's Proton prefix is derived from the
    target (the start directory is the fallback); a shortcut that lives outside
    any prefix is left alone, because there is nothing here to scan safely.

    Native Linux launchers (Xodus Nexus, Heroic) have no prefix: their own
    state/config files are consulted instead. Anything that cannot be pinned
    down to one game returns ``None``; the caller then asks the user rather
    than guessing a shared folder.
    """
    home = Path(home) if home else Path.home()
    exe_name = Path(exe).name.lower() if exe else ""
    options = options or ""
    command = _shortcut_command(exe, options)
    # A wrapper script is a shortcut too, and the app id may live only inside
    # it rather than in the target field.
    wrapper = _wrapper_text(exe) if exe and not exe_name.endswith(".exe") else ""
    if wrapper:
        command = f"{command} {wrapper}"

    # Xodus Nexus first: it is native Linux, so there is no prefix at all and
    # its own state file says exactly where the game is.
    xodus = _xodus_shortcut(command, name, home)
    if xodus is not None:
        return xodus

    launcher = LAUNCHER_EXES.get(exe_name) or _launcher_from_command(command)
    if launcher is None:
        return None

    if launcher == "heroic":
        return _heroic_game(command, home, name)

    drive_c = _prefix_drive_c(exe) or _prefix_drive_c(start_dir)
    if drive_c is None:
        return None

    if launcher == "epic":
        return _epic_game(command, drive_c, name)
    if launcher == "ubisoft":
        return _ubisoft_game(command, drive_c, name)
    if launcher == "ea":
        return _ea_game(command, drive_c, name)
    if launcher == "battlenet":
        return _battle_net_game(command, drive_c, name)
    if launcher == "amazon":
        return _amazon_game(command, drive_c, name)
    if launcher == "gog":
        return _gog_game(command, drive_c, name)
    return None


# Xodus launches encrypted games out of a temporary "chain view" it materializes
# next to the install. The backend's own list is ``.xodus-chain-``,
# ``.xodus-offline-`` and ``.xodus-mounts-``; a view that falls back to the
# system temporary directory drops the leading dot. Only the first two are game
# launch views (the mounts workspace is DLC plumbing), and offline views get the
# same undotted spelling in the fallback directory.
CHAIN_VIEW_PREFIXES = (
    ".xodus-chain-", ".xodus-offline-", "xodus-chain-", "xodus-offline-",
)

# The files an OptiScaler install can put in a game folder, under any of the
# proxy names the wiki allows. A view carrying none of these cannot load
# OptiScaler, whatever the launch options say.
CHAIN_VIEW_MARKERS = (
    "dxgi.dll", "version.dll", "winmm.dll", "d3d12.dll", "dinput8.dll",
    "OptiScaler.ini", "optiscaler.ini",
    # Where the live-control module itself lands once it is installed.
    "OptiScaler/plugins/decky_optiscaler_live.asi",
)


def _marker_state(path):
    """A marker file's state in one word: link, file, or None."""
    try:
        if path.is_symlink():
            return "link"
        if path.is_file():
            return "file"
    except OSError:
        return None
    return None


def probe_chain_views(game_dir):
    """Report the Xodus Nexus launch views that exist around a game folder.

    The backend materializes a view next to the game's root folder, and the
    panel's target may be the executable's folder several levels below it,
    so every ancestor is asked and each view is reported with the folder
    inside it that mirrors the target. Only views that mirror the folder
    they sit beside are reported -- a neighbour game's view links
    elsewhere -- and views are removed when the launch ends, so an empty
    report means either "this game does not use one" or "the game is not
    running"; what is reported is read as found, while the game runs.
    """
    game = Path(game_dir)
    scanned = []
    node = game
    for _level in range(5):
        if not node.is_dir():
            break
        if node.parent.is_dir() and str(node.parent) not in scanned:
            scanned.append(str(node.parent))
        if node == node.parent:
            break
        node = node.parent
    for temp_root in _temp_view_roots():
        if str(temp_root) not in scanned:
            scanned.append(str(temp_root))
    views = []
    for view, inside in launch_views_around(game_dir):
        entry = {
            "name": view.name,
            "path": str(view),
            "inside": str(inside),
            "files": [],
            "markers": {},
            "targets": {},
        }
        try:
            names = sorted(child.name for child in inside.iterdir())
        except OSError:
            names = []
        entry["files"] = names[:40]
        for marker in CHAIN_VIEW_MARKERS:
            state = _marker_state(inside / marker)
            entry["markers"][marker] = state
            if state == "link":
                try:
                    entry["targets"][marker] = str((inside / marker).readlink())
                except OSError:
                    entry["targets"][marker] = None
        views.append(entry)
    game_markers = {
        marker: _marker_state(game / marker) for marker in CHAIN_VIEW_MARKERS
    }
    return {"views": views, "game_markers": game_markers, "scanned": scanned}


def _view_mirrors(inside, node):
    """Whether a launch view folder mirrors the game folder *node*.

    The backend symlinks the game's own files into the view, so a view
    belongs to this game when something in it links back into the folder
    it mirrors. Decrypted executables are real files and a neighbour
    game's view links elsewhere, so this is what tells them apart.
    """
    try:
        resolved_node = node.resolve()
        entries = list(inside.iterdir())
    except OSError:
        return False
    for entry in entries:
        try:
            if entry.is_symlink():
                target = entry.resolve()
                if target == resolved_node or resolved_node in target.parents:
                    return True
        except OSError:
            continue
    return False


def _temp_view_roots():
    """The directories a launch view falls back to.

    A game installed on a filesystem that cannot hold the view -- one that
    refuses private permissions or symlinks -- gets its view in the
    system's temporary directory instead, without the dot in the prefix.
    """
    roots = [Path(tempfile.gettempdir())]
    if "/tmp" not in [str(root) for root in roots]:
        roots.append(Path("/tmp"))
    return roots


def _mirrored_root(view):
    """The game folder a fallback view mirrors, from what it links to.

    A fallback view sits in the temporary directory, not next to the
    folder it mirrors, so the only thing that can name that folder is the
    view itself: the backend symlinks the game's own files into it, and
    the folders those links come from share the one they mirror.
    """
    parents = []
    try:
        entries = list(view.iterdir())
    except OSError:
        return None
    for entry in entries:
        try:
            if entry.is_symlink():
                parents.append(entry.resolve().parent)
        except OSError:
            continue
    if not parents:
        return None
    try:
        return Path(os.path.commonpath([str(parent) for parent in parents]))
    except ValueError:
        return None


def launch_views_around(target_dir, depth=4, temp_roots=None):
    """The Xodus launch views a running game may have started from.

    A view is created next to the folder the backend was told the game
    lives in -- the game's root -- while the panel's target may be the
    folder of the game's executable, several levels below it. So every
    ancestor of the target is asked, up to *depth* levels up, and each
    view is returned with the folder inside it that mirrors the target.
    Only views mirroring the folder they sit beside are returned.

    When the game's own filesystem cannot hold the view, the backend
    falls back to the system's temporary directory, so those are asked
    too -- a view there is only taken when the game's own files link
    into it, which is what names the folder it mirrors. A view exists
    only while its game runs, so this is asked fresh every time.
    """
    target = Path(target_dir)
    found = []
    node = target
    for _level in range(depth + 1):
        if not node.is_dir():
            break
        parent = node.parent
        if parent.is_dir():
            try:
                entries = sorted(parent.iterdir(), key=lambda item: item.name)
            except OSError:
                entries = []
            for entry in entries:
                if not entry.name.startswith(CHAIN_VIEW_PREFIXES):
                    continue
                if not entry.is_dir():
                    continue
                inside = entry / target.relative_to(node)
                if not inside.is_dir():
                    continue
                if not _view_mirrors(inside, node):
                    continue
                found.append((entry, inside))
        if node == node.parent:
            break
        node = parent
    roots = _temp_view_roots() if temp_roots is None else [Path(root) for root in temp_roots]
    for temp_root in roots:
        try:
            entries = sorted(temp_root.iterdir(), key=lambda item: item.name)
        except OSError:
            continue
        for entry in entries:
            if not entry.name.startswith(CHAIN_VIEW_PREFIXES):
                continue
            if not entry.is_dir():
                continue
            if any(entry == view for view, _inside in found):
                continue
            mirrored = _mirrored_root(entry)
            if mirrored is None:
                continue
            try:
                inside = entry / target.relative_to(mirrored)
            except ValueError:
                continue
            if not inside.is_dir():
                continue
            found.append((entry, inside))
    return found
