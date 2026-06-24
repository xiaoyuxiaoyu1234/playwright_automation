"""
飞书模块使用示例
"""

import asyncio
from toolkit.modules.feishu import FeishuClient, MessageSender
from toolkit.modules.feishu.config import FeishuConfig


async def example_send_text():
    """示例：发送文本消息"""
    print("示例：发送文本消息")

    # 创建配置
    config = FeishuConfig(
        app_id="your_app_id",
        app_secret="your_app_secret",
        cli_executable=r"C:\Users\20729\AppData\Roaming\npm\lark-cli.cmd"
    )

    # 创建客户端
    client = FeishuClient(config)
    sender = MessageSender(client)

    # 发送文本消息
    result = await sender.send_text(
        content="Hello, 飞书!",
        chat_id="your_chat_id"
    )

    print(f"发送结果: {result}")


async def example_send_card():
    """示例：发送卡片消息"""
    print("示例：发送卡片消息")

    # 创建配置
    config = FeishuConfig(
        app_id="your_app_id",
        app_secret="your_app_secret",
        cli_executable=r"C:\Users\20729\AppData\Roaming\npm\lark-cli.cmd"
    )

    # 创建客户端
    client = FeishuClient(config)
    sender = MessageSender(client)

    # 发送简单卡片
    result = await sender.send_simple_card(
        title="通知",
        content="这是一条测试消息",
        chat_id="your_chat_id",
        button_text="查看详情",
        button_url="https://example.com"
    )

    print(f"发送结果: {result}")


async def example_send_image():
    """示例：发送图片消息"""
    print("示例：发送图片消息")

    # 创建配置
    config = FeishuConfig(
        app_id="your_app_id",
        app_secret="your_app_secret",
        cli_executable=r"C:\Users\20729\AppData\Roaming\npm\lark-cli.cmd"
    )

    # 创建客户端
    client = FeishuClient(config)
    sender = MessageSender(client)

    # 从文件发送图片
    result = await sender.send_image_from_file(
        image_path="path/to/image.png",
        chat_id="your_chat_id"
    )

    print(f"发送结果: {result}")


async def example_batch_send():
    """示例：批量发送消息"""
    print("示例：批量发送消息")

    # 创建配置
    config = FeishuConfig(
        app_id="your_app_id",
        app_secret="your_app_secret",
        cli_executable=r"C:\Users\20729\AppData\Roaming\npm\lark-cli.cmd"
    )

    # 创建客户端
    client = FeishuClient(config)
    sender = MessageSender(client)

    # 批量发送
    chat_ids = ["chat_id_1", "chat_id_2", "chat_id_3"]
    results = await sender.send_text_batch(
        content="批量测试消息",
        chat_ids=chat_ids
    )

    print(f"发送结果: {results}")


async def example_from_env():
    """示例：从环境变量加载配置"""
    print("示例：从环境变量加载配置")

    # 从环境变量加载配置
    config = FeishuConfig.from_env()

    # 创建客户端
    client = FeishuClient(config)
    sender = MessageSender(client)

    # 发送消息
    result = await sender.send_text(
        content="Hello from env!",
        chat_id="your_chat_id"
    )

    print(f"发送结果: {result}")


async def example_from_file():
    """示例：从配置文件加载配置"""
    print("示例：从配置文件加载配置")

    # 从配置文件加载
    config = FeishuConfig.from_file("feishu_config.json")

    # 创建客户端
    client = FeishuClient(config)
    sender = MessageSender(client)

    # 发送消息
    result = await sender.send_text(
        content="Hello from file!",
        chat_id="your_chat_id"
    )

    print(f"发送结果: {result}")


async def main():
    """主函数"""
    print("飞书模块使用示例")
    print("=" * 50)

    # 取消注释你想运行的示例
    # await example_send_text()
    # await example_send_card()
    # await example_send_image()
    # await example_batch_send()
    # await example_from_env()
    # await example_from_file()

    print("\n请取消注释你想运行的示例")


if __name__ == '__main__':
    asyncio.run(main())
