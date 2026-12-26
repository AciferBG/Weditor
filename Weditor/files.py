"""Einstellungen, Sicherungen, Schreiben. Ohne Qt. Gleicher Ordner wie bei den anderen Editoren."""
import datetime
import hashlib
import json
import os
from pathlib import Path


class EditorError(Exception):
    """Fehler mit einer Meldung, die der Nutzer lesen soll."""


def config_dir():
    p = Path(os.environ.get('DIALOGEDITOR_HOME') or (
        os.path.join(os.environ['APPDATA'], 'WeiDU-Dialogeditor') if os.environ.get('APPDATA')
        else os.path.expanduser('~/.config/weidu-dialogeditor')))
    p.mkdir(parents=True, exist_ok=True)
    return p


def backup(path):
    p = Path(path)
    key = hashlib.sha1(str(p.resolve().parent).encode()).hexdigest()[:8]
    d = config_dir() / 'sicherungen' / f'{p.stem}-{key}'
    d.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    (d / f'{p.stem}.{stamp}{p.suffix}').write_bytes(p.read_bytes())
    for old in sorted(d.glob(f'*{p.suffix}'))[:-30]:
        old.unlink()


def write_bytes(path, data):
    p = Path(path)
    if p.exists():
        backup(p)
    tmp = p.with_name(p.name + '.tmp')
    tmp.write_bytes(data)
    os.replace(tmp, p)


def load_json(name, default):
    try:
        return json.loads((config_dir() / name).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return default


def save_json(name, data):
    p = config_dir() / name
    tmp = p.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
    os.replace(tmp, p)
