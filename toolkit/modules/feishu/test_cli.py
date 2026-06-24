"""
飞书CLI测试脚本
用于验证飞书CLI是否正常工作
"""

import asyncio
import subprocess
import json
from pathlib import Path


async def test_cli():
    """测试飞书CLI"""

    cli_path = r"C:\Users\20729\AppData\Roaming\npm\lark-cli.cmd"

    print("=" * 50)
    print("飞书CLI测试")
    print("=" * 50)

    # 测试1: 检查CLI版本
    print("\n1. 检查CLI版本...")
    try:
        result = await run_cli_command([cli_path, '--version'])
        print(f"✓ CLI版本: {result}")
    except Exception as e:
        print(f"✗ 获取版本失败: {e}")

    # 测试2: 检查CLI帮助
    print("\n2. 检查CLI帮助...")
    try:
        result = await run_cli_command([cli_path, '--help'])
        print(f"✓ CLI帮助信息获取成功")
        print(f"  前200字符: {result[:200]}...")
    except Exception as e:
        print(f"✗ 获取帮助失败: {e}")

    # 测试3: 检查auth命令
    print("\n3. 检查auth命令...")
    try:
        result = await run_cli_command([cli_path, 'auth', '--help'])
        print(f"✓ auth命令可用")
    except Exception as e:
        print(f"✗ auth命令不可用: {e}")

    # 测试4: 检查message命令
    print("\n4. 检查message命令...")
    try:
        result = await run_cli_command([cli_path, 'message', '--help'])
        print(f"✓ message命令可用")
    except Exception as e:
        print(f"✗ message命令不可用: {e}")

    # 测试5: 检查配置文件
    print("\n5. 检查配置文件...")
    config_paths = [
        Path.home() / '.lark-cli',
        Path.home() / '.config' / 'lark-cli',
        Path(r'C:\Users\20729\.lark-cli'),
    ]

    for config_path in config_paths:
        if config_path.exists():
            print(f"✓ 找到配置文件: {config_path}")
            break
    else:
        print("✗ 未找到配置文件")

    print("\n" + "=" * 50)
    print("测试完成")
    print("=" * 50)


async def run_cli_command(cmd: list) -> str:
    """执行CLI命令"""
    print(f"  执行命令: {' '.join(cmd)}")

    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        text=True
    )

    stdout, stderr = await process.communicate()

    if process.returncode != 0:
        error_msg = stderr.strip() or "命令执行失败"
        raise Exception(f"命令执行失败 (返回码: {process.returncode}): {error_msg}")

    return stdout.strip()


async def test_send_message():
    """测试发送消息（需要配置app_id和app_secret）"""
    print("\n" + "=" * 50)
    print("测试发送消息")
    print("=" * 50)

    # 这里需要配置你的app_id和app_secret
    app_id = input("请输入app_id (留空跳过): ").strip()
    if not app_id:
        print("跳过发送消息测试")
        return

    app_secret = input("请输入app_secret: ").strip()
    chat_id = input("请输入接收群组ID (chat_id): ").strip()

    if not all([app_id, app_secret, chat_id]):
        print("参数不完整，跳过测试")
        return

    cli_path = r"C:\Users\20729\AppData\Roaming\npm\lark-cli.cmd"

    try:
        # 发送文本消息
        cmd = [
            cli_path,
            'message',
            'send',
            '--app-id', app_id,
            '--app-secret', app_secret,
            '--receive-id', chat_id,
            '--receive-id-type', 'chat_id',
            '--msg-type', 'text',
            '--content', json.dumps({"text": "这是一条测试消息"})
        ]

        result = await run_cli_command(cmd)
        print(f"✓ 消息发送成功: {result}")

    except Exception as e:
        print(f"✗ 消息发送失败: {e}")


async def main():
    """主函数"""
    await test_cli()

    # 询问是否测试发送消息
    print("\n是否测试发送消息? (y/n): ", end="")
    choice = input().strip().lower()

    if choice == 'y':
        await test_send_message()


if __name__ == '__main__':
    asyncio.run(main())
