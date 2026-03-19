"""
账户选择器 - 从CSV文件中根据渠道名称随机选择账户

CSV格式：
第一行：渠道名称（表头）
后续行：每个渠道对应的账户ID
"""

import csv
import random
import os
from typing import List, Dict, Optional

class AccountSelector:
    """账户选择器"""

    def __init__(self, csv_path: str = "zhanghu.csv"):
        """
        初始化账户选择器

        Args:
            csv_path: CSV文件路径（相对于playwright_automation目录）
        """
        # 获取当前脚本所在目录的父目录（playwright_automation目录）
        current_dir = os.path.dirname(os.path.abspath(__file__))
        self.csv_path = os.path.join(current_dir, csv_path)

        self.data = None
        self.headers = None
        self.channel_accounts = {}  # 渠道名称 -> 账户列表

        self.load_csv()

    def load_csv(self):
        """加载CSV文件"""
        if not os.path.exists(self.csv_path):
            print(f"警告: CSV文件不存在: {self.csv_path}")
            return

        try:
            with open(self.csv_path, 'r', encoding='gbk') as f:
                reader = csv.reader(f)
                # 读取表头
                self.headers = next(reader, [])
                print(f"CSV表头: {self.headers}")

                # 读取所有数据行
                self.data = list(reader)
                print(f"CSV总行数: {len(self.data)}")

                # 按列组织账户数据
                self._organize_accounts()

        except Exception as e:
            print(f"加载CSV文件失败: {e}")

    def _organize_accounts(self):
        """按渠道名称组织账户数据"""
        if not self.headers or not self.data:
            return

        # 初始化每个渠道的账户列表
        self.channel_accounts = {header: [] for header in self.headers}

        # 遍历每一行，按列添加到对应的渠道
        for row in self.data:
            for i, account_id in enumerate(row):
                if i < len(self.headers) and account_id.strip():
                    channel_name = self.headers[i]
                    self.channel_accounts[channel_name].append(account_id.strip())

        # 打印每个渠道的账户数量
        for channel_name, accounts in self.channel_accounts.items():
            print(f"渠道 '{channel_name}' 共有 {len(accounts)} 个账户")

    def get_accounts_by_channel(self, channel_name: str, count: int = 1) -> List[str]:
        """
        根据渠道名称获取指定数量的账户

        Args:
            channel_name: 渠道名称（如"番茄2.9系数"）
            count: 需要获取的账户数量

        Returns:
            账户ID列表
        """
        if channel_name not in self.channel_accounts:
            print(f"警告: 未找到渠道 '{channel_name}'")
            print(f"可用渠道: {list(self.channel_accounts.keys())}")
            return []

        available_accounts = self.channel_accounts[channel_name]

        if count <= 0:
            return []

        if count >= len(available_accounts):
            # 如果请求数量大于等于可用数量，返回全部账户
            print(f"渠道 '{channel_name}' 请求 {count} 个账户，但只有 {len(available_accounts)} 个，返回全部")
            return available_accounts.copy()

        # 随机选择指定数量的账户
        selected = random.sample(available_accounts, count)
        print(f"渠道 '{channel_name}' 随机选择 {count} 个账户: {selected}")

        return selected

    def get_all_channels(self) -> List[str]:
        """获取所有渠道名称"""
        return list(self.channel_accounts.keys())

    def get_channel_account_count(self, channel_name: str) -> int:
        """获取指定渠道的账户数量"""
        return len(self.channel_accounts.get(channel_name, []))

    def get_channel_account_info(self) -> Dict[str, int]:
        """获取所有渠道的账户数量信息"""
        return {
            channel_name: len(accounts)
            for channel_name, accounts in self.channel_accounts.items()
        }


# 测试代码
if __name__ == "__main__":
    print("=" * 60)
    print("账户选择器测试")
    print("=" * 60)

    # 创建账户选择器
    selector = AccountSelector()

    # 打印所有渠道信息
    print("\n所有渠道信息:")
    print("-" * 60)
    for channel_name, count in selector.get_channel_account_info().items():
        print(f"  {channel_name}: {count} 个账户")

    # 测试获取账户
    print("\n" + "=" * 60)
    print("测试获取账户")
    print("=" * 60)

    # 获取"番茄2.9系数"的3个账户
    channel_name = "番茄2.9系数"
    count = 3
    accounts = selector.get_accounts_by_channel(channel_name, count)
    print(f"\n从 '{channel_name}' 获取 {count} 个账户:")
    print(f"  {accounts}")

    # 获取"番茄9.9系数"的5个账户
    channel_name = "番茄9.9系数"
    count = 5
    accounts = selector.get_accounts_by_channel(channel_name, count)
    print(f"\n从 '{channel_name}' 获取 {count} 个账户:")
    print(f"  {accounts}")
