# -*- coding: utf-8 -*-
"""独立的数据发送客户端。

用于向TCP服务器发送测试数据，可以与服务器和UI分离运行。
支持手动控制数据发送的开始和停止。
"""

import socket
import json
import time
import threading
from typing import Dict, Any
from datetime import datetime


class DataSender:
    """数据发送客户端，用于向TCP服务器发送测试数据。"""
    
    def __init__(self, host: str = "127.0.0.1", port: int = 9001):
        """初始化数据发送客户端。
        
        参数：
            host: TCP服务器地址
            port: TCP服务器端口
        """
        self.host = host
        self.port = port
        self.socket = None
        self.running = False
        self.send_thread = None
        self.interval = 3.0  # 发送间隔（秒）
        
        # 数据生成器
        self.enemy_names = ["Panther", "Fox", "Eagle", "Falcon", "Wolf", "Tiger", "Bear", "Lion"]
        self.ally_names = ["Alpha", "Beta", "Gamma", "Delta", "Echo", "Foxtrot"]
        self.status_messages = [
            "正在侦查周围区域",
            "路径规划完成", 
            "目标锁定中",
            "执行任务中",
            "返回基地",
            "待机状态"
        ]
        self.action_messages = [
            "通信正常",
            "数据传输中",
            "系统运行正常",
            "执行指令中",
            "等待指令"
        ]
    
    def connect(self) -> bool:
        """连接到TCP服务器。
        
        返回：
            bool: 连接是否成功
        """
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.settimeout(5.0)
            self.socket.connect((self.host, self.port))
            print(f"✓ 已连接到TCP服务器 {self.host}:{self.port}")
            return True
        except Exception as e:
            print(f"✗ 连接TCP服务器失败: {e}")
            return False
    
    def disconnect(self):
        """断开与TCP服务器的连接。"""
        if self.socket:
            try:
                self.socket.close()
                print("✓ 已断开与TCP服务器的连接")
            except:
                pass
            self.socket = None
    
    def start_sending(self, interval: float = 3.0):
        """开始发送数据。
        
        参数：
            interval: 发送间隔（秒）
        """
        if self.running:
            print("数据发送已在运行中")
            return
        
        if not self.socket:
            if not self.connect():
                return
        
        self.interval = interval
        self.running = True
        self.send_thread = threading.Thread(target=self._send_loop, daemon=True)
        self.send_thread.start()
        print(f"✓ 开始发送数据，间隔: {interval}秒")
    
    def stop_sending(self):
        """停止发送数据。"""
        if not self.running:
            print("数据发送未在运行")
            return
        
        self.running = False
        if self.send_thread:
            self.send_thread.join(timeout=2.0)
        print("✓ 已停止发送数据")
    
    def _send_loop(self):
        """数据发送循环。"""
        while self.running:
            try:
                if self.socket:
                    # 生成测试数据
                    data = self._generate_sample_data()
                    
                    # 发送数据
                    json_data = json.dumps(data, ensure_ascii=False)
                    json_bytes = (json_data + '\n').encode('utf-8')
                    
                    self.socket.sendall(json_bytes)
                    print(f"📤 已发送数据: {data.get('string_1', 'N/A')} | {data.get('string_2', 'N/A')}")
                else:
                    print("⚠️ 连接已断开，尝试重连...")
                    if not self.connect():
                        print("✗ 重连失败，停止发送")
                        break
                
                time.sleep(self.interval)
                
            except Exception as e:
                print(f"✗ 发送数据时出错: {e}")
                if self.running:
                    print("尝试重连...")
                    if not self.connect():
                        print("✗ 重连失败，停止发送")
                        break
                    time.sleep(1.0)
    
    def _generate_sample_data(self) -> Dict[str, Any]:
        """生成示例数据。"""
        import random
        
        # 生成敌方信息
        enemy_info = []
        for i in range(random.randint(2, 5)):
            enemy_info.append({
                "name": f"{random.choice(self.enemy_names)}{i}",
                "longitude": round(100 + random.random() * 20, 6),
                "latitude": round(30 + random.random() * 20, 6),
                "altitude": round(100 + random.random() * 200, 2),
                "speed": round(20 + random.random() * 80, 2),
                "direction": random.randint(0, 360)
            })
        
        # 生成友方信息
        ally_info = []
        for i in range(random.randint(1, 3)):
            ally_info.append({
                "name": f"{random.choice(self.ally_names)}{i}",
                "longitude": round(100 + random.random() * 20, 6),
                "latitude": round(30 + random.random() * 20, 6),
                "altitude": round(100 + random.random() * 200, 2),
                "speed": round(20 + random.random() * 80, 2),
                "direction": random.randint(0, 360)
            })
        
        # 生成自身信息
        self_info = {
            "longitude": round(100 + random.random() * 20, 6),
            "latitude": round(30 + random.random() * 20, 6),
            "altitude": round(100 + random.random() * 200, 2),
            "speed": round(20 + random.random() * 80, 2),
            "direction": random.randint(0, 360)
        }
        
        return {
            "enemy_info": enemy_info,
            "ally_info": ally_info,
            "self_info": self_info,
            "string_1": random.choice(self.status_messages),
            "string_2": random.choice(self.action_messages),
            "timestamp": datetime.now().isoformat()
        }
    
    def send_single_data(self) -> bool:
        """发送单次数据。
        
        返回：
            bool: 发送是否成功
        """
        if not self.socket:
            if not self.connect():
                return False
        
        try:
            data = self._generate_sample_data()
            json_data = json.dumps(data, ensure_ascii=False)
            json_bytes = (json_data + '\n').encode('utf-8')
            
            self.socket.sendall(json_bytes)
            print(f"📤 已发送单次数据: {data.get('string_1', 'N/A')} | {data.get('string_2', 'N/A')}")
            return True
        except Exception as e:
            print(f"✗ 发送单次数据失败: {e}")
            return False
    
    def is_connected(self) -> bool:
        """检查是否已连接。"""
        return self.socket is not None
    
    def is_sending(self) -> bool:
        """检查是否正在发送数据。"""
        return self.running


def main():
    """主函数，演示如何使用数据发送客户端。"""
    sender = DataSender()
    
    try:
        print("=" * 50)
        print("数据发送客户端")
        print("=" * 50)
        print("连接到TCP服务器...")
        
        if not sender.connect():
            print("连接失败，请确保TCP服务器正在运行")
            return 1
        
        print("✓ 连接成功！")
        print("\n选择操作模式：")
        print("1. 连续发送数据（每3秒一次）")
        print("2. 发送单次数据")
        print("3. 退出")
        
        while True:
            try:
                choice = input("\n请选择 (1/2/3): ").strip()
                
                if choice == "1":
                    print("开始连续发送数据，按 Enter 停止...")
                    sender.start_sending()
                    input()  # 等待用户按Enter
                    sender.stop_sending()
                    
                elif choice == "2":
                    sender.send_single_data()
                    
                elif choice == "3":
                    break
                    
                else:
                    print("无效选择，请重新输入")
                    
            except KeyboardInterrupt:
                print("\n用户中断")
                break
        
    except Exception as e:
        print(f"程序运行出错: {e}")
        return 1
        
    finally:
        sender.stop_sending()
        sender.disconnect()
        print("✓ 程序已退出")
        return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
