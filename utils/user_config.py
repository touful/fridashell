import os
import json

class UserConfig:
    def __init__(self, path=None):
        base_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data')
        self.path = path or os.path.join(base_dir, 'user_config.json')
        self.data = {}
        d = os.path.dirname(self.path)
        if d and not os.path.exists(d):
            os.makedirs(d)

    def load(self):
        try:
            if os.path.exists(self.path):
                with open(self.path, 'r', encoding='utf-8') as f:
                    self.data = json.load(f)
        except Exception:
            self.data = {}
        return self.data

    def save(self):
        try:
            with open(self.path, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
            return True
        except Exception:
            return False

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value):
        self.data[key] = value
        return self.save()

    def get_module_state(self, name):
        mods = self.data.get('module_state', {})
        return mods.get(name, {})

    def set_module_state(self, name, state):
        mods = self.data.get('module_state', {})
        mods[name] = state
        self.data['module_state'] = mods
        return self.save()