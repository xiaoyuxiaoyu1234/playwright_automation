#!/usr/bin/env python
"""
工具集命令行入口
使用方法:
    python toolkit_cli.py --tool excel_read --file data.xlsx
    python toolkit_cli.py --tool ai_chat --message "帮我分析这份数据"
    python toolkit_cli.py --interactive
"""

import asyncio
import argparse
import json
import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from brain import Agent, AgentConfig


def print_result(result):
    """打印结果"""
    if isinstance(result, dict):
        if "error" in result:
            print(f"❌ 错误: {result['error']}")
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(result)


async def run_tool(tool_name: str, args: dict):
    """运行工具"""
    from toolkit.modules.data import (
        ExcelReader, ExcelWriter,
        CSVReader, CSVWriter,
        JSONReader, JSONWriter,
        DataTransformer, DataAggregator
    )

    tools = {
        "excel_read": ExcelReader,
        "excel_write": ExcelWriter,
        "csv_read": CSVReader,
        "csv_write": CSVWriter,
        "json_read": JSONReader,
        "json_write": JSONWriter,
        "transform": DataTransformer,
        "aggregate": DataAggregator
    }

    if tool_name not in tools:
        print(f"❌ 未知工具: {tool_name}")
        print(f"可用工具: {', '.join(tools.keys())}")
        return

    tool_class = tools[tool_name]
    tool = tool_class()

    try:
        result = await tool._execute(**args)
        print_result(result)
    except Exception as e:
        print(f"❌ 执行失败: {e}")


async def run_agent(message: str, model: str = "deepseek"):
    """运行AI助手"""
    config = AgentConfig(
        name="CLI助手",
        model=model,
        verbose=True
    )
    agent = Agent(config)

    # 注册工具
    from toolkit.modules.data import ExcelReader, ExcelWriter, CSVReader, CSVWriter
    from toolkit.modules.data import JSONReader, JSONWriter, DataTransformer, DataAggregator

    agent.register_tool("excel_read", lambda **kwargs: ExcelReader()._execute(**kwargs), "读取Excel")
    agent.register_tool("excel_write", lambda **kwargs: ExcelWriter()._execute(**kwargs), "写入Excel")
    agent.register_tool("csv_read", lambda **kwargs: CSVReader()._execute(**kwargs), "读取CSV")
    agent.register_tool("csv_write", lambda **kwargs: CSVWriter()._execute(**kwargs), "写入CSV")
    agent.register_tool("json_read", lambda **kwargs: JSONReader()._execute(**kwargs), "读取JSON")
    agent.register_tool("json_write", lambda **kwargs: JSONWriter()._execute(**kwargs), "写入JSON")
    agent.register_tool("transform", lambda **kwargs: DataTransformer()._execute(**kwargs), "数据转换")
    agent.register_tool("aggregate", lambda **kwargs: DataAggregator()._execute(**kwargs), "数据聚合")

    print(f"🤖 AI助手: {message}")
    response = await agent.chat(message)
    print(f"\n💬 响应: {response.content}")

    if response.tool_calls:
        print(f"\n🔧 调用的工具:")
        for tc in response.tool_calls:
            print(f"  - {tc.tool_name}: {tc.result}")


async def interactive_mode():
    """交互模式"""
    print("=" * 50)
    print("  欢迎使用工具集CLI")
    print("  输入你的需求，AI会帮你处理")
    print("  输入 'exit' 或 'quit' 退出")
    print("=" * 50)

    config = AgentConfig(name="CLI助手", model="deepseek", verbose=False)
    agent = Agent(config)

    # 注册工具
    from toolkit.modules.data import (
        ExcelReader, ExcelWriter, CSVReader, CSVWriter,
        JSONReader, JSONWriter, DataTransformer, DataAggregator
    )

    tools = [
        ("excel_read", ExcelReader, "读取Excel文件"),
        ("excel_write", ExcelWriter, "写入Excel文件"),
        ("csv_read", CSVReader, "读取CSV文件"),
        ("csv_write", CSVWriter, "写入CSV文件"),
        ("json_read", JSONReader, "读取JSON文件"),
        ("json_write", JSONWriter, "写入JSON文件"),
    ]

    for name, tool_class, desc in tools:
        agent.register_tool(name, lambda **kwargs, _tc=tool_class: _tc()._execute(**kwargs), desc)

    while True:
        try:
            message = input("\n👤 你: ").strip()

            if message.lower() in ["exit", "quit", "q"]:
                print("👋 再见!")
                break

            if not message:
                continue

            response = await agent.chat(message)
            print(f"\n🤖 AI: {response.content}")

            if response.tool_calls:
                print(f"\n🔧 执行的工具:")
                for tc in response.tool_calls:
                    status = "✅" if not tc.error else "❌"
                    print(f"  {status} {tc.tool_name}: {tc.result}")

        except KeyboardInterrupt:
            print("\n👋 再见!")
            break
        except Exception as e:
            print(f"❌ 错误: {e}")


def main():
    parser = argparse.ArgumentParser(description="工具集命令行工具")

    # 模式选择
    parser.add_argument("--interactive", "-i", action="store_true", help="交互模式")
    parser.add_argument("--tool", "-t", type=str, help="工具名称")
    parser.add_argument("--message", "-m", type=str, help="AI消息")
    parser.add_argument("--model", type=str, default="deepseek", help="AI模型")

    # 工具参数
    parser.add_argument("--file", type=str, help="文件路径")
    parser.add_argument("--data", type=str, help="JSON数据")
    parser.add_argument("--output", "-o", type=str, help="输出路径")

    args = parser.parse_args()

    # 交互模式
    if args.interactive:
        asyncio.run(interactive_mode())
        return

    # AI对话模式
    if args.message:
        asyncio.run(run_agent(args.message, args.model))
        return

    # 工具模式
    if args.tool:
        tool_args = {}
        if args.file:
            tool_args["file_path"] = args.file
        if args.data:
            try:
                tool_args["data"] = json.loads(args.data)
            except:
                tool_args["data"] = args.data
        if args.output:
            tool_args["file_path"] = args.output

        asyncio.run(run_tool(args.tool, tool_args))
        return

    # 默认显示帮助
    parser.print_help()
    print("\n示例:")
    print("  python toolkit_cli.py --interactive")
    print("  python toolkit_cli.py --message '帮我读取data.xlsx'")
    print("  python toolkit_cli.py --tool excel_read --file data.xlsx")


if __name__ == "__main__":
    main()