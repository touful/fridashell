import subprocess
import os
import sys
import json
from utils.logger import get_logger

logger = get_logger()

DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data')
ADB_PATH_CANDIDATES = [
    os.path.join(DATA_DIR, 'tools','adb','adb.exe'),
    os.path.join(os.path.dirname(__file__), 'tools','adb','adb.exe')
]
ADB_PATH = next((p for p in ADB_PATH_CANDIDATES if os.path.exists(p)), ADB_PATH_CANDIDATES[-1])
logger.info(f"ADB工具路径: {ADB_PATH}")
TIMEOUT=10
class AdbTools:
    """
    ADB工具类
    """
    def __init__(self, device_id=None):
        self.device_id = device_id
        # 打印设备ID
        logger.info(f"初始化AdbTools，设备ID: {self.device_id}")
        
    def _run_adb_command(self, cmd, use_su=True):
        """
        执行ADB命令的通用方法，支持失败后重试（不使用su）
        Args:
            cmd: 要执行的命令列表
            use_su: 是否使用su -c参数
        Returns:
            subprocess.CompletedProcess对象
        """
        logger.info(f"执行命令: {' '.join(cmd)}")
        result = subprocess.run(
            cmd,
            cwd=os.path.dirname(ADB_PATH),
            capture_output=True,
            text=True,
            timeout=TIMEOUT,
            encoding='utf-8'
        )
        
        # 如果命令执行失败且使用了su，则尝试不使用su重新执行
        if result.returncode != 0 and use_su:
            logger.warning(f"命令执行失败，尝试不使用su重新执行: {' '.join(cmd)}")
            # 移除su -c参数，但保留其他命令部分
            retry_cmd = []
            i = 0
            while i < len(cmd):
                if cmd[i] == 'su -c':
                    # 跳过'su -c'
                    i += 1
                else:
                    retry_cmd.append(cmd[i])
                    i += 1
                        
            logger.info(f"重试命令: {' '.join(retry_cmd)}")
            result = subprocess.run(
                retry_cmd,
                cwd=os.path.dirname(ADB_PATH),
                capture_output=True,
                text=True,
                timeout=TIMEOUT,
                encoding='utf-8'
            )
        
        return result
    
    def get_device_architecture(self):
        """
        获取设备架构信息
        Args:
            device_id: 设备ID（可选）
        Returns:
            str: 设备架构名称 ('arm', 'arm64', 'x86', 'x86_64') 或 None（如果无法确定）
        """
        try:
            logger.info(f"获取设备架构: {self.device_id}")
            # 直接使用getprop命令获取设备架构，不使用shell
            if self.device_id:
                cmd = [ADB_PATH, '-s', self.device_id, 'shell', 'getprop', 'ro.product.cpu.abi']
            else:
                cmd = [ADB_PATH, 'shell', 'getprop', 'ro.product.cpu.abi']
                
            result = self._run_adb_command(cmd, use_su=False)
            
            if result.returncode != 0:
                logger.error(f"获取设备架构失败: {result.stderr}")
                return None
            arch = result.stdout.strip()
            logger.info(f"设备架构: {arch}")
            if 'arm64' in arch:
                return 'arm64'
            elif 'armeabi' in arch or 'arm' in arch:
                return 'arm'
            elif 'x86_64' in arch:
                return 'x86_64'
            elif 'x86' in arch:
                return 'x86'
            else:
                return None
        except Exception as e:
            logger.error(f"获取设备架构时出错: {str(e)}")
            return None
            
    def get_adb_devices(self):
        try:
            logger.debug(f"执行命令: {ADB_PATH} devices")
            result = subprocess.run(
                [ADB_PATH, 'devices'],
                cwd=os.path.dirname(ADB_PATH),
                capture_output=True,
                text=True,
                timeout=TIMEOUT,  # 设置10秒超时
                encoding='utf-8'
            )
            if result.returncode != 0:
                logger.error(f"ADB命令执行失败: {result.stderr}")
                return {
                    "success": False,
                    "error": f"ADB命令执行失败: {result.stderr}"
                }
            devices = []
            lines = result.stdout.strip().split('\n')
            for i in range(1, len(lines)):
                line = lines[i].strip()
                if line and not line.startswith('*') and 'device' in line:
                    parts = line.split()
                    if len(parts) > 0:
                        self.device_id = parts[0]
                        if self.device_id:
                            devices.append(self.device_id)
            logger.info(f"找到 {len(devices)} 个ADB设备")
            return {
                "success": True,
                "devices": devices
            }
        except Exception as e:
            logger.error(f"获取ADB设备列表时出错: {str(e)}")
            return {
                "success": False,
                "error": f"获取ADB设备列表时出错: {str(e)}"
            }

    def reinstall_frida_server(self):
        """
        重新安装frida-server
        Args:
            device_id: 设备ID（可选）
        Returns:
            dict: 包含成功状态和结果信息的字典
        """
        try:
            arch = self.get_device_architecture()
            if not arch:
                logger.error("无法获取设备架构信息")
                return {
                    "success": False,
                    "error": "无法获取设备架构信息"
                }
            frida_server_map = {
                'arm': 'rs-arm',
                'arm64': 'rs-arm64',
                'x86': 'rs-x86',
                'x86_64': 'rs-x86_64'
            }
            frida_server_filename = frida_server_map.get(arch)
            if not frida_server_filename:
                logger.error(f"不支持的设备架构: {arch}")
                return {
                    "success": False,
                    "error": f"不支持的设备架构: {arch}"
                }

            frida_server_candidates = [
                os.path.join(DATA_DIR, 'tools','rsserver', frida_server_filename),
                os.path.join(os.path.dirname(__file__), 'tools','rsserver', frida_server_filename)
            ]
            frida_server_path = next((p for p in frida_server_candidates if os.path.exists(p)), frida_server_candidates[-1])
            remote_server_name = f'touful-{arch}'
            remote_server_path = f'/data/local/tmp/{remote_server_name}'
            logger.info(f"frida-server文件路径: {frida_server_path}")
            
            # 检查设备上是否已存在frida-server
            if self.device_id:
                check_cmd = [ADB_PATH, '-s', self.device_id, 'shell', 'su -c', f'ls {remote_server_path}']
            else:
                check_cmd = [ADB_PATH, 'shell', 'su -c', f'ls {remote_server_path}']
                
            check_result = self._run_adb_command(check_cmd, use_su=True)
            
            # 如果frida-server不存在，则推送
            if check_result.returncode != 0 or "No such file" in check_result.stdout:
                if self.device_id:
                    push_cmd = [ADB_PATH, '-s', self.device_id, 'push', frida_server_path, remote_server_path]
                else:
                    push_cmd = [ADB_PATH, 'push', frida_server_path, remote_server_path]
                logger.debug(f"推送frida-server到设备: {push_cmd}")
                push_result = subprocess.run(
                    push_cmd,
                    cwd=os.path.dirname(ADB_PATH),
                    capture_output=True,
                    text=True,
                    timeout=TIMEOUT*2,  # 推送文件可能需要更长时间
                    encoding='utf-8'  # 指定编码为utf-8
                )
                if push_result.returncode != 0:
                    logger.error(f"推送frida-server失败: {push_result.stderr}")
                    return {
                        "success": False,
                        "error": f"推送frida-server失败: {push_result.stderr}"
                    }
            
            # 设置文件权限为777
            if self.device_id:
                chmod_cmd = [ADB_PATH, '-s', self.device_id, 'shell', 'su -c',
                             f'chmod 777 {remote_server_path}']
            else:
                chmod_cmd = [ADB_PATH, 'shell', 'su -c', f'chmod 777 {remote_server_path}']
                
            chmod_result = self._run_adb_command(chmod_cmd, use_su=True)
            
            if chmod_result.returncode != 0:
                logger.error(f"设置frida-server权限失败: {chmod_result.stderr}")
                return {
                    "success": False,
                    "error": f"设置frida-server权限失败: {chmod_result.stderr}"
                }
            
            # 杀掉可能正在运行的frida-server进程
            if self.device_id:
                kill_cmd = [ADB_PATH, '-s', self.device_id, 'shell', 'su -c', f'pkill {remote_server_name}']
            else:
                kill_cmd = [ADB_PATH, 'shell', 'su -c', f'pkill {remote_server_name}']
                
            self._run_adb_command(kill_cmd, use_su=True)
            
            # 等待一段时间确保进程已终止
            import time
            time.sleep(1)
            
            # 启动frida-server，使用绝对路径调用
            # 尝试以root启动；失败则回退非root启动
            if self.device_id:
                su_cmd = [ADB_PATH, '-s', self.device_id, 'shell', 'su -c', f"sh -c '{remote_server_path} >/dev/null 2>&1 &'"]
                fallback_cmd = [ADB_PATH, '-s', self.device_id, 'shell', 'sh', '-c', f"{remote_server_path} >/dev/null 2>&1 &"]
            else:
                su_cmd = [ADB_PATH, 'shell', 'su -c', f"sh -c '{remote_server_path} >/dev/null 2>&1 &'"]
                fallback_cmd = [ADB_PATH, 'shell', 'sh', '-c', f"{remote_server_path} >/dev/null 2>&1 &"]

            start_result = self._run_adb_command(su_cmd, use_su=True)
            if start_result.returncode != 0:
                logger.warning("root启动失败，尝试非root启动frida-server")
                start_result = self._run_adb_command(fallback_cmd, use_su=False)
                if start_result.returncode != 0:
                    logger.error(f"启动frida-server失败: {start_result.stderr}")
                    return {
                        "success": False,
                        "error": f"启动frida-server失败: {start_result.stderr}"
                    }

            # 等待启动
            time.sleep(2)
            logger.info(f"frida-server({arch})已在设备 {self.device_id or '默认设备'} 上成功安装并启动")
            return {
                "success": True,
                "message": f"frida-server({arch})已在设备 {self.device_id or '默认设备'} 上成功安装并启动"
            }
        except Exception as e:
            logger.error(f"重新安装frida-server时出错: {str(e)}")
            return {
                "success": False,
                "error": f"重新安装frida-server时出错: {str(e)}"
            }
            
    def clear_debug_settings(self):
        """
        清除安卓设备调试设置
        """
        try:
            if self.device_id:
                cmd = [ADB_PATH, '-s', self.device_id, 'shell', 'su -c', 'am clear-debug-app']
            else:
                cmd = [ADB_PATH, 'shell', 'su -c', 'am clear-debug-app']
                
            result = self._run_adb_command(cmd, use_su=True)
            
            if result.returncode != 0:
                logger.error(f"ADB命令执行失败: {result.stderr}")
                return {
                    "success": False,
                    "error": f"ADB命令执行失败: {result.stderr}"
                }
            logger.info(f"成功清除设备 {self.device_id or '默认设备'} 的调试设置")
            return {
                "success": True,
                "message": f"成功清除设备 {self.device_id or '默认设备'} 的调试设置"
            }
        except Exception as e:
            logger.error(f"清除调试设置时出错: {str(e)}")
            return {
                "success": False,
                "error": f"清除调试设置时出错: {str(e)}"
            }
            
def init_frida_server(device_id=None):
    if device_id:
        adb_tools = AdbTools(device_id=device_id)
        clear = adb_tools.clear_debug_settings()
        install = adb_tools.reinstall_frida_server()
        success = bool(clear.get('success')) and bool(install.get('success'))
        return {
            "success": success,
            "clear": clear,
            "install": install
        }
    else:
        return AdbTools(device_id=device_id).get_adb_devices()

if __name__ == "__main__":
    tmp=init_frida_server()
    print(tmp)