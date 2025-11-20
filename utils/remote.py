import os
import json
import urllib.request
import urllib.parse

class RemoteRepo:
    def __init__(self, config_path=None):
        base_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data')
        default_path = os.path.join(base_dir, 'remote_config.json')
        self.config_path = config_path or default_path
        self.base_url = None
        self.paths = {
            "scripts_path": "/scripts",
            "configs_path": "/configs",
            "tools_path": "/tools",
            "list_endpoint": "/list",
            "download_endpoint": "/get",
            "upload_endpoint": "/upload",
            "hashes_endpoint": "/hashes",
            "desc_endpoint": "/desc"
        }
        self._load()

    def _load(self):
        try:
            if os.path.exists(self.config_path):
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                self.base_url = data.get('base_url')
                paths = data.get('paths')
                if isinstance(paths, dict):
                    self.paths.update(paths)
        except Exception:
            pass

    def _save(self):
        try:
            data = {
                "base_url": self.base_url,
                "paths": self.paths
            }
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True
        except Exception:
            return False

    def set_base_url(self, url):
        self.base_url = url.rstrip('/')
        return self._save()

    def _build_url(self, kind, endpoint, name=None):
        if kind == 'scripts':
            base = self.paths["scripts_path"].rstrip('/')
        elif kind == 'configs':
            base = self.paths["configs_path"].rstrip('/')
        else:
            base = self.paths["tools_path"].rstrip('/')
        ep = self.paths[endpoint].strip('/')
        if name:
            name = urllib.parse.quote(name)
            return f"{self.base_url}{base}/{ep}?name={name}"
        return f"{self.base_url}{base}/{ep}"

    def list(self, kind):
        if not self.base_url:
            return []
        url = self._build_url(kind, "list_endpoint")
        try:
            with urllib.request.urlopen(url, timeout=10) as resp:
                content = resp.read()
                data = json.loads(content.decode('utf-8'))
                if isinstance(data, list):
                    return data
                return data.get('items', [])
        except Exception:
            return []

    def download(self, kind, name):
        if not self.base_url:
            return None
        url = self._build_url(kind, "download_endpoint", name)
        try:
            with urllib.request.urlopen(url, timeout=15) as resp:
                return resp.read()
        except Exception:
            return None

    def upload(self, kind, name, file_path):
        if not self.base_url:
            return False
        url = self._build_url(kind, "upload_endpoint")
        try:
            with open(file_path, 'rb') as f:
                data = f.read()
            boundary = '----WebKitFormBoundaryFridaRepoX'
            body = []
            body.append(f"--{boundary}\r\n")
            body.append('Content-Disposition: form-data; name="name"\r\n\r\n')
            body.append(f"{name}\r\n")
            body.append(f"--{boundary}\r\n")
            body.append('Content-Disposition: form-data; name="file"; filename="%s"\r\n' % os.path.basename(file_path))
            body.append('Content-Type: application/octet-stream\r\n\r\n')
            body_bytes = ''.join(body).encode('utf-8') + data + ("\r\n--%s--\r\n" % boundary).encode('utf-8')
            req = urllib.request.Request(url, data=body_bytes, method='POST')
            req.add_header('Content-Type', f'multipart/form-data; boundary={boundary}')
            with urllib.request.urlopen(req, timeout=20) as resp:
                code = resp.getcode()
                return 200 <= code < 300
        except Exception:
            return False

    def list_scripts(self):
        return self.list('scripts')

    def list_configs(self):
        return self.list('configs')

    def get_script(self, name):
        return self.download('scripts', name)

    def get_config(self, name):
        return self.download('configs', name)

    def put_script(self, name, file_path):
        return self.upload('scripts', name, file_path)

    def put_config(self, name, file_path):
        return self.upload('configs', name, file_path)

    def list_tools(self):
        return self.list('tools')

    def get_tool(self, name):
        return self.download('tools', name)

    def put_tool(self, name, file_path):
        return self.upload('tools', name, file_path)
    def list_hashes(self, kind):
        if not self.base_url:
            return []

    def get_desc(self, kind, name=None):
        if not self.base_url:
            return ''
        url = self._build_url(kind, "desc_endpoint", name)
        try:
            with urllib.request.urlopen(url, timeout=10) as resp:
                content = resp.read()
                data = json.loads(content.decode('utf-8'))
                return str(data.get('description',''))
        except Exception:
            return ''

    def set_desc(self, kind, name, description):
        if not self.base_url:
            return False
        url = self._build_url(kind, "desc_endpoint")
        try:
            payload = json.dumps({"name": name, "description": description}, ensure_ascii=False).encode('utf-8')
            req = urllib.request.Request(url, data=payload, method='POST')
            req.add_header('Content-Type', 'application/json')
            with urllib.request.urlopen(req, timeout=10) as resp:
                code = resp.getcode()
                return 200 <= code < 300
        except Exception:
            return False
        url = self._build_url(kind, "hashes_endpoint")
        try:
            with urllib.request.urlopen(url, timeout=10) as resp:
                content = resp.read()
                data = json.loads(content.decode('utf-8'))
                if isinstance(data, list):
                    return data
                return []
        except Exception:
            return []