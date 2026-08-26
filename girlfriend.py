"""
girlfriend.py - 已废弃，请运行 main.py
此文件保留仅为向后兼容。v0.4 已将代码模块化拆分。
请直接运行: python main.py
"""
import sys
import os

print("=" * 50)
print("  AI 女友聊天助手 v0.4")
print("  代码已模块化重构，请运行 main.py")
print("=" * 50)
print()

# 尝试导入并运行 main.py
try:
    from main import main
    main()
except ImportError as e:
    print(f"[错误] 模块加载失败: {e}")
    print("请确保所有模块文件完整。")
    sys.exit(1)
except Exception as e:
    print(f"[错误] {e}")
    sys.exit(1)
