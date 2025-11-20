# 集成服务器-客户端空战仿真系统

## 系统概述

该系统将ArkSim仿真环境与专家系统和神经网络模型整合，实现分布式空战仿真。每个友方飞机作为独立的客户端，可选择使用专家系统或神经网络模型进行决策。

## 系统架构

```
中央服务器 (integrated_server.py)
├── ArkSim仿真环境集成
├── 状态广播管理
├── 动作收集和整合
└── 环境交互控制

客户端 (integrated_client.py)
├── 专家系统决策模块
├── 神经网络模型决策模块
├── 状态处理和特征提取
└── 网络通信管理
```

## 主要文件说明

### 核心文件
- `integrated_server.py` - 集成中央服务器
- `integrated_client.py` - 集成飞机客户端
- `start_distributed_simulation.py` - 分布式仿真启动脚本

### 配置文件
- `configs/server_config.yaml` - 服务器配置
- `configs/client_config.yaml` - 客户端配置（专家系统模式）
- `configs/client_neural_config.yaml` - 神经网络客户端配置
- `configs/demo_config.yaml` - 演示模式配置

## 快速开始

### 1. 环境准备

确保已安装所有依赖：
```bash
pip install torch numpy yaml pyyaml
```

确保ArkSim服务正在运行，并且scenario文件路径正确。

### 2. 演示模式（仅服务器）

```bash
# 启动演示模式，不需要客户端
python integrated_server.py --config configs/demo_config.yaml
```

### 3. 分布式模式

#### 方法1：使用启动脚本（推荐）

```bash
# 默认使用专家系统
python start_distributed_simulation.py

# 指定决策模式：第一个客户端用专家系统，第二个用神经网络
python start_distributed_simulation.py --decision_modes expert_system neural_network

# 使用自定义配置
python start_distributed_simulation.py --server_config configs/server_config.yaml --client_config configs/client_config.yaml
```

#### 方法2：手动启动

```bash
# 终端1：启动服务器
python integrated_server.py --config configs/server_config.yaml

# 终端2：启动客户端1（专家系统）
python integrated_client.py --aircraft_id blue_1 --config configs/client_config.yaml

# 终端3：启动客户端2（神经网络）
python integrated_client.py --aircraft_id blue_2 --config configs/client_domestic_config.yaml
```

## 配置说明

### 服务器配置

```yaml
# configs/server_config.yaml
network:
  host: '127.0.0.1'
  port: 65432

arksim_env:
  service_address: "tcp://127.0.0.1:60004"
  scenario_paths:
    - "scenarios/2v2_six_dof.txt"

run_mode:
  mode: "distributed"  # 或 "demo"
  simulation:
    max_steps: 1000
    step_interval: 0.1
    auto_speed: 10.0
```

### 客户端配置

```yaml
# configs/client_config.yaml
decision_system:
  mode: "expert_system"  # 或 "neural_network"
  expert_system:
    config_path: "configs/generators.yaml"
  neural_network:
    model_path: "superviselearning/checkpoints/xxx.pth"
```

## 决策系统选择

### 专家系统模式
- 使用整合的攻击和防御专家系统
- 基于威胁评估自动选择攻击或防御策略
- 配置文件：`configs/client_config.yaml`

### 神经网络模式
- 使用训练好的MLP模型进行决策
- 特征提取和归一化处理
- 配置文件：`configs/client_neural_config.yaml`

## 数据流说明

### 状态数据格式
```python
{
    'our_aircrafts': [
        {
            'speed': float,
            'height': float, 
            'heading': float,
            'position': [lat, lon],
            'id': str,
            # 其他属性...
        }
    ],
    'enemies': [...],
    'missiles': [...]
}
```

### 动作数据格式
```python
{
    'speed': float,
    'height': float,
    'heading': float,
    'position': [lat, lon]
}
```

## 扩展使用

### 添加新的决策算法

1. 在客户端配置中添加新模式
2. 在`integrated_client.py`中实现对应的处理函数
3. 更新`_init_decision_system()`方法

### 混合模式测试

```bash
# 不同客户端使用不同决策系统
python start_distributed_simulation.py --decision_modes expert_system neural_network expert_system
```

### 自定义scenario

修改服务器配置文件中的scenario路径：
```yaml
arksim_env:
  scenario_paths:
    - "path/to/your/scenario.txt"
```

## 故障排除

### 常见问题

1. **ArkSim连接失败**
   - 检查service_address是否正确
   - 确认ArkSim服务正在运行

2. **客户端无法连接服务器**
   - 检查网络配置
   - 确认服务器已启动并监听正确端口

3. **专家系统初始化失败**
   - 检查configs/generators.yaml文件
   - 确认所有依赖模块可用

4. **神经网络模型加载失败**
   - 检查模型文件路径
   - 确认模型文件存在且可读

### 日志查看

```bash
# 服务器日志
tail -f logs/server.log

# 客户端日志
tail -f logs/client_blue1.log
tail -f logs/client_blue2.log
```

## 性能优化

- 调整`step_interval`控制仿真速度
- 修改`auto_speed`设置ArkSim倍速
- 优化客户端决策算法的处理时间

## 注意事项

1. 确保scenario文件中的友方飞机数量与系统配置一致
2. 网络模式下所有客户端必须连接后才开始仿真
3. 客户端异常断开会被自动清理，不影响其他客户端
4. 演示模式不需要客户端，适合快速测试环境配置

## 开发者信息

系统支持的扩展点：
- 新的决策算法集成
- 自定义状态和动作格式转换
- 分布式部署和负载均衡
- 实时监控和可视化界面
