# -*- coding: utf-8 -*-
"""跨平台硬件监控模块。

该模块用于在Linux和Windows环境下获取CPU和内存使用率等硬件信息。
适用于开发板等嵌入式Linux环境和Windows开发测试环境。
"""

import os
import time
import threading
import platform
from typing import Dict, Any, Optional
from PyQt5.QtCore import QObject, pyqtSignal, QTimer

# Windows环境下的额外导入
if platform.system() == "Windows":
    try:
        import psutil
    except ImportError:
        print("警告: 在Windows环境下需要安装psutil库来获取硬件信息")
        print("请运行: pip install psutil")
        psutil = None


class HardwareMonitor(QObject):
    """跨平台硬件监控器，用于获取CPU和内存使用率。"""
    
    # 信号：硬件信息更新时发出
    hardwareInfoUpdated = pyqtSignal(dict)
    """硬件信息更新信号，负载包含cpu_usage和memory_usage"""
    
    def __init__(self, update_interval: float = 1.0, parent=None):
        """初始化硬件监控器。
        
        参数：
            update_interval: 更新间隔（秒）
        """
        super().__init__(parent)
        self.update_interval = update_interval
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._update_hardware_info)
        self.running = False
        
        # 用于计算CPU使用率
        self._last_cpu_times = None
        self._last_update_time = None
    
    def start(self):
        """开始监控硬件信息。"""
        if not self.running:
            self.running = True
            self.timer.start(int(self.update_interval * 1000))  # 转换为毫秒
            print("硬件监控已启动")
    
    def stop(self):
        """停止监控硬件信息。"""
        if self.running:
            self.running = False
            self.timer.stop()
            print("硬件监控已停止")
    
    def get_hardware_info(self) -> Dict[str, Any]:
        """获取当前硬件信息。
        
        返回：
            包含cpu_usage和memory_usage的字典
        """
        return {
            "cpu_usage": self._get_cpu_usage(),
            "memory_usage": self._get_memory_usage()
        }
    
    def _update_hardware_info(self):
        """更新硬件信息并发出信号。"""
        try:
            hardware_info = self.get_hardware_info()
            self.hardwareInfoUpdated.emit(hardware_info)
        except Exception as e:
            print(f"获取硬件信息失败: {e}")
    
    def _get_cpu_usage(self) -> int:
        """获取CPU使用率。
        
        返回：
            CPU使用率百分比 (0-100)
        """
        if platform.system() == "Windows":
            return self._get_cpu_usage_windows()
        else:
            return self._get_cpu_usage_linux()
    
    def _get_cpu_usage_windows(self) -> int:
        """Windows环境下获取CPU使用率。"""
        try:
            if psutil is None:
                print("Windows环境下需要安装psutil库")
                return 0
            
            # 使用psutil获取CPU使用率
            cpu_percent = psutil.cpu_percent(interval=0.1)
            return int(cpu_percent)
            
        except Exception as e:
            print(f"Windows环境下获取CPU使用率失败: {e}")
            return 0
    
    def _get_cpu_usage_linux(self) -> int:
        """Linux环境下获取CPU使用率。"""
        try:
            # 读取/proc/stat文件获取CPU信息
            with open('/proc/stat', 'r') as f:
                cpu_line = f.readline().strip()
            
            # 解析CPU时间
            cpu_times = [int(x) for x in cpu_line.split()[1:]]
            current_time = time.time()
            
            if self._last_cpu_times is not None and self._last_update_time is not None:
                # 计算CPU使用率
                time_diff = current_time - self._last_update_time
                cpu_diff = [cpu_times[i] - self._last_cpu_times[i] for i in range(len(cpu_times))]
                
                # CPU使用率 = (user + nice + system + irq + softirq + steal) / total * 100
                idle_time = cpu_diff[3]  # idle时间
                total_time = sum(cpu_diff)
                
                if total_time > 0:
                    cpu_usage = int((total_time - idle_time) / total_time * 100)
                    cpu_usage = max(0, min(100, cpu_usage))  # 限制在0-100范围内
                else:
                    cpu_usage = 0
            else:
                cpu_usage = 0
            
            # 保存当前状态用于下次计算
            self._last_cpu_times = cpu_times
            self._last_update_time = current_time
            
            return cpu_usage
            
        except Exception as e:
            print(f"Linux环境下获取CPU使用率失败: {e}")
            return 0
    
    def _get_memory_usage(self) -> int:
        """获取内存使用率。
        
        返回：
            内存使用率百分比 (0-100)
        """
        if platform.system() == "Windows":
            return self._get_memory_usage_windows()
        else:
            return self._get_memory_usage_linux()
    
    def _get_memory_usage_windows(self) -> int:
        """Windows环境下获取内存使用率。"""
        try:
            if psutil is None:
                print("Windows环境下需要安装psutil库")
                return 0
            
            # 使用psutil获取内存使用率
            memory = psutil.virtual_memory()
            return int(memory.percent)
            
        except Exception as e:
            print(f"Windows环境下获取内存使用率失败: {e}")
            return 0
    
    def _get_memory_usage_linux(self) -> int:
        """Linux环境下获取内存使用率。"""
        try:
            # 读取/proc/meminfo文件获取内存信息
            with open('/proc/meminfo', 'r') as f:
                meminfo = f.read()
            
            # 解析内存信息
            meminfo_dict = {}
            for line in meminfo.split('\n'):
                if ':' in line:
                    key, value = line.split(':', 1)
                    meminfo_dict[key.strip()] = int(value.strip().split()[0])
            
            # 计算内存使用率
            total_mem = meminfo_dict.get('MemTotal', 0)
            available_mem = meminfo_dict.get('MemAvailable', 0)
            
            if total_mem > 0:
                used_mem = total_mem - available_mem
                memory_usage = int(used_mem / total_mem * 100)
                memory_usage = max(0, min(100, memory_usage))  # 限制在0-100范围内
            else:
                memory_usage = 0
            
            return memory_usage
            
        except Exception as e:
            print(f"Linux环境下获取内存使用率失败: {e}")
            return 0


