import os
import json
from utils.hash_store import load_store, save_store, set_hash, file_sha256, sync_store

class RemoteCommands:
    def do_remote_set(self, arg):
        if not arg:
            print("[-] 请提供远程仓库URL")
            return
        url = arg.strip()
        ok = self.remote.set_base_url(url)
        if ok:
            print("[+] 已设置远程仓库地址")
            try:
                self.user_config.set('remote_base_url', url)
            except Exception:
                pass
        else:
            print("[-] 设置远程仓库地址失败")

    def do_remote_pull(self, arg):
        url = getattr(self.remote, 'base_url', None)
        if not url:
            print("[-] 尚未设置远程仓库地址 (remote_set <url>)")
            return
        kinds = ['scripts','configs','tools']
        pulled = { 'scripts': [], 'configs': [], 'tools': [] }
        skipped = { 'scripts': [], 'configs': [], 'tools': [] }
        for kind in kinds:
            items = self.remote.list(kind)
            if not items:
                continue
            for name in items:
                try:
                    if kind == 'scripts':
                        dest = os.path.join('data','scripts', name)
                    elif kind == 'configs':
                        dest = os.path.join('data','configs', name)
                    else:
                        dest = os.path.join('data','tools', name)
                    dest_dir = os.path.dirname(dest)
                    if dest_dir and not os.path.exists(dest_dir):
                        os.makedirs(dest_dir)
                    if os.path.exists(dest):
                        # 已存在则跳过
                        skipped[kind].append(name)
                        # 若未记录哈希则记录一次
                        try:
                            sha = file_sha256(dest)
                            set_hash(kind, name, sha)
                        except Exception:
                            pass
                        continue
                    data = self.remote.download(kind, name)
                    if not data:
                        continue
                    with open(dest, 'wb') as f:
                        f.write(data)
                    try:
                        sha = file_sha256(dest)
                        set_hash(kind, name, sha)
                    except Exception:
                        pass
                    pulled[kind].append(name)
                except Exception:
                    continue
        # 输出摘要
        def fmt(kind):
            return f"{kind}: 下载 {len(pulled[kind])}，跳过 {len(skipped[kind])}"
        print("[+] pull完成")
        print("    " + fmt('scripts'))
        print("    " + fmt('configs'))
        print("    " + fmt('tools'))

    def do_remote_desc(self, arg):
        parts = (arg or '').split()
        if not parts:
            print("[-] 用法: remote_desc <scripts|configs|tools> [name]")
            return
        kind = parts[0].lower()
        name = parts[1] if len(parts) > 1 else None
        if kind not in ['scripts','configs','tools']:
            print("[-] 无效类别")
            return
        d = self.remote.get_desc(kind, name)
        if name:
            print(f"[*] 描述({kind}/{name}): {d}" if d else f"[*] 暂无描述({kind}/{name})")
        else:
            print(f"[*] 类别描述({kind}): {d}" if d else f"[*] 暂无类别描述({kind})")

    def do_remote_desc_set(self, arg):
        parts = (arg or '').split()
        if len(parts) < 3:
            print("[-] 用法: remote_desc_set <scripts|configs|tools> <name> <description>")
            return
        kind = parts[0].lower()
        name = parts[1]
        description = ' '.join(parts[2:])
        if kind not in ['scripts','configs','tools']:
            print("[-] 无效类别")
            return
        ok = self.remote.set_desc(kind, name, description)
        print("[+] 已更新描述" if ok else "[-] 更新描述失败")

    def do_remote_get(self, arg):
        url = getattr(self.remote, 'base_url', None)
        if not url:
            print("[-] 尚未设置远程仓库地址 (remote_set <url>)")
            return
        try:
            sync_store()
        except Exception:
            pass
        kinds = ['scripts','configs','tools']
        pulled = { 'scripts': [], 'configs': [], 'tools': [] }
        updated = { 'scripts': [], 'configs': [], 'tools': [] }
        skipped = { 'scripts': [], 'configs': [], 'tools': [] }
        for kind in kinds:
            items = self.remote.list_hashes(kind)
            if not items:
                continue
            for item in items:
                name = item.get('name')
                remote_sha = item.get('sha256')
                if not name or not remote_sha:
                    continue
                if kind == 'scripts':
                    dest = os.path.join('data','scripts', name)
                elif kind == 'configs':
                    dest = os.path.join('data','configs', name)
                else:
                    dest = os.path.join('data','tools', name)
                dest_dir = os.path.dirname(dest)
                if dest_dir and not os.path.exists(dest_dir):
                    os.makedirs(dest_dir)
                need = True
                if os.path.exists(dest):
                    try:
                        local_sha = file_sha256(dest)
                        if local_sha == remote_sha:
                            skipped[kind].append(name)
                            set_hash(kind, name, local_sha)
                            need = False
                    except Exception:
                        need = True
                if not need:
                    continue
                data = self.remote.download(kind, name)
                if not data:
                    continue
                with open(dest, 'wb') as f:
                    f.write(data)
                try:
                    sha = file_sha256(dest)
                    set_hash(kind, name, sha)
                    if os.path.exists(dest) and name in skipped[kind]:
                        updated[kind].append(name)
                    else:
                        pulled[kind].append(name)
                except Exception:
                    pulled[kind].append(name)
        def fmt(kind):
            return f"{kind}: 下载 {len(pulled[kind])}，更新 {len(updated[kind])}，跳过 {len(skipped[kind])}"
        print("[+] remote_get完成")
        print("    " + fmt('scripts'))
        print("    " + fmt('configs'))
        print("    " + fmt('tools'))