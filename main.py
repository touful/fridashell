#!/usr/bin/env python3
import os
import sys
# 将项目根目录加入sys.path，保证从client入口可加载cli与utils
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from cli.shell import MSFFridaShell

if __name__ == '__main__':
    try:
        shell = MSFFridaShell()
        shell.cmdloop()
    except KeyboardInterrupt:
        print("\n[*] 用户中断，正在退出...")
    except Exception as e:
        print(f"[!] 程序发生未处理的错误: {e}")
