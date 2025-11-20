# ArkServicePy

ArkService Python Interface - A Python package for controlling ArkService simulations.
## Description
added by liu, 2024-12-05
基于python的仿真控制接口，用于控制仿真环境和实体控制。
需要配合ArkSIM4.0或ArkSIM3.1.6适配的ArkService使用。
test_env.py是环境测试文件，可以直接运行；
具体用法可以参考如下。

## Installation

```bash
pip install -e .
```

## Usage

```python
from arkservicepy import ArkServiceEnv

# Initialize environment
env = ArkServiceEnv()

# Start simulation with default scenario
uuid = env.start(["D:/dev/xuance_ark/scen/ark-v0/start.txt"])

# Control simulation
env.pause_simulation()
env.resume_simulation()
env.stop_simulation()

# Control entities
env.send_agent_control("agent_id")
env._take_action("set_speed", "agent_id", speed=100)
```


# Ark Service 仿真环境

## 简介

本项目提供基于 ZeroMQ 和 Protobuf 的仿真环境控制接口（`ArkServiceEnv` 类），用于控制仿真环境状态（启动、暂停、继续、停止、步进、快进等）以及实体控制。  
此外，通过 Proto 定义的外部控制指令，你可以发送各种动作控制命令，例如控制实体的控制权、设置期望朝向、期望高度、期望速度、定位、路径跟随、传感器操作、开火、干扰、消息传递等。

## 目录结构

```
.
├── arkservicepy
│   └── env.py                  # 仿真环境和动作控制接口
├── arkservicepy/proto
│   └── arksimActions.proto     # 定义外部动作控制指令的 Protobuf 消息结构
├── test_env.py                 # 交互式测试程序，支持仿真控制、实体控制及外部控制指令测试
├── .vscode/settings.json       # VS Code 配置，确保项目根目录在 Python 路径中
└── README.md
```

## 前提条件

1. **依赖库安装：**  
   请确认已安装以下 Python 库：
   - `pyzmq`
   - `protobuf`
   - 其他项目需要的库

2. **Proto 编译：**  
   确保通过 `protoc` 工具已生成 `arksimActions_pb2.py`（例如）：
   ```bash
   protoc --python_out=. arkservicepy/proto/arksimActions.proto
   ```

3. **编辑器配置（VS Code）：**  
   检查 `.vscode/settings.json`，确保项目根目录已加到 Python 路径中。

## 使用方法

### 启动测试程序

运行测试程序以交互式控制仿真环境及测试外部指令：
```bash
python test_env.py
```

程序启动后，你会看到如下菜单选项：

- **仿真控制：**
  - 启动仿真、暂停仿真、继续仿真、停止仿真
  - 设置仿真速率、快进/步进仿真

- **实体控制：**
  - 自动获取实体控制权后，可测试设置实体的速度、高度、航向

- **外部控制指令测试（选项 9）：**
  - 进入外部控制指令测试子菜单，这里可以测试 proto 文件中定义的所有外部指令，包括：
    - **设置/释放控制权**  
      (`set_agent_control` / `release_agent_control`)
    - **设置期望朝向**  
      (`set_desired_heading`) —— 可选传入期望速度和转向方向
    - **设置期望高度**  
      (`set_desired_altitude`) —— 支持设置高度速率
    - **设置期望速度**  
      (`set_desired_velocity`) —— 包含线性加速度信息
    - **定位**  
      (`go_to_location`) —— 根据输入的位置数据进行定位
    - **路径跟随**  
      (`follow_route`) —— 输入路线名称及路径点信息
    - **传感器指令**  
      (`sensor_action`) —— 根据传感器ID和动作代码进行传感器操作
    - **改变传感器模式**  
      (`change_sensor_mode`) —— 根据传感器ID和模式名称进行传感器模式切换
    - **开火**  
      (`fire_at_target`) —— 根据武器组件ID和目标ID进行开火
    - **斜射开火**  
      (`fire_slavo_at_target`) —— 根据武器组件ID、目标ID和开火规模进行斜射开火
    - **改变干扰模式**  
      (`change_jamming_mode`) —— 根据通信组件ID、干扰频率、带宽和波束数进行干扰模式切换
    - **发送平台消息**  
      (`send_msg_to_platform`) —— 根据平台ID和消息内容进行平台消息发送
    - **发送指挥链消息**  
      (`send_msg_to_command_chain`) —— 根据指挥链ID和消息内容进行指挥链消息发送
    - **辅助命令**  
      (`afsim_aux_command`) —— 根据辅助组件ID和辅助数据进行辅助命令发送

在外部指令测试子菜单中，根据提示输入各参数后即可构造相应内容并发送控制指令。程序会反馈指令发送成功与否。

### 外部指令参数示例

以下示例展示了在调用外部控制指令时传入参数的格式：

1. **设置/释放控制权** (`set_agent_control` / `release_agent_control`)
   ```python
   {"agent_id": "agent_1"}
   ```

