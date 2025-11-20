# 🚀 智能空战火力打击小助手

一个基于PyQt5的实时数据监控系统，支持TCP数据流、文件数据和随机数据源，专为战术指挥与控制场景设计。

## 📋 项目概述

本项目是一个专业化的信息展示面板，能够实时显示敌方目标、友方单位、自身状态、系统资源等信息。支持多种数据源，具备现代化的暗色主题界面和响应式布局。

## ✨ 主要功能

### 🎯 核心功能
- **实时数据监控**: 支持TCP、文件、随机三种数据源
- **多信息展示**: 敌方目标、友方单位、自身状态、系统资源
- **自动监听**: UI启动后自动连接TCP服务器并持续监听数据
- **响应式界面**: 支持窗口缩放和布局调整
- **硬件监控**: 实时显示CPU和内存使用率

### 🎨 界面特性
- **现代化设计**: 暗色主题，专业军事风格
- **卡片化布局**: 信息分组清晰，易于阅读
- **实时更新**: 数据自动刷新，无需手动操作
- **状态指示**: 连接状态、数据源状态实时显示

## 🏗️ 项目结构

```
qt_designer/
├── main.py                    # 主启动脚本
├── requirements.txt           # 依赖包列表
├── data.json                  # 示例数据文件
├── config.py                  # 配置文件
├── README.md                  # 项目说明文档
├── qt_designer/               # 核心模块
│   ├── pro_ui.py             # 主UI界面
│   ├── tcp_server.py         # TCP服务器（含示例自动发送）
│   ├── tcp_server_listen.py  # 仅监听服务器（不自动发送）
│   ├── tcp_source.py         # TCP客户端
│   ├── data_sender.py        # 独立数据发送客户端（推荐）
│   ├── mutil_gen.py          # 随机数据生成
│   ├── hardware_monitor.py   # 硬件监控
│   ├── datasource/           # 数据源适配器
│   │   └── adapter.py
│   └── assets/               # 资源文件
│       ├── 2.png
│       └── pic.jpg
└── docs/                     # 文档目录
    ├── HARDWARE_MONITOR_README.md
    ├── STARTUP_METHODS.md
    ├── TCP_DATA_FORMAT.md
    └── TCP_SERVER_README.md
```

## 🚀 快速开始

### 环境要求
- Python 3.7+
- PyQt5
- psutil (Windows环境)

### 安装依赖
```bash
pip install -r requirements.txt
```

### 启动方式

#### 方法1: 自动监听模式（一键演示）
```bash
python main.py --auto
```
**功能**: 自动启动TCP服务器和UI界面，并自动发送示例数据

#### 方法2: 默认模式
```bash
python main.py
```
**功能**: 启动UI界面，自动连接到TCP服务器（需要服务器已运行）

#### 方法3: 分离式启动（推荐日常调试）
```bash
# 终端1：启动仅监听的TCP服务器 + UI（不发送数据）
python main.py --listen

# 终端2：启动数据发送客户端（可随时启停）
python main.py --sender
```

#### 方法4: 其他模式
```bash
# 仅启动TCP服务器
python main.py --server

# 仅启动UI界面
python main.py --ui-only

# 仅启动数据发送客户端
python main.py --sender

# 检查依赖
python main.py --check

# 运行硬件测试
python main.py --test
```

## 📊 数据源配置

### TCP数据源（默认）
- **服务器地址**: 127.0.0.1:9001
- **数据格式**: JSON (UTF-8编码)
- **更新频率**: 由发送端控制（`data_sender.py` 默认每3秒）
- **自动重连**: 断线后3秒重试

### 文件数据源
- **文件路径**: data.json
- **数据格式**: JSON
- **更新频率**: 每1秒一次

### 随机数据源
- **数据生成**: 基于mutil_gen.py
- **更新频率**: 每1秒一次
- **用途**: 开发测试

## 🎛️ 界面说明

### 主界面布局
- **顶部区域**: 敌方信息、系统资源、实时告警
- **中部区域**: 标题展示和图片显示
- **底部区域**: 自身信息、通信状态、友方信息

