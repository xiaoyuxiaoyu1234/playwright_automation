"""
平台抽象层验证测试
验证配置加载、平台管理器等功能是否正常
"""

import sys
import os
from pathlib import Path

# 设置UTF-8编码
os.environ['PYTHONIOENCODING'] = 'utf-8'

# 添加项目路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))


def test_config_loader():
    """测试配置加载器"""
    print("=" * 50)
    print("Test 1: Config Loader")
    print("=" * 50)

    from core.platform.config_loader import get_config_loader

    loader = get_config_loader()

    # 加载创量配置
    config = loader.load("chuangling")
    if config:
        print(f"[OK] Platform loaded: {config.name} ({config.id})")
        print(f"     Version: {config.version}")
        print(f"     Base URL: {config.base_url}")
        print(f"     Flows: {len(config.flows)}")
        print(f"     Selectors: {len(config.selectors)}")
    else:
        print("[FAIL] Failed to load chuangling config")
        return False

    # 加载抖音配置
    config = loader.load("douyin")
    if config:
        print(f"[OK] Platform loaded: {config.name} ({config.id})")
    else:
        print("[FAIL] Failed to load douyin config")

    return True


def test_platform_manager():
    """Test platform manager"""
    print("\n" + "=" * 50)
    print("Test 2: Platform Manager")
    print("=" * 50)

    from core.platform import get_platform_manager

    manager = get_platform_manager()

    # List all platforms
    platforms = manager.list_platforms()
    print(f"[OK] Loaded {len(platforms)} platforms:")
    for p in platforms:
        print(f"     - {p.name} ({p.id})")
        print(f"       Flows: {p.flow_types}")
        print(f"       Features: {p.features}")

    return True


def test_selector_retrieval():
    """Test selector retrieval"""
    print("\n" + "=" * 50)
    print("Test 3: Selector Retrieval")
    print("=" * 50)

    from core.platform import get_platform_manager

    manager = get_platform_manager()

    # Test getting chuangling selectors
    selector = manager.get_selector("chuangling", "account_change_button")
    if selector:
        print(f"[OK] account_change_button: {selector[:50]}...")
    else:
        print("[FAIL] Failed to get account_change_button")

    selector = manager.get_selector("chuangling", "account_input")
    if selector:
        print(f"[OK] account_input: {selector}")
    else:
        print("[FAIL] Failed to get account_input")

    return True


def test_flow_definition():
    """Test flow definition"""
    print("\n" + "=" * 50)
    print("Test 4: Flow Definition")
    print("=" * 50)

    from core.platform import get_platform_manager

    manager = get_platform_manager()
    config = manager.get_platform_config("chuangling")

    if config and "standard" in config.flows:
        flow = config.flows["standard"]
        print(f"[OK] Flow name: {flow.name}")
        print(f"     Description: {flow.description}")
        print(f"     Steps: {len(flow.steps)}")

        for i, step in enumerate(flow.steps[:5], 1):  # Only show first 5
            print(f"     Step {i}: {step.name} ({step.action.value})")
    else:
        print("[FAIL] Failed to get flow definition")
        return False

    return True


def test_template_creation():
    """Test config template"""
    print("\n" + "=" * 50)
    print("Test 5: Template Generation")
    print("=" * 50)

    from core.platform.config_loader import get_config_loader

    loader = get_config_loader()

    template = loader.create_template("new_platform")
    if template and len(template) > 100:
        print(f"[OK] Template generated ({len(template)} chars)")
    else:
        print("[FAIL] Failed to generate template")
        return False

    return True


def main():
    """Run all tests"""
    print("\n" + "=" * 60)
    print("  Platform Abstraction Layer Tests")
    print("=" * 60 + "\n")

    tests = [
        ("Config Loader", test_config_loader),
        ("Platform Manager", test_platform_manager),
        ("Selector Retrieval", test_selector_retrieval),
        ("Flow Definition", test_flow_definition),
        ("Template Generation", test_template_creation),
    ]

    results = []
    for name, test_func in tests:
        try:
            success = test_func()
            results.append((name, success))
        except Exception as e:
            print(f"\n[FAIL] Test '{name}' exception: {str(e)}")
            results.append((name, False))

    # Summary
    print("\n" + "=" * 60)
    print("  Test Results Summary")
    print("=" * 60)

    passed = sum(1 for _, s in results if s)
    total = len(results)

    for name, success in results:
        status = "[PASS]" if success else "[FAIL]"
        print(f"  {name}: {status}")

    print(f"\nTotal: {passed}/{total} passed")

    return passed == total


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
