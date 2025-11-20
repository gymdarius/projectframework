# -*- coding: utf-8 -*-
"""TCP服务器端实现，用于向Qt客户端发送JSON数据。

协议约定：
- 服务器按行推送JSON数据（以 `\n` 分隔）
- 每行JSON应可被 `json.loads` 解析为dict
- 支持多客户端连接
- 自动处理客户端断开连接

数据格式：
- 每行发送一个完整的JSON对象
- JSON对象包含UI界面所需的所有字段
- 支持实时数据推送和批量数据发送
"""

import socket
import json
import time
import threading
from typing import Dict, Any, List
from datetime import datetime


class TcpServer:
    """TCP服务器，用于向Qt客户端发送JSON数据。"""
    
    def __init__(self, host: str = "127.0.0.1", port: int = 9001):
        """初始化TCP服务器。
        
        参数：
            host: 服务器监听地址
            port: 服务器监听端口
        """
        self.host = host
        self.port = port
        self.server_socket = None
        self.clients = []  # 存储客户端连接
        self.running = False
        self.lock = threading.Lock()
        
    def start(self):
        """启动TCP服务器。"""
        try:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind((self.host, self.port))
            self.server_socket.listen(5)
            self.running = True
            
            print(f"TCP服务器启动成功，监听地址: {self.host}:{self.port}")
            
            # 启动接受连接的线程
            self.accept_thread = threading.Thread(target=self._accept_connections, daemon=False)
            self.accept_thread.start()
            
            # 等待接受连接线程启动
            time.sleep(0.1)
            
        except Exception as e:
            print(f"启动TCP服务器失败: {e}")
            raise
    
    def wait_for_stop(self):
        """等待服务器停止。"""
        if self.accept_thread and self.accept_thread.is_alive():
            self.accept_thread.join()
    
    def stop(self):
        """停止TCP服务器。"""
        self.running = False
        
        # 关闭所有客户端连接
        with self.lock:
            for client_socket, _ in self.clients:
                try:
                    client_socket.close()
                except:
                    pass
            self.clients.clear()
        
        # 关闭服务器socket
        if self.server_socket:
            try:
                self.server_socket.close()
            except:
                pass
            self.server_socket = None
            
        print("TCP服务器已停止")
    
    def _accept_connections(self):
        """接受客户端连接的线程函数。"""
        print("接受连接线程已启动")
        while self.running:
            try:
                # 设置超时以便能够响应停止请求
                self.server_socket.settimeout(1.0)
                client_socket, client_address = self.server_socket.accept()
                print(f"新客户端连接: {client_address}")
                
                # 将客户端添加到列表
                with self.lock:
                    self.clients.append((client_socket, client_address))
                
                # 启动处理客户端的线程
                client_thread = threading.Thread(
                    target=self._handle_client, 
                    args=(client_socket, client_address),
                    daemon=True
                )
                client_thread.start()
                
            except socket.timeout:
                # 超时是正常的，继续循环
                continue
            except Exception as e:
                if self.running:
                    print(f"接受连接时出错: {e}")
                else:
                    print("服务器正在停止，接受连接线程退出")
                break
        
        print("接受连接线程已退出")
    
    def _handle_client(self, client_socket: socket.socket, client_address):
        """处理单个客户端的线程函数。"""
        # 设置socket超时
        client_socket.settimeout(10.0)  # 增加超时时间
        
        try:
            # 发送欢迎消息
            welcome_data = {
                "type": "welcome",
                "message": f"欢迎连接到TCP服务器！客户端地址: {client_address}",
                "timestamp": datetime.now().isoformat()
            }
            welcome_json = json.dumps(welcome_data, ensure_ascii=False) + "\n"
            client_socket.send(welcome_json.encode('utf-8'))
            print(f"已向客户端 {client_address} 发送欢迎消息")
            
            # 简化的心跳机制 - 只发送，不等待响应
            heartbeat_count = 0
            while self.running:
                try:
                    # 发送心跳包
                    ping_data = {
                        "type": "ping",
                        "timestamp": datetime.now().isoformat(),
                        "count": heartbeat_count
                    }
                    ping_json = json.dumps(ping_data, ensure_ascii=False) + "\n"
                    client_socket.send(ping_json.encode('utf-8'))
                    heartbeat_count += 1
                    
                    # 每5秒发送一次心跳
                    time.sleep(5)
                    
                except Exception as e:
                    print(f"发送心跳包时出错: {e}")
                    break
                
        except Exception as e:
            print(f"处理客户端 {client_address} 时出错: {e}")
        finally:
            # 清理客户端连接
            try:
                client_socket.close()
            except:
                pass
            
            with self.lock:
                self.clients = [(sock, addr) for sock, addr in self.clients 
                              if sock != client_socket]
            
            print(f"客户端 {client_address} 已断开连接")
    
    def send_data(self, data: Dict[str, Any], max_retries: int = 3):
        """向所有连接的客户端发送数据。
        
        参数：
            data: 要发送的数据字典
            max_retries: 最大重试次数
        """
        if not self.running:
            return
        
        try:
            # 将数据转换为JSON字符串并添加换行符
            json_str = json.dumps(data, ensure_ascii=False) + "\n"
            json_bytes = json_str.encode('utf-8')
            
            # 向所有客户端发送数据
            with self.lock:
                disconnected_clients = []
                for client_socket, client_address in self.clients:
                    retries = 0
                    while retries < max_retries:
                        try:
                            # 设置发送超时
                            client_socket.settimeout(2.0)
                            bytes_sent = 0
                            while bytes_sent < len(json_bytes):
                                sent = client_socket.send(json_bytes[bytes_sent:])
                                if sent == 0:
                                    raise ConnectionError("连接已断开")
                                bytes_sent += sent
                            break  # 发送成功，跳出重试循环
                        except Exception as e:
                            retries += 1
                            if retries == max_retries:
                                print(f"向客户端 {client_address} 发送数据失败 ({max_retries}次重试): {e}")
                                disconnected_clients.append((client_socket, client_address))
                            else:
                                print(f"向客户端 {client_address} 发送数据失败，正在重试 ({retries}/{max_retries}): {e}")
                                time.sleep(0.5)  # 重试前等待短暂时间
                
                # 移除断开的客户端
                for client_socket, client_address in disconnected_clients:
                    self.clients.remove((client_socket, client_address))
                    try:
                        client_socket.close()
                    except:
                        pass
                    print(f"已移除断开的客户端: {client_address}")
                    
                # 打印当前连接数
                if self.clients:
                    print(f"当前连接的客户端数量: {len(self.clients)}")
                else:
                    print("警告：没有连接的客户端")
                        
        except Exception as e:
            print(f"发送数据时出错: {e}")
            
    def _check_client_connection(self, client_socket: socket.socket, client_address) -> bool:
        """检查客户端连接是否有效。
        
        参数：
            client_socket: 客户端socket
            client_address: 客户端地址
            
        返回：
            bool: 连接是否有效
        """
        try:
            # 尝试发送一个空的心跳包
            client_socket.settimeout(2.0)
            client_socket.send(b"\x00")
            return True
        except Exception as e:
            print(f"客户端 {client_address} 连接检查失败: {e}")
            return False
    
    def get_client_count(self) -> int:
        """获取当前连接的客户端数量。"""
        with self.lock:
            return len(self.clients)
    
    def is_running(self) -> bool:
        """检查服务器是否正在运行。"""
        return self.running


class DataGenerator:
    """数据生成器，用于生成符合UI界面要求的数据格式。"""
    
    def __init__(self):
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
    
    def generate_sample_data(self) -> Dict[str, Any]:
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


def main():
    """主函数，演示如何使用TCP服务器。"""
    # 创建TCP服务器
    server = TcpServer("127.0.0.1", 9001)
    data_generator = DataGenerator()
    
    try:
        # 启动服务器
        server.start()
        
        print("TCP服务器已启动，按 Ctrl+C 停止")
        print("等待客户端连接...")
        
        # 模拟数据发送
        while server.is_running():
            if server.get_client_count() > 0:
                # 生成并发送数据
                data = data_generator.generate_sample_data()
                server.send_data(data)
                print(f"已向 {server.get_client_count()} 个客户端发送数据")
            
            time.sleep(3)  # 每3秒发送一次数据
            
    except KeyboardInterrupt:
        print("\n正在停止服务器...")
    finally:
        server.stop()


if __name__ == "__main__":
    main()
