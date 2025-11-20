# -*- coding: utf-8 -*-
"""项目配置文件。

包含项目的各种配置参数和常量。
"""

import os
import platform

# 项目信息
PROJECT_NAME = "Qt Designer"
PROJECT_VERSION = "1.3.0"
PROJECT_DESCRIPTION = "基于PyQt5的专业化UI项目，支持实时数据监控和硬件监控"

# 系统信息
SYSTEM_INFO = {
    "platform": platform.system(),
    "version": platform.version(),
    "machine": platform.machine(),
    "processor": platform.processor()
}

# 硬件监控配置
HARDWARE_MONITOR_CONFIG = {
    "update_interval": 1.0,  # 更新间隔（秒）
    "windows_required_packages": ["psutil"],
    "linux_required_packages": []
}

# TCP服务器配置
TCP_SERVER_CONFIG = {
    "default_port": 8888,
    "default_host": "localhost",
    "update_interval": 1.0,
    "max_connections": 10
}

# UI配置
UI_CONFIG = {
    "window_title": f"{PROJECT_NAME} v{PROJECT_VERSION}",
    "window_size": (1200, 800),
    "min_window_size": (800, 600),
    "theme": "default"  # default, dark, custom
}

# 资源文件路径
RESOURCE_PATHS = {
    "images": "./qt_designer/assets/",
    "data": "./data.json",
    "docs": "./docs/"
}

# 日志配置
LOG_CONFIG = {
    "level": "INFO",
    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    "file": "app.log"
}

# 数据源配置
DATA_SOURCE_CONFIG = {
    "default_type": "random",  # random, file, tcp
    "file_path": "./data.json",
    "tcp_port": 8888
}

def get_resource_path(resource_type: str, filename: str) -> str:
    """获取资源文件的完整路径。
    
    参数:
        resource_type: 资源类型 (images, data, docs)
        filename: 文件名
    
    返回:
        完整的文件路径
    """
    base_path = RESOURCE_PATHS.get(resource_type, "")
    return os.path.join(base_path, filename)

def is_windows() -> bool:
    """检查是否为Windows系统。"""
    return platform.system() == "Windows"

def is_linux() -> bool:
    """检查是否为Linux系统。"""
    return platform.system() == "Linux"

def get_system_info() -> dict:
    """获取系统信息。"""
    return SYSTEM_INFO.copy()
