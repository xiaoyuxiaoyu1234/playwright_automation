# 平台抽象层使用指南

## 快速开始

### 1. 查看可用平台

```python
from core.platform import get_platform_manager

# 获取平台管理器
manager = get_platform_manager()

# 列出所有可用平台
platforms = manager.list_platforms()
for p in platforms:
    print(f"平台: {p.name} ({p.id})")
    print(f"  版本: {p.version}")
    print(f"  流程类型: {p.flow_types}")
    print(f"  特性: {p.features}")
```

### 2. 执行平台流程

```python
from core.platform import get_platform_manager

manager = get_platform_manager()

# 执行创量平台的标准流程
results = await manager.execute_flow(
    page=page,
    platform_id="chuangling",
    flow_name="standard",
    context={
        "channel_name": "测试渠道",
        "accounts": ["account1", "account2"]
    }
)

# 检查执行结果
for result in results:
    print(f"步骤: {result.step_name}, 成功: {result.success}")
```

### 3. 获取平台选择器

```python
# 获取选择器
manager = get_platform_manager()
selector = manager.get_selector("chuangling", "account_change_button")
print(f"选择器: {selector}")
```

---

## 添加新平台

### 步骤 1：创建配置文件

在 `app_config/platforms/` 目录下创建 YAML 配置文件，例如 `my_platform.yaml`：

```yaml
# 平台基础信息
platform:
  id: "my_platform"
  name: "我的平台"
  version: "1.0"
  description: "平台描述"

# 基础URL
base_url: "https://example.com"

# 平台特性
features:
  - name: "multi_account"
    enabled: true
  - name: "material_upload"
    enabled: true

# 选择器定义
selectors:
  login_button:
    default: "button.login"
    v2: "#login-btn"

  username_input:
    default: "input[name='username']"

  password_input:
    default: "input[name='password']"

# 流程定义
flows:
  login:
    description: "登录流程"
    steps:
      - name: "打开登录页"
        action: goto
        value: "${login_url}"

      - name: "输入用户名"
        action: input
        selector: "${selectors.username_input.default}"
        value: "${account.username}"

      - name: "输入密码"
        action: input
        selector: "${selectors.password_input.default}"
        value: "${account.password}"

      - name: "点击登录"
        action: click
        selector: "${selectors.login_button.default}"
        wait_for: ".dashboard"
```

### 步骤 2：直接使用（无需修改代码）

```python
from core.platform import get_platform_manager

manager = get_platform_manager()

# 执行流程（配置文件自动加载）
results = await manager.execute_flow(
    page=page,
    platform_id="my_platform",
    flow_name="login",
    context={
        "account": {"username": "test", "password": "123456"}
    }
)
```

---

## 配置文件详解

### 动作类型 (Action Types)

| 类型 | 说明 | 必需参数 |
|-----|------|---------|
| `click` | 点击元素 | selector |
| `input` | 输入文本 | selector, value |
| `goto` | 导航到URL | value |
| `wait` | 等待时间 | value (秒) |
| `wait_for` | 等待元素出现 | selector |
| `select` | 选择选项 | selector, value |
| `upload` | 上传文件 | selector, value (文件路径) |
| `script` | 执行JavaScript | value (JS代码) |
| `keyboard` | 键盘操作 | value (按键序列) |
| `clear` | 清空输入 | selector |
| `hover` | 悬停 | selector |
| `scroll` | 滚动 | selector (可选) |

### 变量引用

支持两种格式：
- `${var.path}` - 标准格式
- `{{var.path}}` - 模板格式

示例：
```yaml
value: "${account.username}"        # 引用 context['account']['username']
selector: "${selectors.btn.default}" # 引用配置中的选择器
value: "${login_url}"               # 引用配置中的变量
```

### 可选步骤

```yaml
- name: "清空按钮"
  action: click
  selector: ".clear-btn"
  optional: true    # 步骤失败时继续执行
```

### 重试配置

```yaml
- name: "点击按钮"
  action: click
  selector: ".submit-btn"
  retry: 5          # 重试次数
  timeout: 10000    # 超时时间（毫秒）
```

---

## 项目结构

```
playwright_automation/
├── core/
│   └── platform/
│       ├── __init__.py          # 模块入口
│       ├── base.py              # 基础类定义
│       ├── config_loader.py     # 配置加载器
│       ├── executor.py          # 流程执行引擎
│       ├── manager.py           # 平台管理器
│       └── chuangling_adapter.py # 创量平台适配器
│
└── app_config/
    └── platforms/
        ├── chuangling.yaml      # 创量平台配置
        ├── douyin.yaml          # 抖音平台模板
        └── my_platform.yaml     # 新平台配置
```

---

## 高级用法

### 自定义适配器

如果平台有特殊逻辑，可以创建自定义适配器：

```python
from core.platform import DefaultPlatformAdapter, PlatformConfig, StepAction, ActionType

class MyPlatformAdapter(DefaultPlatformAdapter):
    """自定义平台适配器"""

    async def execute_action(self, page, action: StepAction, context=None):
        # 处理特殊动作
        if action.action == ActionType.SCRIPT and action.value == "custom_flow":
            return await self._custom_flow(page, context)

        # 其他动作使用父类实现
        return await super().execute_action(page, action, context)

    async def _custom_flow(self, page, context):
        # 特殊逻辑实现
        return True

# 注册适配器
from core.platform import PlatformRegistry
PlatformRegistry.register("my_platform", MyPlatformAdapter)
```

### 热重载配置

```python
# 重新加载平台配置
manager.reload_platform("chuangling")
```

---

## 常见问题

**Q: 如何知道当前支持哪些平台？**
```python
platforms = manager.list_platforms()
```

**Q: 如何更新选择器配置？**
A: 直接修改 YAML 文件，然后调用 `manager.reload_platform(platform_id)`

**Q: 流程执行失败怎么办？**
A: 检查返回的 `ExecutionResult` 列表，查看失败步骤和错误信息

**Q: 如何调试？**
A: 设置详细日志回调：
```python
def log_callback(message, level):
    print(f"[{level}] {message}")

manager = create_platform_manager(log_callback=log_callback)
```
