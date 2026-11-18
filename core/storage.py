"""Atomic JSON replacement: readers see either the old or the complete new file."""
import json
import os
from pathlib import Path
import tempfile
from contextlib import contextmanager


@contextmanager
def temporary_output(path):
    """Commit a complete nonempty media file, preserving any previous output on failure."""
    target = Path(path)
    fd, name = tempfile.mkstemp(prefix=target.stem + "-", suffix=".partial" + target.suffix, dir=target.parent)
    os.close(fd)
    try:
        yield name
        if not Path(name).stat().st_size:
            raise RuntimeError("Không tạo được dữ liệu đầu ra.")
        os.replace(name, target)
    finally:
        Path(name).unlink(missing_ok=True)


def write_json(path: str | Path, value) -> None:
    path = Path(path)
    # Serialize before touching disk; an invalid value must not damage existing data.
    contents = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)
    fd, temporary = tempfile.mkstemp(prefix=path.name + "-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(contents)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)
