# -*- coding: utf-8 -*-
"""基于 TCP 的逐行 JSON 流数据客户端。

协议约定：
- 服务器按行推送 JSON（以 `\n` 分隔，可带 `\r`）；
- 每行 JSON 应可被 `json.loads` 解析为 dict；
- 本客户端负责粘包处理与行切分，并通过 `dataReady` 发出规范化数据。

线程与生命周期：
- 建议将 `TcpClientWorker` 移动到独立 `QThread` 中运行；
- 调用 `start()` 后进入重连循环；调用 `stop()` 退出循环并关闭 socket；
- 发生异常时发出 `statusChanged` 提示并按间隔重连。
"""

import socket
import json
import time
import select
from typing import Dict, Any
from PyQt5.QtCore import QObject, pyqtSignal, pyqtSlot


class TcpClientWorker(QObject):
    """TCP 客户端工作对象：从服务器接收逐行 JSON 并发出数据信号。
    
    支持两种模式：
    1. 主动连接模式：客户端主动连接到服务器
    2. 监听模式：客户端监听端口，等待服务器连接
    """

    dataReady = pyqtSignal(dict)
    """当成功解析到一行 JSON 时发出，负载为规范化字典。"""

    statusChanged = pyqtSignal(str, bool)
    """状态变化信号：msg 描述状态，ok 表示是否在线/正常。"""

    def __init__(self, host: str, port: int, reconnect_sec: float = 3.0, listen_mode: bool = False, parent=None):
        """构造函数。

        参数：
            host: 服务器地址
            port: 服务器端口
            reconnect_sec: 断线后的重连间隔秒数
            listen_mode: 是否使用监听模式（True=监听模式，False=连接模式）
        """
        super().__init__(parent)
        self._host = host
        self._port = port
        self._reconnect_sec = reconnect_sec
        self._listen_mode = listen_mode
        self._want_run = False
        self._sock = None  # type: ignore
        self._server_sock = None  # type: ignore  # 监听模式下的服务器socket
        self._buffer = b""
        self._has_received = False  # 是否收到过有效数据

    @pyqtSlot()
    def start(self):
        """进入连接/重连循环并开始读取数据。"""
        self._want_run = True
        if self._listen_mode:
            self._listen_loop()
        else:
            while self._want_run:
                try:
                    self._connect()
                    # 仅建立TCP连接，不代表开始传输数据
                    self.statusChanged.emit("正在监听，等待服务器响应", False)
                    self._read_loop()
                except Exception as exc:
                    self.statusChanged.emit(f"断开: {exc}", False)
                    self._close()
                    if not self._want_run:
                        break
                    time.sleep(self._reconnect_sec)

    @pyqtSlot()
    def stop(self):
        """请求停止并关闭底层连接。"""
        self._want_run = False
        self._close()
        self._close_server()

    # ---------- internals ----------
    def _connect(self):
        """建立到服务器的阻塞 socket 连接（设置较短超时以便及时停机）。"""
        self._buffer = b""
        self._has_received = False
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(10.0)  # 增加连接超时时间
        try:
            s.connect((self._host, self._port))
            s.settimeout(0.5)  # 便于及时响应 stop()
            self._sock = s
            print(f"TCP客户端已连接到服务器 {self._host}:{self._port}")
        except Exception as e:
            s.close()
            raise ConnectionError(f"连接失败: {e}")

    def _close(self):
        """安全关闭 socket 并清理句柄。"""
        try:
            if self._sock:
                try:
                    self._sock.shutdown(socket.SHUT_RDWR)
                except Exception:
                    pass
                self._sock.close()
        except Exception:
            pass
        self._sock = None
        self._has_received = False

    def _close_server(self):
        """安全关闭服务器 socket 并清理句柄。"""
        try:
            if self._server_sock:
                try:
                    self._server_sock.shutdown(socket.SHUT_RDWR)
                except Exception:
                    pass
                self._server_sock.close()
        except Exception:
            pass
        self._server_sock = None

    def _listen_loop(self):
        """监听模式的主循环：等待服务器连接并处理数据。"""
        try:
            self._start_listening()
            # 监听阶段尚未建立连接：显示“正在监听，等待服务器响应”，并标记为非在线
            self.statusChanged.emit(f"正在监听，等待服务器响应 {self._host}:{self._port}", False)
            
            while self._want_run and self._server_sock:
                try:
                    # 等待客户端连接
                    rlist, _, _ = select.select([self._server_sock], [], [], 0.5)
                    if not rlist:
                        continue
                    
                    client_sock, client_addr = self._server_sock.accept()
                    # 握手成功仅代表TCP就绪，尚未收到数据
                    self.statusChanged.emit(f"正在监听，等待服务器响应: {client_addr}", False)
                    
                    # 处理客户端连接
                    self._sock = client_sock
                    self._buffer = b""
                    self._has_received = False
                    self._read_loop()
                    
                except socket.timeout:
                    continue
                except Exception as exc:
                    if self._want_run:
                        self.statusChanged.emit(f"监听异常: {exc}", False)
                        time.sleep(self._reconnect_sec)
                        
        except Exception as exc:
            self.statusChanged.emit(f"启动监听失败: {exc}", False)

    def _start_listening(self):
        """启动TCP监听。"""
        self._server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._server_sock.settimeout(0.5)  # 便于及时响应 stop()
        self._server_sock.bind((self._host, self._port))
        self._server_sock.listen(1)  # 只允许一个连接

    def _normalize(self, d: Dict[str, Any]) -> Dict[str, Any]:
        """将上游字典宽松地归一化为 UI 期望结构。
        
        注意：CPU和内存使用率现在由硬件监控模块提供，不再从TCP接收。
        忽略ping和welcome消息，只处理实际数据。
        """
        # 忽略ping和welcome消息
        if d.get("type") in ["ping", "welcome"]:
            return None
            
        return {
            "enemy_info": d.get("enemy_info", []),
            "ally_info": d.get("ally_info", []),
            "self_info": d.get("self_info", {}),
            "string_1": d.get("string_1", ""),
            "string_2": d.get("string_2", ""),
            # CPU和内存使用率现在由硬件监控模块提供，不再从TCP接收
        }

    def _read_loop(self):
        """主读取循环：处理粘包并按行解析 JSON。"""
        while self._want_run and self._sock:
            try:
                rlist, _, _ = select.select([self._sock], [], [], 0.5)
                if not rlist:
                    continue
                chunk = self._sock.recv(4096)
                if not chunk:
                    raise ConnectionError("对端关闭")
                self._buffer += chunk
                while b"\n" in self._buffer:
                    line, self._buffer = self._buffer.split(b"\n", 1)
                    line = line.strip().rstrip(b"\r")
                    if not line:
                        continue
                    try:
                        obj = json.loads(line.decode("utf-8", errors="ignore"))
                        normalized_data = self._normalize(obj)
                        if normalized_data is not None:  # 只发送有效数据
                            # 第一次收到有效数据时，宣告连接成功
                            if not self._has_received:
                                self._has_received = True
                                self.statusChanged.emit("连接成功", True)
                            self.dataReady.emit(normalized_data)
                    except Exception as e:
                        self.statusChanged.emit(f"解析失败: {e}", True)
            except socket.timeout:
                continue
            except Exception as exc:
                raise exc


