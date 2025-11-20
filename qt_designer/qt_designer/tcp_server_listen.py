# -*- coding: utf-8 -*-
"""TCP服务器端实现，仅用于监听客户端连接。

与tcp_server.py的区别：
- 不自动发送数据
- 只负责监听和接收连接
- 等待外部数据发送客户端连接
"""

import socket
import json
import time
import threading
from typing import Dict, Any, List
from datetime import datetime


class TcpServerListen:
    """TCP服务器，仅用于监听客户端连接，不自动发送数据。"""
    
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
            print("等待客户端连接...")
            
            # 启动客户端连接处理线程
            self._start_client_handler()
            
        except Exception as e:
            print(f"启动TCP服务器失败: {e}")
            raise
    
    def stop(self):
        """停止TCP服务器。"""
        self.running = False
        
        # 关闭所有客户端连接
        with self.lock:
            for client_socket, client_address in self.clients:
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
    
    def _start_client_handler(self):
        """启动客户端连接处理线程。"""
        def handle_clients():
            while self.running:
                try:
                    # 等待客户端连接
                    client_socket, client_address = self.server_socket.accept()
                    print(f"新客户端连接: {client_address}")
                    
                    # 将客户端添加到列表
                    with self.lock:
                        self.clients.append((client_socket, client_address))
                    
                    print(f"当前连接的客户端数量: {len(self.clients)}")
                    
                    # 为该客户端启动读取线程：接收其发来的每一行并广播给其他客户端
                    t = threading.Thread(
                        target=self._handle_client,
                        args=(client_socket, client_address),
                        daemon=True
                    )
                    t.start()
                    
                except Exception as e:
                    if self.running:
                        print(f"接受客户端连接时出错: {e}")
                    break
        
        # 启动处理线程
        self.client_handler_thread = threading.Thread(target=handle_clients, daemon=True)
        self.client_handler_thread.start()

    def _handle_client(self, client_socket: socket.socket, client_address):
        """读取单个客户端的逐行数据并广播给其他客户端。"""
        buffer = b""
        try:
            client_socket.settimeout(0.5)
            while self.running:
                try:
                    chunk = client_socket.recv(4096)
                    if not chunk:
                        break
                    buffer += chunk
                    while b"\n" in buffer:
                        line, buffer = buffer.split(b"\n", 1)
                        line = line.strip().rstrip(b"\r")
                        if not line:
                            continue
                        # 简单验证：尽量确保是JSON对象，但即使解析失败也原样广播
                        try:
                            _ = json.loads(line.decode("utf-8", errors="ignore"))
                        except Exception:
                            pass
                        self._broadcast(line + b"\n", exclude_socket=client_socket)
                except socket.timeout:
                    continue
                except Exception as e:
                    print(f"客户端 {client_address} 读取异常: {e}")
                    break
        finally:
            # 清理客户端
            try:
                client_socket.close()
            except Exception:
                pass
            with self.lock:
                self.clients = [(s, a) for s, a in self.clients if s is not client_socket]
            print(f"客户端已断开: {client_address}")

    def _broadcast(self, data_bytes: bytes, exclude_socket: socket.socket = None):
        """向所有连接的客户端广播数据，排除来源端。"""
        disconnected = []
        with self.lock:
            for s, addr in list(self.clients):
                if exclude_socket is not None and s is exclude_socket:
                    continue
                try:
                    s.settimeout(2.0)
                    total = 0
                    while total < len(data_bytes):
                        sent = s.send(data_bytes[total:])
                        if sent == 0:
                            raise ConnectionError("连接已断开")
                        total += sent
                except Exception as e:
                    print(f"广播到 {addr} 失败: {e}")
                    disconnected.append((s, addr))
        # 移除断开的客户端
        for s, addr in disconnected:
            with self.lock:
                if (s, addr) in self.clients:
                    self.clients.remove((s, addr))
            try:
                s.close()
            except Exception:
                pass
            print(f"已移除断开的客户端: {addr}")
    
    def send_data(self, data: Dict[str, Any]):
        """向所有连接的客户端发送数据。
        
        参数：
            data: 要发送的数据字典
        """
        if not self.clients:
            print("警告：没有连接的客户端")
            return

        # 将数据转换为JSON字符串
        try:
            json_data = json.dumps(data, ensure_ascii=False)
            json_bytes = (json_data + '\n').encode('utf-8')
        except Exception as e:
            print(f"序列化数据失败: {e}")
            return

        disconnected_clients = []

        # 向所有客户端发送数据
        try:
            with self.lock:
                for client_socket, client_address in list(self.clients):
                    # 先检查连接
                    if not self._check_client_connection(client_socket, client_address):
                        disconnected_clients.append((client_socket, client_address))
                        continue

                    # 带重试的发送
                    max_retries = 3
                    retries = 0
                    while retries < max_retries:
                        try:
                            client_socket.settimeout(2.0)
                            bytes_sent = 0
                            while bytes_sent < len(json_bytes):
                                sent = client_socket.send(json_bytes[bytes_sent:])
                                if sent == 0:
                                    raise ConnectionError("连接已断开")
                                bytes_sent += sent
                            break
                        except Exception as e:
                            retries += 1
                            if retries == max_retries:
                                print(f"向客户端 {client_address} 发送数据失败 ({max_retries}次重试): {e}")
                                disconnected_clients.append((client_socket, client_address))
                            else:
                                print(f"向客户端 {client_address} 发送数据失败，正在重试 ({retries}/{max_retries}): {e}")
                                time.sleep(0.5)

            # 移除断开的客户端
            for client_socket, client_address in disconnected_clients:
                if (client_socket, client_address) in self.clients:
                    self.clients.remove((client_socket, client_address))
                try:
                    client_socket.close()
                except Exception:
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


def main():
    """主函数，启动仅监听的TCP服务器。"""
    # 创建TCP服务器
    server = TcpServerListen("127.0.0.1", 9001)
    
    try:
        # 启动服务器
        server.start()
        
        print("TCP服务器已启动，按 Ctrl+C 停止")
        print("等待客户端连接...")
        print("注意：此服务器不会自动发送数据")
        print("请使用数据发送客户端来发送数据")
        
        # 保持服务器运行
        while server.is_running():
            time.sleep(1)
            
    except KeyboardInterrupt:
        print("\n正在停止服务器...")
    finally:
        server.stop()


if __name__ == "__main__":
    main()
