"""Collect every language of the latest Bedrock Release for the all-languages branch.

The output directory is a checkout of that branch. It receives `full/` with all strings,
`valid/` with only the names of game content, and `version.txt`.
"""

import argparse
import os
import re
import sys
import tempfile
from pathlib import Path

from convert import save_json_file
from extract import extract_package, get_latest_version_from_api
from merge import get_ordered_subdirs, merge_lang_files

# Names of blocks, items, mobs, biomes, effects, enchantments and achievements.
VALID_PATTERN = re.compile(
    r"^(?:(?:biome|entity|item|potion|tile|trim_pattern)\..*\.name"
    r"|entity\.villager\.[^.]*"
    r"|item\.[^.]*bundle"
    r"|(?:achievement|effect|potion)\.[^.]*"
    r"|enchantment\..*"
    r"|tipped_arrow\.effect\.[^.]*)$"
)


def write_languages(source: Path, output: Path) -> None:
    """Merge the resource packs of an extracted Release into one file per language.

    Args:
        source: Directory holding one subdirectory per resource pack
        output: Checkout of the all-languages branch

    Raises if a language has no strings or no names of game content.
    """
    names = sorted(path.name for path in (source / "vanilla").glob("*.json"))
    if "en_US.json" not in names:
        raise ValueError(f"No English language file in {source}")
    subdirs = get_ordered_subdirs(source)
    for name in names:
        files = [source / subdir / name for subdir in subdirs]
        full = merge_lang_files([path for path in files if path.exists()])
        valid = {key: value for key, value in full.items() if VALID_PATTERN.match(key)}
        if not valid:
            raise ValueError(f"No game content in {name}")
        for folder, data in (("full", full), ("valid", valid)):
            (output / folder).mkdir(exist_ok=True)
            save_json_file(output / folder / name, data)
        print(f"{name}: {len(full)} strings, {len(valid)} names")
    for folder in ("full", "valid"):
        for path in (output / folder).glob("*.json"):
            if path.name not in names:
                path.unlink()


def main() -> int:
    """Update the checkout, or only check whether an update is needed."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Checkout of the all-languages branch")
    parser.add_argument("--check", action="store_true", help="Only check whether it is outdated")
    args = parser.parse_args()

    metadata = get_latest_version_from_api("Release")
    if metadata is None:
        return 1
    version = metadata[0]
    version_file = args.output / "version.txt"
    changed = not version_file.exists() or version_file.read_text(encoding="utf-8") != version
    if args.check:
        print(f"Update needed: {changed}")
        if output := os.getenv("GITHUB_OUTPUT"):
            with open(output, "a", encoding="utf-8") as stream:
                stream.write(f"changed={str(changed).lower()}\n")
        return 0

    extracted = Path(__file__).resolve().parent.parent / "extracted"
    with tempfile.TemporaryDirectory(prefix=".extract-", dir=extracted) as temporary:
        source = Path(temporary) / "release"
        downloads = Path(temporary) / "downloads"
        source.mkdir()
        downloads.mkdir()
        extract_package(
            metadata,
            source,
            downloads,
            extracted / "tools",
            target_languages=None,
            exclude_beta=True,
        )
        write_languages(source, args.output)
    version_file.write_text(version, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
