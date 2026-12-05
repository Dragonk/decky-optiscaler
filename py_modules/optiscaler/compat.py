"""Per-game INI fixes for titles that crash on OptiScaler's default hooks.

A compatibility entry on the OptiScaler wiki sometimes says, in one sentence,
that a game needs an input hook switched off or a spoofing path left alone.
This module is where the plugin keeps the few of those that are not already
covered by the wiki plan: a small table keyed by the executable a game launches,
so the fix travels with the game folder instead of with a hard-coded path.

The table is deliberately explicit rather than inferred. Applying an input
workaround to the wrong title costs the user the inputs the plugin exists to
give them; leaving one off costs a crash. Only games whose executable is known
are touched, and every key is validated against the generated schema before it
is written.

The profile is applied at install time and again when the plugin starts for an
install an older release already made, so a plugin update repairs the game
without requiring the user to uninstall and reinstall it.
"""

from pathlib import Path

from . import schema
from .constants import INI_NAME
from .inifile import IniFile

#: One entry per known compatibility profile.
#:
#: ``executables`` are matched case-insensitively against files in the install
#: folder. They are names, not paths: the same profile applies wherever the
#: game lives, which is the difference between a compatibility fix and the
#: path workarounds the launcher resolver no longer needs.
PROFILES = (
    {
        "id": "star-wars-outlaws",
        "game": "Star Wars Outlaws",
        "executables": ("outlaws.exe",),
        "reason": (
            "FSR 3.1/FidelityFX input hooking crashes this title on startup; "
            "XeSS inputs feed the same FSR 4 output without the hook."
        ),
        "settings": {
            "Inputs": {
                "EnableFfxInputs": "false",
                "UseFfxInputs": "false",
                "EnableFsr3Inputs": "false",
                "UseFsr3Inputs": "false",
                "EnableXeSSInputs": "true",
            },
            "Spoofing": {
                "StreamlineSpoofing": "false",
                "Dxgi": "false",
            },
            "fakenvapi": {
                "UseFakenvapi": "false",
            },
            "FSR": {
                "FsrAgilitySDKUpgrade": "false",
            },
        },
    },
)


def matching(target_dir):
    """Profiles whose executable is present in an install folder."""
    target = Path(target_dir)
    try:
        names = {entry.name.lower() for entry in target.iterdir() if entry.is_file()}
    except (FileNotFoundError, NotADirectoryError, PermissionError):
        return []
    return [profile for profile in PROFILES
            if names.intersection(profile["executables"])]


def apply(target_dir, logger=None):
    """Write every matching profile's settings into ``OptiScaler.ini``.

    Returns what was actually changed. A profile whose values are already in
    the file reports no changes, so running this at every start is harmless;
    a key the generated schema does not know is reported as rejected rather
    than written blindly.
    """
    target = Path(target_dir)
    profiles = matching(target)
    result = {"profiles": [profile["id"] for profile in profiles],
              "applied": [], "rejected": [], "skipped": []}
    if not profiles:
        return result

    ini_path = target / INI_NAME
    if not ini_path.is_file():
        result["skipped"].append("OptiScaler.ini not found")
        return result

    try:
        ini = IniFile(ini_path)
    except Exception:  # noqa: BLE001 - the file is left exactly as it was
        if logger:
            logger.warning("could not read %s for a compatibility profile", ini_path)
        result["skipped"].append("OptiScaler.ini could not be read")
        return result

    current = ini.to_dict()
    accepted = {}
    for profile in profiles:
        for section, values in profile["settings"].items():
            for key, value in values.items():
                meta = schema.option(section, key)
                if meta is None or not schema.valid(meta, value):
                    result["rejected"].append(
                        {"section": section, "key": key, "value": value})
                    continue
                accepted.setdefault(section, {})[key] = value
                if current.get(section, {}).get(key) != value:
                    result["applied"].append(
                        {"section": section, "key": key, "value": value})

    if result["applied"]:
        ini.update(accepted)
        ini.save()
        if logger:
            logger.info("applied compatibility profile %s to %s",
                        ", ".join(result["profiles"]), target)
    return result


def apply_targets(targets, logger=None):
    """Apply profiles to a set of install folders, de-duplicated.

    Used at plugin start to repair installs made before a profile existed.
    Missing folders are ignored: the settings file can outlive a game folder
    that has been moved or removed.
    """
    summary = {"targets": 0, "profiles": [], "applied": [], "rejected": [],
               "skipped": []}
    seen = set()
    for target in targets or []:
        path = str(target)
        if not path or path in seen:
            continue
        seen.add(path)
        if not Path(path).is_dir():
            continue
        summary["targets"] += 1
        outcome = apply(path, logger)
        for key in ("profiles", "applied", "rejected", "skipped"):
            summary[key].extend(outcome[key])
    return summary
