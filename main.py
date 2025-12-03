#!/usr/bin/env python3
"""
VRChat Drawing Script - Main Entry Point
VRChat绘图脚本 - 主入口

原始作者: 椰子梨梨花
重构作者: laomo
"""

import sys
from gui import main

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n程序被用户中断")
        sys.exit(0)
    except Exception as e:
        print(f"程序运行出错: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)