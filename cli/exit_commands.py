class ExitCommands:
    def do_exit(self, arg):
        print("[*] 正在清理资源...")
        if self.session:
            try:
                self.session.detach()
                print("[+] 已分离进程")
            except:
                pass
        print("[*] 再见!")
        return True

    def do_quit(self, arg):
        return self.do_exit(arg)

    def do_EOF(self, arg):
        print("")
        return self.do_exit(arg)