class HardwareMonitorThread(QObject):
    """在独立线程中运行的硬件监控器。"""
    
    hardwareInfoUpdated = pyqtSignal(dict)
    
    def __init__(self, update_interval: float = 1.0, parent=None):
        super().__init__(parent)
        self.update_interval = update_interval
        self.running = False
        self.thread = None
        
        # 用于计算CPU使用率
        self._last_cpu_times = None
        self._last_update_time = None
    
    def start(self):
        """启动硬件监控线程。"""
        if not self.running:
            self.running = True
            self.thread = threading.Thread(target=self._monitor_loop, daemon=True)
            self.thread.start()
            print("硬件监控线程已启动")
    
    def stop(self):
        """停止硬件监控线程。"""
        self.running = False
        if self.thread:
            self.thread.join(timeout=2)
        print("硬件监控线程已停止")
    
    def _monitor_loop(self):
        """监控循环。"""
        while self.running:
            try:
                hardware_info = self._get_hardware_info()
                self.hardwareInfoUpdated.emit(hardware_info)
            except Exception as e:
                print(f"硬件监控异常: {e}")
            
            time.sleep(self.update_interval)
    
    def _get_hardware_info(self) -> Dict[str, Any]:
        """获取硬件信息。"""
        return {
            "cpu_usage": self._get_cpu_usage(),
            "memory_usage": self._get_memory_usage()
        }
    
    def _get_cpu_usage(self) -> int:
        """获取CPU使用率。"""
        if platform.system() == "Windows":
            return self._get_cpu_usage_windows()
        else:
            return self._get_cpu_usage_linux()
    
    def _get_cpu_usage_windows(self) -> int:
        """Windows环境下获取CPU使用率。"""
        try:
            if psutil is None:
                print("Windows环境下需要安装psutil库")
                return 0
            
            # 使用psutil获取CPU使用率
            cpu_percent = psutil.cpu_percent(interval=0.1)
            return int(cpu_percent)
            
        except Exception as e:
            print(f"Windows环境下获取CPU使用率失败: {e}")
            return 0
    
    def _get_cpu_usage_linux(self) -> int:
        """Linux环境下获取CPU使用率。"""
        try:
            with open('/proc/stat', 'r') as f:
                cpu_line = f.readline().strip()
            
            cpu_times = [int(x) for x in cpu_line.split()[1:]]
            current_time = time.time()
            
            if self._last_cpu_times is not None and self._last_update_time is not None:
                time_diff = current_time - self._last_update_time
                cpu_diff = [cpu_times[i] - self._last_cpu_times[i] for i in range(len(cpu_times))]
                
                idle_time = cpu_diff[3]
                total_time = sum(cpu_diff)
                
                if total_time > 0:
                    cpu_usage = int((total_time - idle_time) / total_time * 100)
                    cpu_usage = max(0, min(100, cpu_usage))
                else:
                    cpu_usage = 0
            else:
                cpu_usage = 0
            
            self._last_cpu_times = cpu_times
            self._last_update_time = current_time
            
            return cpu_usage
            
        except Exception as e:
            print(f"Linux环境下获取CPU使用率失败: {e}")
            return 0
    
    def _get_memory_usage(self) -> int:
        """获取内存使用率。"""
        if platform.system() == "Windows":
            return self._get_memory_usage_windows()
        else:
            return self._get_memory_usage_linux()
    
    def _get_memory_usage_windows(self) -> int:
        """Windows环境下获取内存使用率。"""
        try:
            if psutil is None:
                print("Windows环境下需要安装psutil库")
                return 0
            
            # 使用psutil获取内存使用率
            memory = psutil.virtual_memory()
            return int(memory.percent)
            
        except Exception as e:
            print(f"Windows环境下获取内存使用率失败: {e}")
            return 0
    
    def _get_memory_usage_linux(self) -> int:
        """Linux环境下获取内存使用率。"""
        try:
            with open('/proc/meminfo', 'r') as f:
                meminfo = f.read()
            
            meminfo_dict = {}
            for line in meminfo.split('\n'):
                if ':' in line:
                    key, value = line.split(':', 1)
                    meminfo_dict[key.strip()] = int(value.strip().split()[0])
            
            total_mem = meminfo_dict.get('MemTotal', 0)
            available_mem = meminfo_dict.get('MemAvailable', 0)
            
            if total_mem > 0:
                used_mem = total_mem - available_mem
                memory_usage = int(used_mem / total_mem * 100)
                memory_usage = max(0, min(100, memory_usage))
            else:
                memory_usage = 0
            
            return memory_usage
            
        except Exception as e:
            print(f"Linux环境下获取内存使用率失败: {e}")
            return 0


def test_hardware_monitor():
    """测试硬件监控功能（跨平台）。"""
    import sys
    from PyQt5.QtWidgets import QApplication
    from PyQt5.QtCore import QTimer
    
    print(f"当前操作系统: {platform.system()}")
    if platform.system() == "Windows":
        if psutil is None:
            print("错误: Windows环境下需要安装psutil库")
            print("请运行: pip install psutil")
            return
        else:
            print("psutil库已安装，可以使用Windows硬件监控功能")
    
    app = QApplication(sys.argv)
    
    monitor = HardwareMonitor(update_interval=1.0)
    monitor.hardwareInfoUpdated.connect(lambda info: print(f"硬件信息: CPU={info['cpu_usage']}%, 内存={info['memory_usage']}%"))
    
    monitor.start()
    
    # 运行10秒后退出
    QTimer.singleShot(10000, app.quit)
    
    sys.exit(app.exec_())


if __name__ == "__main__":
    test_hardware_monitor()
