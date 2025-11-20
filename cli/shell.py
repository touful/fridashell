import frida
import json
import os
import cmd
from utils.remote import RemoteRepo
from utils.user_config import UserConfig
from cli.device_commands import DeviceCommands
from cli.script_commands import ScriptCommands
from cli.remote_commands import RemoteCommands
from cli.module_commands import ModuleCommands
from cli.exit_commands import ExitCommands

DEFAULT_JS_FILE = r"data\scripts\main.js"
DEFAULT_HOOK_CONFIG_FILE = r"data\configs\hook_config.json"
DEFAULT_LOG_FILE = r"data\logs\hook.log"
MODULE_CONFIG_FILE = r"data\configs\modules.json"

class MSFFridaShell(DeviceCommands, ScriptCommands, RemoteCommands, ModuleCommands, ExitCommands, cmd.Cmd):
    intro = """
    =[ Frida Hook Framework ]=
    + -- --=[ Based on Frida v{} ]=
    + -- --=[ {} hooks ready ]=
    """.format(frida.__version__, 0)
    prompt = 'frida(\x1b[36mno device\x1b[0m) > '

    def __init__(self):
        super().__init__()
        self.device = None
        self.device_id = None
        self.session = None
        self.script = None
        self.loaded_scripts = []
        self.processes = []
        self.adb_tools = None
        self.hook_config = []
        self.js_code = ""
        self.js_file_path = DEFAULT_JS_FILE
        self.hook_config_file_path = DEFAULT_HOOK_CONFIG_FILE
        self.remote = RemoteRepo()
        self.frida_initialized = False
        self.modules = {}
        self.current_module = None
        self.module_state = {}
        self.user_config = UserConfig()
        self.adb_available = True
        self.load_scripts()
        self.load_module_configs()
        self.load_user_config()

    def load_scripts(self):
        try:
            if os.path.exists(self.js_file_path):
                with open(self.js_file_path, "r", encoding="utf-8") as f:
                    self.js_code = f.read()
                print(f"[+] 成功加载JS脚本: {self.js_file_path}")
            else:
                fallback = r"js\main.js"
                if os.path.exists(fallback):
                    with open(fallback, "r", encoding="utf-8") as f:
                        self.js_code = f.read()
                    self.js_file_path = fallback
                    print(f"[+] 使用备用JS脚本: {self.js_file_path}")
                else:
                    print(f"[-] JS脚本文件不存在: {self.js_file_path}")
        except Exception as e:
            print(f"[-] 加载JS脚本失败: {e}")
        try:
            if os.path.exists(self.hook_config_file_path):
                with open(self.hook_config_file_path, "r", encoding="utf-8") as f:
                    self.hook_config = json.load(f)
                print(f"[+] 成功加载Hook配置: {self.hook_config_file_path} (共{len(self.hook_config)}个配置项)")
            else:
                fallback_cfg = r"hook_config.json"
                if os.path.exists(fallback_cfg):
                    with open(fallback_cfg, "r", encoding="utf-8") as f:
                        self.hook_config = json.load(f)
                    self.hook_config_file_path = fallback_cfg
                    print(f"[+] 使用备用Hook配置: {self.hook_config_file_path} (共{len(self.hook_config)}个配置项)")
                else:
                    print(f"[-] Hook配置文件不存在: {self.hook_config_file_path}")
        except Exception as e:
            print(f"[-] 加载Hook配置失败: {e}")

    def load_module_configs(self):
        try:
            if os.path.exists(MODULE_CONFIG_FILE):
                with open(MODULE_CONFIG_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                mods = data.get('modules', [])
                for m in mods:
                    name = m.get('name')
                    if not name:
                        continue
                    self.modules[name] = {'description': m.get('description', ''), 'options': m.get('options', [])}
                print(f"[+] 已加载模块配置: {len(self.modules)} 个模块")
            else:
                print(f"[-] 模块配置文件不存在: {MODULE_CONFIG_FILE}")
        except Exception as e:
            print(f"[-] 加载模块配置失败: {e}")

    def load_user_config(self):
        cfg = self.user_config.load()
        try:
            dev_id = cfg.get('device_id')
            if dev_id:
                manager = frida.get_device_manager()
                devices = manager.enumerate_devices()
                for device in devices:
                    if device.id == dev_id:
                        self.device = device
                        self.device_id = device.id
                        device_name = self.device.name if self.device.name else 'unknown'
                        self.prompt = 'frida(\x1b[32m{}\x1b[0m) > '.format(device_name[:15])
                        break
            cur = cfg.get('current_module')
            if cur and cur in self.modules:
                self.current_module = cur
                st = self.user_config.get_module_state(cur)
                if st:
                    self.module_state[cur] = st
            url = cfg.get('remote_base_url')
            if url:
                self.remote.set_base_url(url)
            jp = cfg.get('js_file_path')
            if jp and os.path.exists(jp):
                with open(jp, 'r', encoding='utf-8') as f:
                    self.js_code = f.read()
                self.js_file_path = jp
                print(f"[*] 上次JS脚本: {self.js_file_path}")
            hp = cfg.get('hook_config_file_path')
            if hp and os.path.exists(hp):
                with open(hp, 'r', encoding='utf-8') as f:
                    self.hook_config = json.load(f)
                self.hook_config_file_path = hp
                print(f"[*] 上次Hook配置: {self.hook_config_file_path} (共{len(self.hook_config)}个配置项)")
            lp = cfg.get('last_process')
            if lp:
                n = lp.get('name') or 'unknown'
                p = lp.get('pid')
                print(f"[*] 上次进程: {n} (PID: {p})")
        except Exception:
            pass