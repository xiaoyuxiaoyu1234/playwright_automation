# 飞书集成模块

飞书集成模块提供了通过CLI和SDK两种方式与飞书交互的能力。

## 功能特性

- ✅ 支持CLI和SDK两种方式
- ✅ 发送文本、富文本、图片、卡片、文件等多种消息类型
- ✅ 批量发送消息
- ✅ 消息撤回
- ✅ 群组信息获取
- ✅ 完善的错误处理
- ✅ 异步支持

## 安装依赖

### 安装飞书CLI

飞书CLI已安装在：
```
C:\Users\20729\AppData\Roaming\npm\lark-cli.cmd
```

### 安装Python依赖

```bash
pip install aiohttp
```

可选：安装飞书SDK
```bash
pip install lark-oapi
```

## 快速开始

### 1. 配置飞书应用

在飞书开放平台创建应用，获取 `app_id` 和 `app_secret`。

### 2. 创建配置

#### 方式一：直接配置

```python
from toolkit.modules.feishu import FeishuClient, MessageSender
from toolkit.modules.feishu.config import FeishuConfig

config = FeishuConfig(
    app_id="your_app_id",
    app_secret="your_app_secret",
    cli_executable=r"C:\Users\20729\AppData\Roaming\npm\lark-cli.cmd"
)

client = FeishuClient(config)
sender = MessageSender(client)
```

#### 方式二：环境变量

```bash
export FEISHU_APP_ID="your_app_id"
export FEISHU_APP_SECRET="your_app_secret"
```

```python
from toolkit.modules.feishu import FeishuClient, MessageSender
from toolkit.modules.feishu.config import FeishuConfig

config = FeishuConfig.from_env()
client = FeishuClient(config)
sender = MessageSender(client)
```

#### 方式三：配置文件

创建 `feishu_config.json`:

```json
{
    "app_id": "your_app_id",
    "app_secret": "your_app_secret",
    "cli_executable": "C:\\Users\\20729\\AppData\\Roaming\\npm\\lark-cli.cmd"
}
```

```python
from toolkit.modules.feishu import FeishuClient, MessageSender
from toolkit.modules.feishu.config import FeishuConfig

config = FeishuConfig.from_file("feishu_config.json")
client = FeishuClient(config)
sender = MessageSender(client)
```

### 3. 发送消息

#### 发送文本消息

```python
result = await sender.send_text(
    content="Hello, 飞书!",
    chat_id="your_chat_id"
)
```

#### 发送富文本消息

```python
result = await sender.send_post(
    title="通知标题",
    content=[
        {"tag": "text", "text": "这是一条富文本消息"}
    ],
    chat_id="your_chat_id"
)
```

#### 发送图片消息

```python
# 从文件发送
result = await sender.send_image_from_file(
    image_path="path/to/image.png",
    chat_id="your_chat_id"
)

# 或先上传再发送
image_key = await sender.upload_image("path/to/image.png")
result = await sender.send_image(image_key, chat_id="your_chat_id")
```

#### 发送卡片消息

```python
# 简单卡片
result = await sender.send_simple_card(
    title="通知",
    content="这是一条测试消息",
    chat_id="your_chat_id",
    button_text="查看详情",
    button_url="https://example.com"
)

# 自定义卡片
card = {
    "config": {"wide_screen_mode": True},
    "header": {
        "title": {
            "content": "标题",
            "tag": "plain_text"
        }
    },
    "elements": [
        {
            "tag": "div",
            "text": {
                "tag": "lark_md",
                "content": "内容"
            }
        }
    ]
}
result = await sender.send_card(card, chat_id="your_chat_id")
```

#### 发送文件消息

```python
result = await sender.send_file_from_path(
    file_path="path/to/file.pdf",
    chat_id="your_chat_id"
)
```

#### 批量发送

```python
chat_ids = ["chat_id_1", "chat_id_2", "chat_id_3"]
results = await sender.send_text_batch(
    content="批量测试消息",
    chat_ids=chat_ids
)
```

### 4. 获取群组信息

```python
# 获取群组信息
chat_info = await sender.get_chat_info(chat_id="your_chat_id")

# 获取群组列表
chat_list = await sender.get_chat_list(page_size=50)
```

### 5. 撤回消息

```python
result = await sender.recall_message(message_id="message_id")
```

## 测试

运行测试脚本验证CLI是否正常工作：

```bash
python toolkit/modules/feishu/test_cli.py
```

## API参考

### FeishuConfig

配置类，用于配置飞书连接参数。

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| app_id | str | "" | 应用ID |
| app_secret | str | "" | 应用密钥 |
| cli_executable | str | "lark-cli" | CLI可执行文件路径 |
| api_base_url | str | "https://open.feishu.cn/open-apis" | API基础URL |
| timeout | int | 30 | 请求超时时间（秒） |
| max_retries | int | 3 | 最大重试次数 |
| retry_delay | float | 1.0 | 重试延迟（秒） |
| enable_log | bool | True | 是否启用日志 |
| log_level | str | "INFO" | 日志级别 |

### MessageSender

消息发送器，用于发送各种类型的消息。

#### 方法

- `send_text(content, chat_id, receive_id_type)` - 发送文本消息
- `send_post(title, content, chat_id, receive_id_type)` - 发送富文本消息
- `send_image(image_key, chat_id, receive_id_type)` - 发送图片消息
- `upload_image(image_path, image_type)` - 上传图片
- `send_image_from_file(image_path, chat_id, receive_id_type)` - 从文件发送图片
- `send_card(card, chat_id, receive_id_type)` - 发送卡片消息
- `send_simple_card(title, content, chat_id, ...)` - 发送简单卡片
- `send_file(file_key, file_name, chat_id, receive_id_type)` - 发送文件消息
- `upload_file(file_path, file_type)` - 上传文件
- `send_file_from_path(file_path, chat_id, receive_id_type)` - 从文件路径发送文件
- `send_text_batch(content, chat_ids, receive_id_type)` - 批量发送文本消息
- `get_chat_info(chat_id)` - 获取群组信息
- `get_chat_list(page_size, page_token)` - 获取群组列表
- `recall_message(message_id)` - 撤回消息

## 异常处理

```python
from toolkit.modules.feishu.exceptions import (
    FeishuError,
    FeishuAuthError,
    FeishuAPIError,
    FeishuRateLimitError
)

try:
    result = await sender.send_text("Hello", chat_id="xxx")
except FeishuAuthError as e:
    print(f"认证失败: {e}")
except FeishuRateLimitError as e:
    print(f"请求过于频繁: {e}")
except FeishuAPIError as e:
    print(f"API错误: {e}")
except FeishuError as e:
    print(f"飞书错误: {e}")
```

## 注意事项

1. 确保飞书CLI已正确安装并配置
2. 确保应用有足够的权限发送消息
3. 注意API调用频率限制
4. 建议使用异步方式调用

## 许可证

MIT License
