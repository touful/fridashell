import os
import json

class ModuleCommands:
    def do_help(self, arg):
        if not arg:
            print("""
MSF风格Frida工具帮助信息
========================

设备管理命令:
  devices              列出所有可用设备
  use_device <id>      选择并使用设备

进程管理命令:
  ps                   列出选定设备上的所有进程
  attach <name|pid>    附加到指定进程
  spawn_attach <pkg>   启动包并附加

脚本管理命令:
  load_script [path]   加载并执行JS脚本
  load_config          加载当前JS并应用配置
  script_add <path>    添加并加载普通JS脚本
  script_unload <id>   卸载指定已加载脚本
  script_list          列出已加载脚本
  reload_config        重新加载Hook配置文件
  apply_hooks          应用Hook配置
  run_hook             一键执行Hook流程
  trace <Class.method> 追踪指定方法调用
  export [path]        导出追踪事件为JSON
  flags k=v [...]      设置脚本flags参数

远程仓库命令:
  remote_set <url>     设置远程仓库地址
  remote_get           一键拉取远程差异（按哈希对比）
  remote_pull            一键拉取缺失文件

MSF模块化命令:
  show modules         显示可用模块
  use <module>         选择模块
  show options         显示当前模块的选项
  set <k> <v>          设置当前模块选项
  run                  执行当前模块操作
  search <term>        搜索模块、脚本与配置
  detail               查看当前模块详情与示例
  info                 查看当前模块详情与示例
  unset <k>            重置当前模块选项

通用命令:
  help                 显示此帮助信息
  exit 或 quit         退出程序
""")
        else:
            super().do_help(arg)

    def do_show(self, arg):
        parts = arg.split() if arg else []
        if not parts:
            print("[-] 请输入子命令，如: show modules / show options")
            return
        sub = parts[0].lower()
        if sub == 'modules':
            if not self.modules:
                print("[-] 未加载模块配置")
                return
            print("[*] 可用模块:")
            for name, meta in self.modules.items():
                print(f"  - {name}: {meta.get('description','')}")
        elif sub == 'options':
            if not self.current_module:
                print("[-] 当前未选择模块 (use <module>)")
                return
            meta = self.modules.get(self.current_module)
            print(f"[*] 模块 {self.current_module} 的选项:")
            print("{:<16} {:<8} {}".format("Name","Type","Current"))
            print("-"*42)
            state = self.module_state.get(self.current_module, {})
            for opt in meta.get('options', []):
                name = opt.get('name')
                t = opt.get('type')
                cur = state.get(name, opt.get('default'))
                print("{:<16} {:<8} {}".format(name, t, cur))
        else:
            print("[-] 未知show子命令")

    def do_use(self, arg):
        if not arg:
            print("[-] 请输入模块名称")
            return
        name = arg.strip()
        if name not in self.modules:
            print("[-] 模块不存在")
            return
        self.current_module = name
        meta = self.modules[name]
        state = {}
        for opt in meta.get('options', []):
            state[opt.get('name')] = opt.get('default')
        self.module_state[name] = state
        try:
            self.user_config.set('current_module', name)
            self.user_config.set_module_state(name, state)
        except Exception:
            pass
        print(f"[+] 已选择模块: {name}")
        self.do_show('options')

    def do_set(self, arg):
        if not self.current_module:
            print("[-] 请先 use <module>")
            return
        parts = arg.split() if arg else []
        if len(parts) == 1 and '=' in parts[0]:
            kv = parts[0].split('=', 1)
            key, val = kv[0], kv[1]
        elif len(parts) >= 2:
            key, val = parts[0], ' '.join(parts[1:])
        else:
            print("[-] 用法: set <key> <value> 或 set key=value")
            return
        meta = self.modules.get(self.current_module)
        opts = {o['name']: o for o in meta.get('options', [])}
        if key not in opts:
            print("[-] 无效选项")
            return
        t = opts[key].get('type')
        try:
            if t == 'int':
                casted = int(val)
            elif t == 'bool':
                casted = val.lower() in ['true','1','yes','on']
            else:
                casted = val
        except Exception:
            print("[-] 值类型转换失败")
            return
        self.module_state[self.current_module][key] = casted
        try:
            self.user_config.set_module_state(self.current_module, self.module_state[self.current_module])
        except Exception:
            pass
        print(f"[+] 已设置: {key} = {casted}")

    def do_unset(self, arg):
        if not self.current_module:
            print("[-] 请先 use <module>")
            return
        key = (arg or '').strip()
        if not key:
            print("[-] 用法: unset <key>")
            return
        meta = self.modules.get(self.current_module)
        opts = {o['name']: o for o in meta.get('options', [])}
        if key not in opts:
            print("[-] 无效选项")
            return
        default = opts[key].get('default')
        self.module_state[self.current_module][key] = default
        try:
            self.user_config.set_module_state(self.current_module, self.module_state[self.current_module])
        except Exception:
            pass
        print(f"[+] 已重置: {key} = {default}")

    def do_run(self, arg):
        if not self.current_module:
            print("[-] 请先 use <module>")
            return
        name = self.current_module
        state = self.module_state.get(name, {})
        meta = self.modules.get(name, {})
        missing = []
        for opt in meta.get('options', []):
            n = opt.get('name')
            t = opt.get('type')
            v = state.get(n, opt.get('default'))
            if t in ['string'] and (v is None or v == ''):
                missing.append(n)
        if missing:
            print("[-] 缺少必要选项: " + ", ".join(missing))
            print("[*] 请使用: set <key> <value> 或 set key=value")
            return
        try:
            if name == 'device':
                target = state.get('target')
                if not target:
                    print("[-] 请 set target <设备ID或编号>")
                    return
                self.do_use_device(str(target))
            elif name == 'process':
                target = state.get('target')
                if not target:
                    print("[-] 请 set target <进程名或PID>")
                    return
                self.do_attach(str(target))
            elif name == 'script':
                path = state.get('path') or self.js_file_path
                as_main = bool(state.get('as_main', True))
                if as_main:
                    self.do_load_script(path)
                else:
                    self.do_script_add(path)
            elif name == 'hook':
                config_path = state.get('config_path') or self.hook_config_file_path
                try:
                    with open(config_path, 'r', encoding='utf-8') as f:
                        self.hook_config = json.load(f)
                    print(f"[+] 成功加载Hook配置: {config_path} (共{len(self.hook_config)}个配置项)")
                    self.hook_config_file_path = config_path
                    try:
                        self.user_config.set('hook_config_file_path', config_path)
                    except Exception:
                        pass
                except Exception as e:
                    print(f"[-] 加载Hook配置失败: {e}")
                    return
                if not self.script:
                    print("[-] 请先加载主脚本 (use script / run)")
                    return
                flags = {
                    "overload_num_max": int(state.get('overload_num_max', 50000)),
                    "private_enum_flag": bool(state.get('private_enum_flag', True)),
                }
                self.script.exports_sync.setflags(flags)
                result = self.script.exports_sync.updatehookconfig(self.hook_config)
                print(f"[+] Hook配置应用结果: {result}")
            elif name == 'rpc':
                method = state.get('method')
                args = state.get('args')
                if not method:
                    print("[-] 请 set method <RPC方法名>")
                    return
                if not self.script:
                    print("[-] 请先加载主脚本")
                    return
                fn = getattr(self.script.exports_sync, method, None)
                if not fn:
                    print("[-] 未找到RPC方法")
                    return
                if args:
                    try:
                        obj = json.loads(args)
                        r = fn(obj)
                    except Exception:
                        r = fn(args)
                else:
                    r = fn()
                if r is not None:
                    print(f"[+] RPC返回: {r}")
                else:
                    print("[+] RPC已执行")
            elif name == 'remote/base':
                url = state.get('url')
                if not url:
                    print("[-] 请 set url <远程地址>")
                    return
                ok = self.remote.set_base_url(url)
                print("[+] 已设置远程仓库地址" if ok else "[-] 设置远程仓库地址失败")
            elif name == 'remote/list':
                t = str(state.get('type','scripts')).lower()
                items = self.remote.list(t)
                if not items:
                    print("[*] 远程无可用项或无法获取")
                else:
                    print("[*] 远程列表:")
                    for i, n in enumerate(items):
                        desc = self.remote.get_desc(t, n)
                        if desc:
                            print(f"  {i+1}. {n} - {desc}")
                        else:
                            print(f"  {i+1}. {n}")
            elif name == 'remote/get':
                kind = str(state.get('kind','scripts')).lower()
                namev = state.get('name')
                dest = state.get('dest')
                if not namev:
                    print("[-] 请 set name <名称>")
                    return
                data = self.remote.download(kind, namev)
                if not data:
                    print("[-] 获取失败")
                    return
                out = dest or (self.js_file_path if kind=='scripts' else self.hook_config_file_path)
                try:
                    with open(out, 'wb') as f:
                        f.write(data)
                    print(f"[+] 已保存到: {out}")
                    if out == self.js_file_path:
                        with open(out, 'r', encoding='utf-8') as f:
                            self.js_code = f.read()
                    if out == self.hook_config_file_path:
                        with open(out, 'r', encoding='utf-8') as f:
                            self.hook_config = json.load(f)
                except Exception as e:
                    print(f"[-] 保存失败: {e}")
            elif name == 'remote/push':
                kind = str(state.get('kind','scripts')).lower()
                path = state.get('path')
                namev = state.get('name') or (os.path.basename(path) if path else None)
                if not path:
                    print("[-] 请 set path <本地路径>")
                    return
                ok = self.remote.upload(kind, namev, path)
                print("[+] 已上传" if ok else "[-] 上传失败")
            else:
                print("[-] 该模块尚未绑定执行逻辑")
        except Exception as e:
            print(f"[-] 运行模块失败: {e}")

    def do_detail(self, arg):
        if not self.current_module:
            print("[-] 当前未选择模块 (use <module>)")
            return
        meta = self.modules.get(self.current_module, {})
        desc = meta.get('description', '')
        print(f"[*] 模块: {self.current_module}")
        print(f"    描述: {desc}")
        print("    选项:")
        state = self.module_state.get(self.current_module, {})
        for opt in meta.get('options', []):
            n = opt.get('name')
            t = opt.get('type')
            v = state.get(n, opt.get('default'))
            req = '必填' if (t == 'string' and (opt.get('default') in ['', None])) else '可选'
            print(f"      - {n} ({t}, {req}) 当前: {v}")
        print("    示例:")
        if self.current_module == 'remote/base':
            print("      set url=http://127.0.0.1:8000; run")
        elif self.current_module == 'device':
            print("      set target=1; run")
        elif self.current_module == 'process':
            print("      set target=system_server; run")
        elif self.current_module == 'script':
            print("      set path=data\\scripts\\main.js; set as_main=true; run")
        elif self.current_module == 'hook':
            print("      set config_path=data\\configs\\hook_config.json; run")
        elif self.current_module == 'remote/get':
            print("      run")
        elif self.current_module == 'remote/pull':
            print("      run")
        elif self.current_module == 'rpc':
            print("      set method=sslbypass; run")

    def do_info(self, arg):
        self.do_detail(arg)

    def do_search(self, arg):
        term = (arg or '').strip().lower()
        if not term:
            print("[-] 请输入搜索关键字")
            return
        results = {
            'modules': [],
            'local_scripts': [],
            'local_configs': [],
            'hook_items': [],
            'remote_scripts': [],
            'remote_configs': []
        }
        for name, meta in self.modules.items():
            text = (name + ' ' + meta.get('description','')).lower()
            if term in text:
                results['modules'].append(name)
        scripts_dir = os.path.join('data','scripts')
        if os.path.exists(scripts_dir):
            for f in os.listdir(scripts_dir):
                if term in f.lower():
                    results['local_scripts'].append(f)
        configs_dir = os.path.join('data','configs')
        if os.path.exists(configs_dir):
            for f in os.listdir(configs_dir):
                if term in f.lower():
                    results['local_configs'].append(f)
        try:
            with open(self.hook_config_file_path, 'r', encoding='utf-8') as f:
                cfg = json.load(f)
            for it in cfg:
                combined = ('%s.%s %s' % (it.get('class',''), it.get('method',''), it.get('description',''))).lower()
                if term in combined:
                    results['hook_items'].append({'class': it.get('class'), 'method': it.get('method')})
        except Exception:
            pass
        try:
            rs = self.remote.list('scripts')
            for n in rs:
                if term in str(n).lower():
                    results['remote_scripts'].append(n)
        except Exception:
            pass
        try:
            rc = self.remote.list('configs')
            for n in rc:
                if term in str(n).lower():
                    results['remote_configs'].append(n)
        except Exception:
            pass
        print("[*] 搜索结果")
        if results['modules']:
            print("  模块:")
            for n in results['modules']:
                print(f"    - {n}")
        if results['local_scripts']:
            print("  本地脚本:")
            for n in results['local_scripts']:
                print(f"    - {n}")
        if results['local_configs']:
            print("  本地配置:")
            for n in results['local_configs']:
                print(f"    - {n}")
        if results['hook_items']:
            print("  Hook条目:")
            for it in results['hook_items']:
                print(f"    - {it['class']}.{it['method']}")
        if results['remote_scripts']:
            print("  远程脚本:")
            for n in results['remote_scripts']:
                print(f"    - {n}")
        if results['remote_configs']:
            print("  远程配置:")
            for n in results['remote_configs']:
                print(f"    - {n}")