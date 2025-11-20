#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""项目启动脚本。

提供统一的启动入口，支持不同的运行模式。
"""

import sys
import os
import argparse
import threading
import time
import subprocess
from pathlib import Path
import socket

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / "qt_designer"))

def check_dependencies():
    """检查项目依赖。"""
    print("检查项目依赖...")
    
    try:
        import PyQt5
        print(f"✓ PyQt5 已安装")
    except ImportError:
        print("✗ PyQt5 未安装，请运行: pip install PyQt5")
        return False
    
    # 检查Windows环境下的psutil
    if sys.platform == "win32":
        try:
            import psutil
            print(f"✓ psutil 已安装 (版本: {psutil.__version__})")
        except ImportError:
            print("✗ psutil 未安装，请运行: pip install psutil")
            print("  注意: Windows环境下需要psutil库来获取硬件信息")
            return False
    
    print("✓ 所有依赖检查通过")
    return True

def run_main_ui():
    """运行主UI程序。"""
    print("启动主UI程序...")
    try:
        from qt_designer.pro_ui import ProWindow, main as pro_ui_main
        
        # 直接调用pro_ui.py的main函数，确保样式和设置一致
        pro_ui_main()
        
    except Exception as e:
        print(f"启动主UI失败: {e}")
        return False

def run_tcp_server():
    """运行TCP服务器。"""
    print("启动TCP服务器...")
    try:
        from qt_designer.tcp_server import main as tcp_main
        tcp_main()
        
    except Exception as e:
        print(f"启动TCP服务器失败: {e}")
        return False

def run_auto_listen():
    """运行自动监听模式：启动TCP服务器和UI界面。"""
    print("启动自动监听模式...")
    print("🚀 正在启动TCP服务器和UI界面...")
    
    try:
        # 端口占用预检查
        try:
            with socket.create_connection(("127.0.0.1", 9001), timeout=0.5) as _:
                print("✗ 端口已被占用: 127.0.0.1:9001。请关闭占用进程或更换端口。")
                try:
                    import psutil  # 可选：定位占用进程
                    listeners = [c for c in psutil.net_connections(kind='tcp') if c.laddr and c.laddr.port == 9001 and c.status == psutil.CONN_LISTEN]
                    if listeners:
                        print("可能的占用进程PID:", ", ".join(str(c.pid) for c in listeners if c.pid))
                except Exception:
                    pass
                return False
        except Exception:
            pass

        # 启动TCP服务器（后台运行）
        print("📡 启动TCP服务器...")
        server_process = subprocess.Popen([
            sys.executable, "qt_designer/tcp_server.py"
        ])
        
        # 等待服务器启动
        time.sleep(2)
        
        # 健康检查：确认端口已监听
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(1.0)
        try:
            sock.connect(("127.0.0.1", 9001))
            sock.close()
            print("✓ TCP服务器已启动")
        except Exception:
            server_process.terminate()
            print("✗ TCP服务器未在 127.0.0.1:9001 监听，启动失败。")
            return False
        
        # 启动UI界面
        print("🖥️ 启动UI界面...")
        ui_process = subprocess.Popen([
            sys.executable, "main.py", "--ui-only"
        ])
        
        print("✓ UI界面已启动")
        print("\n" + "=" * 50)
        print("🎯 自动监听模式已启动！")
        print("=" * 50)
        print("📋 功能说明：")
        print("• UI界面会自动连接到TCP服务器")
        print("• 服务器会定期发送测试数据")
        print("• UI会实时显示接收到的数据")
        print("• 无需手动操作，完全自动化")
        print("\n💡 提示：")
        print("• 关闭UI窗口即可停止程序")
        print("• 数据会每3秒自动更新一次")
        print("• 可以修改 qt_designer/tcp_server.py 来自定义数据")
        print("=" * 50)
        
        # 等待UI进程结束
        ui_process.wait()
        
        # 清理服务器进程
        server_process.terminate()
        print("✅ 程序已停止")
        return True
        
    except Exception as e:
        print(f"启动自动监听模式失败: {e}")
        return False

def run_listen_and_ui():
    """运行监听和UI模式：启动TCP服务器和UI界面，但不自动发送数据。"""
    print("启动监听和UI模式...")
    print("🚀 正在启动TCP服务器和UI界面...")
    
    try:
        # 端口占用预检查
        try:
            with socket.create_connection(("127.0.0.1", 9001), timeout=0.5) as _:
                # 端口已被占用：不再报错退出，直接跳过内置服务器，UI 作为客户端连接
                print("ℹ️ 端口 127.0.0.1:9001 已在监听，跳过内置服务器启动。")
                server_process = None
        except Exception:
            # 启动TCP服务器（后台运行）
            print("📡 启动TCP服务器...")
            server_process = subprocess.Popen([
                sys.executable, "qt_designer/tcp_server_listen.py"
            ])

        # 等待服务器就绪（仅在我们自己启动时）
        if server_process is not None:
            time.sleep(2)
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(1.0)
            try:
                sock.connect(("127.0.0.1", 9001))
                sock.close()
                print("✓ TCP服务器已启动")
            except Exception:
                server_process.terminate()
                print("✗ TCP服务器未在 127.0.0.1:9001 监听，启动失败。")
                return False
        
        # 启动UI界面
        print("🖥️ 启动UI界面...")
        ui_process = subprocess.Popen([
            sys.executable, "main.py", "--ui-only"
        ])
        
        print("✓ UI界面已启动")
        print("\n" + "=" * 50)
        print("🎯 监听和UI模式已启动！")
        print("=" * 50)
        print("📋 功能说明：")
        print("• UI界面会自动连接到TCP服务器")
        print("• 服务器已启动，等待数据发送")
        print("• 需要手动启动数据发送客户端")
        print("\n💡 下一步操作：")
        print("• 在另一个终端运行: python main.py --sender")
        print("• 或者运行: python qt_designer/data_sender.py")
        print("• 关闭UI窗口即可停止程序")
        print("=" * 50)
        
        # 等待UI进程结束
        ui_process.wait()
        
        # 清理服务器进程（如果由本进程启动）
        if server_process is not None:
            server_process.terminate()
        print("✅ 程序已停止")
        return True
        
    except Exception as e:
        print(f"启动监听和UI模式失败: {e}")
        return False

def run_data_sender():
    """运行数据发送客户端。"""
    print("启动数据发送客户端...")
    try:
        from qt_designer.data_sender import main as sender_main
        sender_main()
        return True
        
    except Exception as e:
        print(f"启动数据发送客户端失败: {e}")
        return False

def run_hardware_test():
    """运行硬件监控测试。"""
    print("运行硬件监控测试...")
    try:
        from qt_designer.hardware_monitor import test_hardware_monitor
        test_hardware_monitor()
        
    except Exception as e:
        print(f"硬件监控测试失败: {e}")
        return False

def main():
    """主函数。"""
    parser = argparse.ArgumentParser(
        description="Qt Designer 项目启动脚本",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  python main.py                    # 启动主UI程序（默认模式）
  python main.py --auto             # 自动监听模式（推荐，自动发送数据）
  python main.py --listen           # 监听和UI模式（手动发送数据）
  python main.py --sender           # 启动数据发送客户端
  python main.py --ui-only          # 仅启动UI界面
  python main.py --server           # 启动TCP服务器
  python main.py --test             # 运行硬件监控测试
  python main.py --check            # 仅检查依赖

推荐流程:
  1. python main.py --listen        # 启动服务器和UI
  2. python main.py --sender        # 在另一个终端启动数据发送
        """
    )
    
    parser.add_argument(
        "--server", 
        action="store_true", 
        help="启动TCP服务器"
    )
    parser.add_argument(
        "--ui-only", 
        action="store_true", 
        help="仅启动UI界面（不启动服务器）"
    )
    parser.add_argument(
        "--auto", 
        action="store_true", 
        help="自动监听模式（启动服务器和UI，自动发送数据）"
    )
    parser.add_argument(
        "--listen", 
        action="store_true", 
        help="监听和UI模式（启动服务器和UI，手动发送数据）"
    )
    parser.add_argument(
        "--sender", 
        action="store_true", 
        help="启动数据发送客户端"
    )
    parser.add_argument(
        "--test", 
        action="store_true", 
        help="运行硬件监控测试"
    )
    parser.add_argument(
        "--check", 
        action="store_true", 
        help="仅检查依赖，不启动程序"
    )
    parser.add_argument(
        "--ui-listen",
        action="store_true",
        help="让UI以监听模式运行（UI自行监听端口，等待连接）"
    )
    
    args = parser.parse_args()
    
    print("=" * 50)
    print("Qt Designer 项目启动脚本")
    print("=" * 50)
    
    # 检查依赖
    if not check_dependencies():
        print("依赖检查失败，请安装必要的依赖包")
        return 1
    
    if args.check:
        print("依赖检查完成")
        return 0
    
    # 根据参数选择运行模式
    # 将 UI 运行模式通过环境变量传递给 pro_ui（同进程有效）
    if args.ui_listen:
        os.environ["UI_LISTEN"] = "1"
    else:
        # 未显式指定时，默认客户端模式
        os.environ.pop("UI_LISTEN", None)

    if args.auto:
        # 自动监听模式（推荐，自动发送数据）
        return 0 if run_auto_listen() else 1
    elif args.listen:
        # 监听和UI模式（手动发送数据）
        return 0 if run_listen_and_ui() else 1
    elif args.sender:
        # 启动数据发送客户端
        return 0 if run_data_sender() else 1
    elif args.ui_only:
        # 仅启动UI界面
        return 0 if run_main_ui() else 1
    elif args.server:
        # 仅启动TCP服务器
        return 0 if run_tcp_server() else 1
    elif args.test:
        # 运行硬件监控测试
        return 0 if run_hardware_test() else 1
    else:
        # 默认启动主UI（会自动连接到TCP服务器）
        return 0 if run_main_ui() else 1

if __name__ == "__main__":
    sys.exit(main())
