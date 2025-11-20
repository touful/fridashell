import frida
from utils.adb import AdbTools, init_frida_server

class DeviceCommands:
    def do_devices(self, arg):
        print("[*] 正在获取设备列表...")
        manager = frida.get_device_manager()
        devices = manager.enumerate_devices()
        if not devices:
            print("[-] 未找到任何设备")
            return
        print("\n[*] 可用设备:")
        print("{:<3} {:<20} {:<35} {}".format("ID", "类型", "名称", "ID"))
        print("-" * 70)
        for i, device in enumerate(devices):
            print("{:<3} {:<20} {:<35} {}".format(i+1, device.type, device.name, device.id))

    def do_use_device(self, arg):
        if not arg:
            print("[-] 请提供设备ID或编号")
            return
        manager = frida.get_device_manager()
        devices = manager.enumerate_devices()
        if not devices:
            print("[-] 未找到任何设备")
            return
        try:
            idx = int(arg) - 1
            if 0 <= idx < len(devices):
                self.device = devices[idx]
                self.device_id = self.device.id
            else:
                for device in devices:
                    if device.id == arg:
                        self.device = device
                        self.device_id = device.id
                        break
                else:
                    print("[-] 无效的设备ID或编号")
                    return
            print(f"[+] 已选择设备: {self.device.name} ({self.device.id})")
            device_name = self.device.name if self.device.name else 'unknown'
            self.prompt = 'frida(\x1b[32m{}\x1b[0m) > '.format(device_name[:15])
            if self.device.type == 'usb' and self.adb_available:
                if AdbTools and init_frida_server:
                    self.adb_tools = AdbTools(device_id=self.device_id)
                    if not self.frida_initialized:
                        init_result = init_frida_server(device_id=self.device_id)
                        if init_result and isinstance(init_result, dict) and not init_result.get('success', False):
                            print(f"[!] frida-server初始化警告: {init_result.get('error', '未知错误')}")
                        else:
                            print("[+] frida-server初始化完成")
                        self.frida_initialized = True
            try:
                self.user_config.set('device_id', self.device_id)
            except Exception:
                pass
        except ValueError:
            for device in devices:
                if device.id == arg:
                    self.device = device
                    self.device_id = device.id
                    break
            else:
                print("[-] 无效的设备ID或编号")
                return
            print(f"[+] 已选择设备: {self.device.name} ({self.device.id})")
            device_name = self.device.name if self.device.name else 'unknown'
            self.prompt = 'frida(\x1b[32m{}\x1b[0m) > '.format(device_name[:15])
            if self.device.type == 'usb' and self.adb_available:
                if AdbTools and init_frida_server:
                    self.adb_tools = AdbTools(device_id=self.device_id)
                    if not self.frida_initialized:
                        init_result = init_frida_server(device_id=self.device_id)
                        if init_result and isinstance(init_result, dict) and not init_result.get('success', False):
                            print(f"[!] frida-server初始化警告: {init_result.get('error', '未知错误')}")
                        else:
                            print("[+] frida-server初始化完成")
                        self.frida_initialized = True

    def do_ps(self, arg):
        if not self.device:
            print("[-] 请先选择设备 (use_device)")
            return
        print("[*] 正在获取进程列表...")
        try:
            self.processes = self.device.enumerate_processes()
            print(f"\n[+] 找到 {len(self.processes)} 个进程:")
            print("{:<4} {:<8} {}".format("ID", "PID", "名称"))
            print("-" * 50)
            self.processes.sort(key=lambda p: p.pid)
            for i, process in enumerate(self.processes):
                print("{:<4} {:<8} {}".format(i+1, process.pid, process.name))
        except Exception as e:
            print(f"[-] 获取进程列表失败: {e}")

    def do_attach(self, arg):
        if not self.device:
            print("[-] 请先选择设备 (use_device)")
            return
        if not arg:
            print("[-] 请提供进程名或PID")
            return
        try:
            if not self.processes:
                self.processes = self.device.enumerate_processes()
                self.processes.sort(key=lambda p: p.pid)
            if arg.isdigit():
                pid = int(arg)
                for process in self.processes:
                    if process.pid == pid:
                        selected_process = process
                        break
                else:
                    class Process:
                        def __init__(self, pid):
                            self.pid = pid
                            self.name = f"PID_{pid}"
                    selected_process = Process(pid)
            else:
                for process in self.processes:
                    if process.name == arg:
                        selected_process = process
                        break
                else:
                    print(f"[-] 未找到名为 '{arg}' 的进程")
                    return
            print(f"[+] 正在附加到进程: {selected_process.name} (PID: {selected_process.pid})")
            if self.device.type == 'usb' and self.adb_available:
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
        except Exception as e:
            print(f"[-] 附加到进程失败: {e}")

    def do_spawn_attach(self, arg):
        if not self.device:
            print("[-] 请先选择设备 (use_device)")
            return
        pkg = (arg or '').strip()
        if not pkg:
            print("[-] 用法: spawn_attach <package>")
            return
        try:
            pid = self.device.spawn([pkg])
            self.session = self.device.attach(pid)
            self.device.resume(pid)
            print(f"[+] 已spawn并附加: {pkg} (PID: {pid})")
            device_name = self.device.name if self.device.name else 'unknown'
            process_name = pkg
            self.prompt = 'frida(\x1b[32m{}:{}\x1b[0m) > '.format(
                device_name[:10],
                process_name[:10] if len(process_name) <= 10 else process_name[:7] + "..."
            )
            try:
                self.user_config.set('last_process', {'device_id': self.device_id, 'pid': pid, 'name': process_name})
            except Exception:
                pass
        except Exception as e:
            print(f"[-] spawn_attach失败: {e}")