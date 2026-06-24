"""重启后端服务器（用于加载新代码）"""
import sys
import os
import time
import subprocess

def find_and_kill_process(port):
    """找到并杀死占用指定端口的进程"""
    try:
        # 查找占用端口 8003 的进程
        result = subprocess.run(
            ['netstat', '-ano'],
            capture_output=True,
            text=True,
            shell=True
        )

        for line in result.stdout.split('\n'):
            if f':{port}' in line and 'LISTENING' in line:
                parts = line.strip().split()
                if len(parts) >= 5:
                    pid = int(parts[-1])
                    print(f"找到进程 PID: {pid}")
                    try:
                        subprocess.run(['taskkill', '/F', '/PID', str(pid)], shell=True)
                        print(f"已停止进程 {pid}")
                        return True
                    except:
                        pass
    except Exception as e:
        print(f"停止进程时出错: {e}")
    return False

if __name__ == '__main__':
    port = 8003
    print(f"正在停止端口 {port} 的服务...")
    find_and_kill_process(port)
    time.sleep(2)
    print("请运行: python webui.py")
