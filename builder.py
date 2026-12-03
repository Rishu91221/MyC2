"""Shared file writer for the C2 build parts."""
from pathlib import Path


def write_files(root: Path, files: dict, dirs: list = None,
                part_name: str = "") -> None:
    """Write a dict of {relative_path: content} under root."""
    root = Path(root)
    if dirs:
        for d in dirs:
            (root / d).mkdir(parents=True, exist_ok=True)
    written = 0
    for path, content in files.items():
        dest = root / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
        written += 1
        print(f"  wrote {path}")
    if part_name:
        print(f"\n{part_name} complete: {written} files -> {root}")
    else:
        print(f"\nComplete: {written} files -> {root}")
