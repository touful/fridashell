import os
import json
import hashlib

STORE_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'hash_store.json')
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data')

def _ensure_dir(path):
    d = os.path.dirname(path)
    if d and not os.path.exists(d):
        os.makedirs(d)

def load_store():
    try:
        if os.path.exists(STORE_PATH):
            with open(STORE_PATH, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception:
        pass
    return { 'scripts': {}, 'configs': {}, 'tools': {} }

def save_store(store):
    try:
        _ensure_dir(STORE_PATH)
        with open(STORE_PATH, 'w', encoding='utf-8') as f:
            json.dump(store, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False

def file_sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(8192), b''):
            h.update(chunk)
    return h.hexdigest()

def set_hash(kind, name, sha):
    store = load_store()
    if kind not in store:
        store[kind] = {}
    store[kind][name] = sha
    save_store(store)

def get_hash(kind, name):
    store = load_store()
    return store.get(kind, {}).get(name)

def sync_store():
    scripts_dir = os.path.join(DATA_DIR, 'scripts')
    configs_dir = os.path.join(DATA_DIR, 'configs')
    tools_dir = os.path.join(DATA_DIR, 'tools')
    new_store = { 'scripts': {}, 'configs': {}, 'tools': {} }

    def scan_dir(base_dir, include_subdirs=False):
        items = []
        if not os.path.exists(base_dir):
            return items
        if include_subdirs:
            for root, dirs, files in os.walk(base_dir):
                for f in files:
                    full = os.path.join(root, f)
                    rel = os.path.relpath(full, base_dir).replace('\\', '/')
                    items.append((rel, full))
        else:
            for f in os.listdir(base_dir):
                full = os.path.join(base_dir, f)
                if os.path.isfile(full):
                    items.append((f, full))
        return items

    # scripts
    for name, full in scan_dir(scripts_dir, include_subdirs=False):
        try:
            new_store['scripts'][name] = file_sha256(full)
        except Exception:
            pass

    # configs
    for name, full in scan_dir(configs_dir, include_subdirs=False):
        try:
            new_store['configs'][name] = file_sha256(full)
        except Exception:
            pass

    # tools (支持子目录)
    for name, full in scan_dir(tools_dir, include_subdirs=True):
        try:
            new_store['tools'][name] = file_sha256(full)
        except Exception:
            pass

    save_store(new_store)
    return new_store