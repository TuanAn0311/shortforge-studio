"""Offline installation check; no credentials or configuration values are printed."""
from importlib import metadata
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    failures = []
    if sys.version_info < (3, 11):
        failures.append('Python 3.11+ required')
    print('Python:', sys.version.split()[0])
    for package in ('starlette','uvicorn','Pillow','numpy','python-dotenv','python-multipart','requests','anthropic','openai','edge-tts','tzdata'):
        try:
            print(package + ': ' + metadata.version(package))
        except metadata.PackageNotFoundError:
            failures.append(package + ': missing')
    for command in ('ffmpeg','ffprobe'):
        if not shutil.which(command):
            failures.append(command + ': missing from PATH')
        else:
            print(command + ': OK')
    try:
        from core.config import load_settings
        load_settings()
        print('Settings: OK')
    except Exception:
        failures.append('Settings: unreadable or invalid; inspect settings.json locally')
    print('Embedded VieNeu runtime:', 'present' if (ROOT / 'runtime/vieneu/python/python.exe').is_file() else 'not installed (optional)')
    for failure in failures:
        print('ERROR:', failure)
    return bool(failures)


if __name__ == '__main__':
    raise SystemExit(main())