### 数据字段说明
- **敌方信息**: 名称、经度、纬度、高度、速度、方向
- **友方信息**: 名称、经度、纬度、高度、速度、方向
- **自身信息**: 经度、纬度、高度、速度、方向
- **系统资源**: CPU使用率、内存使用率
- **状态信息**: 实时告警、通信状态

## ⚙️ 自定义配置

### 修改数据源
1. **TCP 发送数据（推荐）**
   - 位置：`qt_designer/data_sender.py`
   - 修改生成内容：编辑 `DataSender._generate_sample_data()` 中的字段
   - 修改发送频率：`DataSender.start_sending(interval=秒)` 或默认 `self.interval`
   - 单次发送：调用 `DataSender.send_single_data()`
2. **服务器端示例数据（自动模式用）**
   - 位置：`qt_designer/tcp_server.py`
   - 方法：`DataGenerator.generate_sample_data()`
3. **随机数据**
   - 位置：`qt_designer/mutil_gen.py`
   - 方法：各类 `get_*` 函数
4. **文件数据**
   - 位置：项目根目录 `data.json`

### 修改界面主题
编辑 `qt_designer/pro_ui.py` 中的样式常量：
- `APP_STYLESHEET`: 暗色主题
- `APP_STYLESHEET_LIGHT`: 亮色主题
- `APP_STYLESHEET_MIL_GREEN`: 军事绿主题
- `APP_STYLESHEET_ALERT_RED`: 警戒红主题

### 修改网络配置
- **服务器监听**：`qt_designer/tcp_server_listen.py` 或 `qt_designer/tcp_server.py`（host、port）
- **发送目标**：`qt_designer/data_sender.py` 的 `DataSender(host, port)`
- **UI连接**：`qt_designer/pro_ui.py` 中 TCP 源配置（保持与服务器一致）

## 🔧 故障排除

### 常见问题

#### 问题1: UI显示"离线"状态
**原因**: TCP服务器未启动
**解决**: 运行 `python qt_designer/tcp_server.py`

#### 问题2: 端口被占用
**原因**: 9001端口被其他程序占用
**解决**: 修改端口号或关闭占用端口的程序

#### 问题3: 数据不更新
**原因**: 未启动数据发送客户端或连接不成功，或网络/防火墙问题
**解决**:
- 在另一终端运行：`python main.py --sender`
- 确认 `data_sender.py` 目标地址与端口正确
- 检查网络连接和防火墙设置

#### 问题4: 界面样式异常
**原因**: PyQt5版本兼容性问题
**解决**: 更新PyQt5到最新版本

### 调试模式
```bash
# 启用详细日志
python main.py --check

# 检查TCP连接
netstat -an | findstr 9001
```

## 📚 技术文档

### 数据格式
```json
{
  "enemy_info": [
    {
      "name": "目标名称",
      "longitude": 116.3974,
      "latitude": 39.9093,
      "altitude": 1500.0,
      "speed": 280.0,
      "direction": 45
    }
  ],
  "ally_info": [...],
  "self_info": {...},
  "string_1": "实时告警信息",
  "string_2": "通信状态信息",
  "timestamp": "2024-01-01T12:00:00"
}
```

### 网络协议
- **协议**: TCP Socket
- **编码**: UTF-8
- **分隔符**: `\n`
- **重连机制**: 自动重连，3秒间隔

### 线程架构
- **UI线程**: 主界面更新
- **TCP线程**: 网络通信
- **硬件监控线程**: 系统资源监控
- **数据生成线程**: 随机数据生成

## 🎯 使用场景

### 军事仿真
- 空战态势显示
- 目标跟踪监控
- 友军协调指挥

### 工业监控
- 设备状态监控
- 实时数据展示
- 告警信息管理

### 教学演示
- 数据可视化教学
- 网络通信演示
- 界面设计参考

## 🤝 贡献指南

### 开发环境设置
1. 克隆项目到本地
2. 安装依赖: `pip install -r requirements.txt`
3. 运行测试: `python main.py --check`

### 代码规范
- 使用Python 3.7+语法
- 遵循PEP 8编码规范
- 添加适当的注释和文档字符串

### 提交规范
- 提交信息使用中文
- 描述清楚修改内容
- 测试通过后再提交


## 🙏 致谢

感谢所有为项目做出贡献的开发者和用户。

---

**智能空战火力打击小助手** - 让数据监控更智能，让决策更精准！