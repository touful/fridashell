import os
import time
import json

class ScriptCommands:
    def do_load_script(self, arg):
        if not self.session:
            print("[-] 请先附加到进程 (attach)")
            return
        script_path = arg if arg else self.js_file_path
        try:
            if arg:
                if not os.path.exists(script_path):
                    print(f"[-] JS脚本文件不存在: {script_path}")
                    return
                with open(script_path, "r", encoding="utf-8") as f:
                    js_code = f.read()
                print(f"[+] 成功加载JS脚本: {script_path}")
                self.js_file_path = script_path
                self.js_code = js_code
                try:
                    self.user_config.set('js_file_path', script_path)
                except Exception:
                    pass
            else:
                js_code = self.js_code
            print("[+] 正在创建脚本...")
            self.script = self.session.create_script(js_code, runtime="v8")
            self.script.on('message', self.on_message)
            print("[+] 正在加载脚本...")
            t1 = time.time()
            self.script.load()
            t2 = time.time()
            print(f"[+] 脚本加载成功! 耗时: {t2-t1:.2f}秒")
            self.loaded_scripts.append({"name": os.path.basename(script_path), "script": self.script})
        except Exception as e:
            print(f"[-] 创建或加载脚本失败: {e}")

    def do_trace(self, arg):
        if not self.script:
            print("[-] 请先加载主脚本 (load_script)")
            return
        s = (arg or '').strip()
        if not s:
            print("[-] 用法: trace <Class.method>")
            return
        if '.' not in s:
            print("[-] 请输入格式: Class.method")
            return
        cls, m = s.rsplit('.', 1)
        try:
            cfg = [{"class": cls, "method": m}]
            self.script.exports_sync.setflags({"overload_num_max": 1000, "private_enum_flag": False})
            r = self.script.exports_sync.updatehookconfig(cfg)
            print(f"[+] trace已应用: {cls}.{m} -> {r}")
        except Exception as e:
            print(f"[-] trace失败: {e}")

    def do_reload_config(self, arg):
        try:
            if os.path.exists(self.hook_config_file_path):
                with open(self.hook_config_file_path, "r", encoding="utf-8") as f:
                    self.hook_config = json.load(f)
                print(f"[+] 成功重新加载Hook配置: {self.hook_config_file_path} (共{len(self.hook_config)}个配置项)")
                try:
                    self.user_config.set('hook_config_file_path', self.hook_config_file_path)
                except Exception:
                    pass
            else:
                print(f"[-] Hook配置文件不存在: {self.hook_config_file_path}")
        except Exception as e:
            print(f"[-] 重新加载Hook配置失败: {e}")

    def do_apply_hooks(self, arg):
        if not self.script:
            print("[-] 请先加载脚本 (load_script)")
            return
        try:
            print("[+] 正在应用Hook配置...")
            self.script.exports_sync.setflags({
                "overload_num_max": 1000,
                "private_enum_flag": False,
            })
            result = self.script.exports_sync.updatehookconfig(self.hook_config)
            print(f"[+] Hook配置应用结果: {result}")
        except Exception as e:
            print(f"[-] 应用Hook配置失败: {e}")

    def do_run_hook(self, arg):
        if not self.device:
            print("[-] 请先选择设备 (use_device)")
            return
        try:
            print("[*] 正在获取进程列表...")
            self.processes = self.device.enumerate_processes()
            self.processes.sort(key=lambda p: p.pid)
        except Exception as e:
            print(f"[-] 获取进程列表失败: {e}")
            return
        print(f"\n[+] 找到 {len(self.processes)} 个进程:")
        print("{:<4} {:<8} {}".format("ID", "PID", "名称"))
        print("-" * 50)
        for i, process in enumerate(self.processes[:20]):
            print("{:<4} {:<8} {}".format(i+1, process.pid, process.name))
        if len(self.processes) > 20:
            print(f"    ... 还有 {len(self.processes) - 20} 个进程")
        try:
            choice = input("\n[?] 请选择进程编号或输入PID: ").strip()
            if not choice:
                print("[-] 未选择进程")
                return
            if choice.isdigit():
                process_index = int(choice) - 1
                if 0 <= process_index < len(self.processes):
                    selected_process = self.processes[process_index]
                else:
                    pid = int(choice)
                    class Process:
                        def __init__(self, pid):
                            self.pid = pid
                            self.name = f"PID_{pid}"
                    selected_process = Process(pid)
            else:
                print("[-] 无效的选择")
                return
            print(f"[+] 正在附加到进程: {selected_process.name} (PID: {selected_process.pid})")
            if self.device.type == 'usb' and self.adb_available:
                from utils.adb import AdbTools, init_frida_server
                if AdbTools and init_frida_server:
                    self.adb_tools = AdbTools(device_id=self.device_id)
                    if not self.frida_initialized:
                        print("[*] 正在初始化frida-server...")
                        init_result = init_frida_server(device_id=self.device_id)
                        if init_result and isinstance(init_result, dict) and not init_result.get('success', False):
                            print(f"[!] frida-server初始化警告: {init_result.get('error', '未知错误')}")
                        else:
                            print("[+] frida-server初始化完成")
                        self.frida_initialized = True
            self.session = self.device.attach(selected_process.pid)
            print(f"[+] 附加成功!")
            device_name = self.device.name if self.device.name else 'unknown'
            process_name = selected_process.name if selected_process.name else 'unknown'
            self.prompt = 'frida(\x1b[32m{}:{}\x1b[0m) > '.format(
                device_name[:10],
                process_name[:10] if len(process_name) <= 10 else process_name[:7] + "..."
            )
            try:
                self.user_config.set('last_process', {'device_id': self.device_id, 'pid': selected_process.pid, 'name': process_name})
            except Exception:
                pass
            if not self.js_code:
                print("[-] JS脚本未加载")
                return
            print("[+] 正在创建脚本...")
            self.script = self.session.create_script(self.js_code, runtime="v8")
            self.script.on('message', self.on_message)
            print("[+] 正在加载脚本...")
            t1 = time.time()
            self.script.load()
            t2 = time.time()
            print(f"[+] 脚本加载成功! 耗时: {t2-t1:.2f}秒")
            self.loaded_scripts.append({"name": os.path.basename(self.js_file_path), "script": self.script})
            if self.hook_config:
                print("[+] 正在应用Hook配置...")
                self.script.exports_sync.setflags({
                    "overload_num_max": 1000,
                "private_enum_flag": False,
                })
                result = self.script.exports_sync.updatehookconfig(self.hook_config)
                print(f"[+] Hook配置应用结果: {result}")
            else:
                print("[-] 未加载Hook配置")
            print("[+] Hook已就绪，按Ctrl+C停止")
        except KeyboardInterrupt:
            print("\n[!] 用户中断")
        except Exception as e:
            print(f"[-] 执行过程中出错: {e}")

    def on_message(self, message, data):
        try:
            if message['type'] == 'send':
                payload = message['payload']
                try:
                    if isinstance(payload, dict) and 'method' in payload:
                        ts = int(time.time()*1000)
                        if not hasattr(self, 'trace_events'):
                            self.trace_events = []
                        self.trace_events.append({"ts": ts, **payload})
                    else:
                        print(f"[JS] {payload}")
                except Exception:
                    print(f"[JS] {payload}")
            elif message['type'] == 'error':
                print(f"[ERROR] {message['description']}")
                print(f"  -> {message['stack']}")
            else:
                print(f"[MSG] {message}")
        except Exception as e:
            print(f"[-] 处理消息时出错: {e}")

    def do_load_config(self, arg):
        if not self.session:
            print("[-] 请先附加到进程 (attach)")
            return
        if not self.js_code:
            print("[-] JS脚本未加载")
            return
        try:
            self.script = self.session.create_script(self.js_code, runtime="v8")
            self.script.on('message', self.on_message)
            t1 = time.time()
            self.script.load()
            t2 = time.time()
            print(f"[+] 脚本加载成功! 耗时: {t2-t1:.2f}秒")
            self.loaded_scripts.append({"name": os.path.basename(self.js_file_path), "script": self.script})
            self.script.exports_sync.setflags({
                "overload_num_max": 1000,
                "private_enum_flag": False,
            })
            result = self.script.exports_sync.updatehookconfig(self.hook_config)
            print(f"[+] Hook配置应用结果: {result}")
        except Exception as e:
            print(f"[-] 创建或加载脚本失败: {e}")

    def do_script_add(self, arg):
        if not self.session:
            print("[-] 请先附加到进程 (attach)")
            return
        if not arg:
            print("[-] 请提供脚本路径")
            return
        script_path = arg.strip()
        if not os.path.exists(script_path):
            print(f"[-] JS脚本文件不存在: {script_path}")
            return
        try:
            with open(script_path, 'r', encoding='utf-8') as f:
                code = f.read()
            s = self.session.create_script(code, runtime="v8")
            s.on('message', self.on_message)
            t1 = time.time()
            s.load()
            t2 = time.time()
            name = os.path.basename(script_path)
            self.loaded_scripts.append({"name": name, "script": s})
            print(f"[+] 脚本已加载: {name} 耗时: {t2-t1:.2f}秒")
        except Exception as e:
            print(f"[-] 加载脚本失败: {e}")

    def do_script_unload(self, arg):
        if not arg:
            print("[-] 请提供脚本编号或名称")
            return
        idx = None
        if arg.isdigit():
            i = int(arg) - 1
            if 0 <= i < len(self.loaded_scripts):
                idx = i
        else:
            for i, item in enumerate(self.loaded_scripts):
                if item["name"] == arg:
                    idx = i
                    break
        if idx is None:
            print("[-] 未找到指定脚本")
            return
        try:
            item = self.loaded_scripts.pop(idx)
            item["script"].unload()
            print(f"[+] 已卸载脚本: {item['name']}")
        except Exception as e:
            print(f"[-] 卸载脚本失败: {e}")

    def do_script_list(self, arg):
        if not self.loaded_scripts:
            print("[*] 当前无已加载脚本")
            return
        print("[*] 已加载脚本:")
        print("{:<4} {}".format("ID", "名称"))
        print("-" * 40)
        for i, item in enumerate(self.loaded_scripts):
            print("{:<4} {}".format(i+1, item["name"]))

    def do_call_rpc(self, arg):
        if not self.script:
            print("[-] 请先加载主脚本")
            return
        if not arg:
            print("[-] 请提供RPC方法名")
            return
        parts = arg.split()
        name = parts[0]
        params = parts[1:]
        try:
            fn = getattr(self.script.exports_sync, name)
        except Exception:
            print("[-] 未找到RPC方法")
            return
        try:
            if not params:
                r = fn()
            else:
                if len(params) == 1:
                    p = params[0]
                    try:
                        obj = json.loads(p)
                        r = fn(obj)
                    except Exception:
                        r = fn(p)
                else:
                    r = fn(*params)
            if r is not None:
                print(f"[+] RPC返回: {r}")
            else:
                print("[+] RPC已执行")
        except Exception as e:
            print(f"[-] RPC执行失败: {e}")

    def do_export(self, arg):
        p = (arg or '').strip() or os.path.join('data','logs','trace.json')
        try:
            ev = getattr(self, 'trace_events', [])
            d = os.path.dirname(p)
            if d and not os.path.exists(d):
                os.makedirs(d)
            with open(p, 'w', encoding='utf-8') as f:
                json.dump(ev, f, ensure_ascii=False, indent=2)
            print(f"[+] 已导出: {p} 共{len(ev)}条")
        except Exception as e:
            print(f"[-] 导出失败: {e}")

    def do_flags(self, arg):
        if not self.script:
            print("[-] 请先加载主脚本 (load_script)")
            return
        s = (arg or '').strip()
        if not s:
            print("[-] 用法: flags k=v [k=v ...]")
            return
        try:
            pairs = {}
            parts = s.split()
            for it in parts:
                if '=' in it:
                    k, v = it.split('=', 1)
                    if v.isdigit():
                        pairs[k] = int(v)
                    elif v.lower() in ['true','false']:
                        pairs[k] = v.lower() == 'true'
                    else:
                        pairs[k] = v
            self.script.exports_sync.setflags(pairs)
            print(f"[+] 已设置flags: {pairs}")
        except Exception as e:
            print(f"[-] 设置flags失败: {e}")