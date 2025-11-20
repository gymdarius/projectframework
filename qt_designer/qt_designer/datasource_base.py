# -*- coding: utf-8 -*-
"""数据源抽象接口定义。

用法约定：
- 任意数据源（随机/文件/TCP/自定义等）应继承 `AbstractDataSource`；
- 子类负责在自己的线程上下文中创建/释放资源（如 QTimer、socket 等）；
- 当有新的数据可供 UI 消费时，通过 `dataReady` 信号发送统一字典结构（参考 `datasource.adapter`）；
- 通过 `statusChanged` 信号向 UI 报告连接/运行状态与消息，便于状态栏显示。

线程模型建议：
- 在主线程创建 `QThread`，将数据源实例 moveToThread 后由该线程的 `started` 触发 `start()`；
- `stop()` 需要可重入、幂等，确保在关闭时不产生跨线程错误。
"""
from typing import Dict, Any
from PyQt5.QtCore import QObject, pyqtSignal, pyqtSlot


class AbstractDataSource(QObject):
    dataReady = pyqtSignal(dict)
    """新数据就绪信号：
    负载为 dict，字段建议符合统一结构键集（enemy_info、ally_info、self_info、string_1、string_2、memory_usage、cpu_usage）。
    """

    statusChanged = pyqtSignal(str, bool)
    """状态变化信号：
    参数：msg(str) 状态消息；ok(bool) True 表示在线/运行，False 表示断开/异常。
    """

    def __init__(self, parent=None):
        super().__init__(parent)

    @pyqtSlot()
    def start(self):  # pragma: no cover - 接口定义
        """启动数据源。

        子类应在此创建并启动内部计时器/连接等资源，并在合适时机通过 `dataReady` 发出数据。
        建议：避免在该方法中进行阻塞操作，以免阻塞其所属线程的事件循环。
        """
        pass

    @pyqtSlot()
    def stop(self):  # pragma: no cover - 接口定义
        """停止数据源并释放资源。

        子类应在此安全关闭 socket/定时器/文件句柄等；该方法需幂等，可多次调用不出错。
        """
        pass


