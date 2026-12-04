"""Keep user data out of the public source package, including nested ZIPs."""
import io
import json
import subprocess
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MEDIA = {'.mp4', '.mov', '.webm', '.mp3', '.wav', '.m4a', '.png', '.jpg', '.jpeg', '.webp', '.gif'}
PRIVATE = {'.pem', '.key', '.p12', '.sqlite', '.sqlite3', '.db', '.sql', '.bundle'}

class Distribution(unittest.TestCase):
    def check_entry(self, name, data):
        path = Path(name)
        self.assertNotIn(path.suffix.lower(), MEDIA | PRIVATE, name)
        self.assertFalse(any(x in {'data', '.git', '.venv', '__pycache__'} for x in path.parts), name)
        self.assertFalse(path.name.startswith('.env'), name)
        if path.suffix == '.zip':
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                for entry in archive.infolist():
                    self.assertFalse(entry.filename.startswith('/') or '..' in Path(entry.filename).parts)
                    if not entry.is_dir():
                        self.check_entry(entry.filename, archive.read(entry))
        if path.name == 'tts-config.json':
            self.assertFalse(json.loads(data)['voice_id'], name)

    def test_public_package_excludes_private_payloads(self):
        # In a checkout inspect tracked files; in an unpacked release inspect the package.
        if (ROOT / '.git').exists():
            paths = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
            files = [ROOT / p for p in paths if p]
        else:
            files = [p for p in ROOT.rglob('*') if p.is_file() and not any(x in {'data', '.venv', '__pycache__'} for x in p.relative_to(ROOT).parts)]
        for path in files:
            self.check_entry(str(path.relative_to(ROOT)), path.read_bytes())