2. **设置期望朝向** (`set_desired_heading`)
   ```python
   {
     "agent_id": "agent_1",
     "desired_heading": 1.5708,        # 期望朝向（弧度值，例如90度对应1.5708）
     "desired_velocity": 5.0,          # 可选：转向时使用的速度
     "desired_turn_direction": 0       # 可选：0代表左转，1代表右转
   }
   ```

3. **设置期望高度** (`set_desired_altitude`)
   ```python
   {
     "agent_id": "agent_1",
     "desired_altitude": 1000.0,         # 期望高度（单位：米）
     "desired_altitude_rate": 10.0       # 可选：高度速率，单位（米/秒）
   }
   ```

4. **设置期望速度** (`set_desired_velocity`)
   ```python
   {
     "agent_id": "agent_1",
     "desired_velocity": 250.0,          # 期望速度（例如：m/s）
     "linearAccel": 5.0                  # 线性加速度
   }
   ```

5. **定位** (`go_to_location`)
   ```python
   {
     "agent_id": "agent_1",                      # 实体ID
     "priority": 1,                              # 优先级
     "reportedLocationLLA": [34.05, -118.25, 100.0]  # 位置数据：纬度, 经度, 高度
   }
   ```

6. **路径跟随** (`follow_route`)
   ```python
   {
     "agent_id": "agent_1",                      # 实体ID
     "aRouteName": "Route_A",                   # 路径名称
     "repeatedpoint": [
        {
          "WaypointID": "WP1",                   # 路径点ID
          "speed": 200.0,                     # 路径点速度
          "reportedLocationLLA": [34.05, -118.15, 120.0]  # 路径点位置
        },
        {
          "WaypointID": "WP2",                   # 路径点ID 
          "speed": 180.0,                       # 路径点速度
          "reportedLocationLLA": [34.10, -118.20, 130.0]  # 路径点位置
        }
     ]
   }
   ```

7. **传感器指令** (`sensor_action`)
   ```python
   {
     "agent_id": "agent_1",                      # 实体ID
     "Component_id": "sensor_1",                # 传感器组件ID
     "action": 8                                # 示例：动作代码8（具体值请参考实际需求）
   }
   ```

8. **改变传感器模式** (`change_sensor_mode`)
   ```python
   {
     "agent_id": "agent_1",
     "Component_id": "sensor_1",              # 传感器组件ID
     "mode": "night_mode"   # 切换到"夜间模式"等模式名称，具体模式名称需更具脚本定义，比如BVR、SCAN、TRACK等；
   }
   ```

9. **开火** (`fire_at_target`)
   ```python
   {
     "agent_id": "agent_1",                      # 实体ID
     "Component_id": "weapon_1",                # 武器组件ID
     "trck_id": "target_123"                   # 目标ID
   }
   ```

10. **斜射开火** (`fire_slavo_at_target`)
    ```python
    {
      "agent_id": "agent_1",                      # 实体ID  
      "Component_id": "weapon_1",                # 武器组件ID
      "trck_id": "target_123",                   # 目标ID
      "slavo_size": 3                            # 开火规模
    }
    ```

11. **改变干扰模式** (`change_jamming_mode`)
    ```python
    {
      "agent_id": "agent_1",
      "Component_id": "comm_1",
      "aFrequency": 100.5,    # 干扰频率
      "aBandwidth": 20.0,     # 带宽
      "aBeamNumber": 4        # 波束数
    }
    ```

12. **发送平台消息** (`send_msg_to_platform`)
    ```python
    {
      "agent_id": "agent_1",
      "Component_id": "comm_1",              # 通信组件ID
      "target_id": "platform_99",           # 平台ID
      "message": "Hello, platform!"          # 消息内容
    }
    ```

13. **发送指挥链消息** (`send_msg_to_command_chain`)
    ```python
    {
      "agent_id": "agent_1",
      "Component_id": "comm_1",
      "target_id": "command_chain_5",   # 指挥链ID
      "mode": 1,                       # 消息类型，1代表指挥链消息
      "message": "Mission update"       # 消息内容
    }
    ```

14. **辅助命令** (`afsim_aux_command`)
    ```python
    {
      "agent_id": "agent_1",
      "Component_id": "aux_comm",            # 辅助通信组件ID
      "platformAux": [
         {
           "name": "platform_A",             # 平台名称
           "index": 1,                      # 平台索引
           "auxdata": [
              {"key": "param1", "type": 0, "stringValue": "value1"},  # 辅助数据，key为参数名称，type为参数类型，stringValue为参数值
              {"key": "param2", "type": 1, "doubleValue": 3.1415}      # 辅助数据，key为参数名称，type为参数类型，doubleValue为参数值
           ]
         }
      ]
    }
    ```

## 注意事项

- **服务地址：**  
  默认服务地址为 `tcp://127.0.0.1:60004`，根据实际部署情况调整。

- **数据格式：**  
  在输入各指令参数时，请确保数据格式正确，例如浮点数、整数、字符串等。

- **场景文件：**  
  启动仿真时默认使用预设的场景文件路径，如有需要请按提示输入自定义文件路径。

## 反馈与支持

如在使用过程中遇到问题或有改进建议，请联系项目维护者或在相应平台反馈。

---

感谢您的使用！