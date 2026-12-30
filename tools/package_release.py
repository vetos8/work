"""Build a clean source distribution without databases, secrets, or environments."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent.parent
ROOT_FILES = [
    ".gitattributes",
    ".gitignore",
    "README.md",
    "manage.py",
    "requirements.txt",
    "install.sh",
    "install.bat",
    "start.bat",
]
SOURCE_DIRECTORIES = ["desktop", "webos", "templates", "tools", "examples"]
SOURCE_SUFFIXES = {".py", ".html", ".css", ".js", ".svg", ".txt"}


def build_archive():
    sources = [ROOT / name for name in ROOT_FILES]
    for directory in SOURCE_DIRECTORIES:
        sources.extend(
            path
            for path in (ROOT / directory).rglob("*")
            if path.is_file()
            and path.suffix in SOURCE_SUFFIXES
            and "__pycache__" not in path.parts
        )
    archive = ROOT / "Orbit-OS.zip"
    with ZipFile(archive, "w", compression=ZIP_DEFLATED, compresslevel=9) as output:
        for path in sorted(sources):
            output.write(path, arcname="Orbit-OS/" + path.relative_to(ROOT).as_posix())
    with ZipFile(archive) as result:
        if result.testzip() is not None:
            raise RuntimeError("ZIP integrity check failed")
    print(f"{archive.name}: {len(sources)} files, {archive.stat().st_size:,} bytes")
    return archive


if __name__ == "__main__":
    build_archive()
