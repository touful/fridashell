import logging
import os
from datetime import datetime

# 定义日志级别
LOG_LEVELS = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL
}

# 添加debug模式变量，可以通过环境变量或直接设置来控制
DEBUG_MODE = os.environ.get('FRIDA_DEBUG', 'false').lower() == 'true'


class UnifiedLogger:
    """
    统一的日志工具类，支持同时输出到控制台和文件
    """
    _instance = None
    _initialized = False

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(UnifiedLogger, cls).__new__(cls)
        return cls._instance

    def __init__(self):
        if not self._initialized:
            # 创建日志目录
            base_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "data", "logs")
            log_dir = base_dir
            if not os.path.exists(log_dir):
                os.makedirs(log_dir)

            # 日志文件路径
            log_file = os.path.join(log_dir, f"frida_server_{datetime.now().strftime('%Y%m%d')}.log")

            # 创建logger
            self.logger = logging.getLogger("FridaServer")
            self.logger.setLevel(logging.DEBUG)

            # 避免重复添加handler
            if not self.logger.handlers:
                # 创建文件handler
                file_handler = logging.FileHandler(log_file, encoding='utf-8')
                file_handler.setLevel(logging.DEBUG)

                # 创建控制台handler
                console_handler = logging.StreamHandler()
                # 根据debug模式设置控制台日志级别
                console_handler.setLevel(logging.DEBUG if DEBUG_MODE else logging.WARNING)

                # 创建formatter，使用%(pathname)s和%(lineno)d显示调用位置
                # 启用堆栈信息以便显示调用位置
                formatter = logging.Formatter(
                    '[%(asctime)s] [%(levelname)s] [%(filename)s:%(lineno)d] %(message)s',
                    datefmt='%Y-%m-%d %H:%M:%S'
                )

                # 设置formatter
                file_handler.setFormatter(formatter)
                console_handler.setFormatter(formatter)

                # 添加handler到logger
                self.logger.addHandler(file_handler)
                self.logger.addHandler(console_handler)

                # 启用堆栈信息以便显示调用位置
                self.logger.propagate = False

            self._initialized = True

    def debug(self, message):
        """输出DEBUG级别日志"""
        # 只有在debug模式下才输出debug日志到控制台，但始终写入文件
        self.logger.debug(message, stacklevel=2)

    def info(self, message):
        """输出INFO级别日志"""
        self.logger.info(message, stacklevel=2)

    def warning(self, message):
        """输出WARNING级别日志"""
        self.logger.warning(message, stacklevel=2)

    def error(self, message):
        """输出ERROR级别日志"""
        self.logger.error(message, stacklevel=2)

    def critical(self, message):
        """输出CRITICAL级别日志"""
        self.logger.critical(message, stacklevel=2)


# 创建全局日志实例
logger = UnifiedLogger()


def get_logger():
    """
    获取全局日志实例
    """
    return logger


def set_debug_mode(debug_mode):
    """
    设置调试模式

    Args:
        debug_mode (bool): True表示启用调试模式，False表示禁用
    """
    global DEBUG_MODE
    DEBUG_MODE = debug_mode

    # 更新已存在的logger实例的控制台handler级别
    if logger.logger.handlers:
        for handler in logger.logger.handlers:
            # 只更新控制台handler的级别
            if isinstance(handler, logging.StreamHandler) and not isinstance(handler, logging.FileHandler):
                handler.setLevel(logging.DEBUG if DEBUG_MODE else logging.INFO)