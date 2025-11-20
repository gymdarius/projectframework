# 智能飞机作战专家系统 - 完整文档

## 📋 目录
- [系统概述](#系统概述)
- [系统架构](#系统架构)
- [核心模块介绍](#核心模块介绍)
- [集成专家系统](#集成专家系统)
- [接口规格](#接口规格)
- [输入输出格式](#输入输出格式)
- [配置系统](#配置系统)
- [使用指南](#使用指南)
- [性能分析](#性能分析)
- [扩展开发](#扩展开发)
- [测试验证](#测试验证)
- [常见问题](#常见问题)

---

## 系统概述

本智能飞机作战专家系统是一个综合性的飞机决策支持系统，集成了攻击决策、防御规避、威胁评估等多个专家子系统。系统采用模块化设计，支持多种决策算法和运行模式，能够为多架飞机在复杂战场环境中提供实时、智能的作战决策指导。

### 🎯 主要功能
- **智能攻击决策**: 基于行为树和优化算法的多机协同攻击
- **威胁规避防御**: 导弹威胁识别与最优逃逸路径规划
- **态势感知评估**: 多维度战场态势分析与威胁等级评估
- **决策解释系统**: 详细的决策推理过程和结果解释
- **多模式支持**: 支持实时决策和离线优化两种工作模式

### 🌟 核心特性
- **模块化架构**: 松耦合的模块设计，易于扩展和维护
- **智能分发机制**: 根据威胁等级自动选择攻击或防御策略
- **多算法支持**: 集成行为树、差分进化、遗传算法等多种决策方法
- **实时性能**: 毫秒级响应时间，满足实时作战需求
- **可解释性**: 每个决策都提供详细的推理解释
- **配置化**: 支持YAML配置文件，灵活调整系统参数

---

## 系统架构

```
智能飞机作战专家系统
├── 集成专家系统 (ExpertSystem)
│   ├── 威胁评估层
│   ├── 决策分发层
│   ├── 攻击子系统
│   └── 防御子系统
│
├── 攻击专家系统 (AttackExpertSystem)
│   ├── 威胁评估 (Mutilair_to_Mutilair)
│   ├── 优化算法 (NSGA-II/DE)
│   ├── 行为树引擎 (BehaviorTree)
│   └── 选择策略 (Selection)
│
├── 防御专家系统 (DefendExpertSystem)
│   ├── 威胁评估 (SingleAir_to_MulitMissile)
│   ├── DE优化器 (DifferentialEvolution)
│   ├── 行为树决策 (BehaviorTree)
│   └── 逃逸策略 (EvasionStrategy)
│
├── 威胁评估模块 (ThreatEvaluation)
│   ├── 多机对多机 (Mutilair_to_Mutilair)
│   ├── 单机对多弹 (SingleAir_to_MulitMissile)
│   └── 经典方法 (ClassicMethod)
│
├── 优化算法模块 (Optimization)
│   ├── 差分进化 (DE)
│   ├── 遗传算法 (NSGA-II)
│   └── 解释生成器 (ExplanationGenerator)
│
├── 行为树模块 (BehaviorTree)
│   ├── 引擎 (Engine)
│   ├── 节点 (Nodes)
│   └── 决策逻辑 (DecisionLogic)
│
└── 配置系统 (Configuration)
    ├── 专家系统配置
    ├── 算法参数配置
    └── 威胁评估配置
```

---

## 核心模块介绍

### 1. 集成专家系统 (ExpertSystem)

集成专家系统是整个系统的核心控制器，负责协调攻击和防御子系统，根据战场态势自动分配决策任务。

#### 🔧 主要功能
- **威胁识别**: 自动识别被导弹锁定的飞机
- **威胁分级**: 根据威胁值进行高/低威胁判断
- **智能分发**: 高威胁飞机使用防御系统，未锁定飞机使用攻击系统
- **阈值调节**: 支持运行时动态调整威胁阈值
- **决策解释**: 提供详细的决策过程和结果解释

#### 📊 工作流程
1. **输入解析**: 解析战场状态信息
2. **威胁评估**: 计算每架飞机的威胁值
3. **威胁分级**: 根据阈值划分高/低威胁
4. **系统分发**: 调用相应的子系统
5. **结果整合**: 汇总所有飞机的决策结果
6. **解释生成**: 生成详细的决策解释

### 2. 攻击专家系统 (AttackExpertSystem)

攻击专家系统专注于多机协同攻击决策，支持行为树和优化算法两种决策模式。

#### 🎯 决策模式

**行为树模式 (behavior_tree)**
- **响应速度**: 快速决策（~10ms）
- **决策逻辑**: 基于态势感知的规则推理
- **解释性**: 提供详细的决策推理过程
- **适用场景**: 实时作战决策

**优化模式 (optimization)**
- **优化算法**: NSGA-II多目标优化
- **优化目标**: 最大化优势值，最小化风险值
- **选择策略**: 支持多种帕累托解选择策略
- **适用场景**: 复杂环境下的精确决策

#### 🧠 行为树结构
```
RootSelector
├── Aircraft_0_Selector
│   ├── Advantage_Sequence (优势分支)
│   │   ├── IsAdvantageCondition
│   │   ├── HasOptimalTargetCondition
│   │   └── AttackOptimalTargetAction
│   ├── Disadvantage_Sequence (劣势分支)
│   │   ├── IsDisadvantageCondition
│   │   └── EvadeMaxThreatAction
│   └── Neutral_Sequence (中性分支)
│       └── ImprovePositionAction
└── Aircraft_N_Selector...
```

#### 🎲 态势判断规则
- **优势态势**: 平均态势值 > 0.55 → 选择最佳目标攻击
- **劣势态势**: 平均态势值 < 0.45 → 规避最大威胁
- **中性态势**: 0.45 ≤ 态势值 ≤ 0.55 → 执行位置改善

### 3. 防御专家系统 (DefendExpertSystem)

防御专家系统专门处理导弹威胁规避，为面临导弹威胁的飞机提供最优逃逸策略。

#### 🛡️ 防御模式

**DE优化模式 (de)**
- **算法**: 差分进化算法
- **优化目标**: 最小化导弹威胁度
- **特点**: 全局优化，精度高
- **适用场景**: 复杂威胁环境

**行为树模式 (bt)**
- **决策速度**: 毫秒级响应
- **逃逸策略**: 基于威胁方向的垂直逃逸
- **特点**: 快速响应，逻辑清晰
- **适用场景**: 实时威胁响应

#### 🏃 逃逸策略
1. **威胁识别**: 选择最高威胁导弹
2. **方向计算**: 计算垂直逃逸方向
3. **参数调整**: 优化位置、高度、速度、航向
4. **效果验证**: 验证威胁度降低效果

### 4. 威胁评估模块

威胁评估模块提供多种威胁评估方法，支持不同作战场景的威胁分析需求。

#### 🎯 多机对多机威胁评估 (Mutilair_to_Mutilair)

**功能特性**:
- 支持任意数量的友机对敌机态势评估
- 基于角度、距离、速度等多维度计算
- 提供态势矩阵和威胁排名
- 支持团队整体态势分析

**核心接口**:
```python
# 获取友机态势状态
friendly_situations = model.get_friendly_situations()

# 获取最佳攻击目标
optimal_targets = model.get_optimal_target_per_friendly()

# 获取最大威胁敌机
max_threat_enemies = model.get_max_threat_enemy_per_friendly()

# 获取整体态势
team_advantage, team_risk = model.get_overall_situation()
```

#### 🚀 单机对多弹威胁评估 (SingleAir_to_MulitMissile)

**功能特性**:
- 专门针对导弹威胁的评估
- 基于AHP层次分析法的权重计算
- 支持威胁等级分类和排名
- 提供高威胁筛选功能

**威胁等级**:
- **低危**: 威胁值 ≤ 0.1
- **中危**: 0.1 < 威胁值 ≤ 0.5
- **高危**: 威胁值 > 0.5

### 5. 优化算法模块

优化算法模块提供多种智能优化算法，支持不同类型的决策优化需求。

#### 🧬 差分进化算法 (DE)

**特点**:
- 单目标优化，收敛速度快
- 参数简单，鲁棒性强
- 支持多种变异策略
- 适合实时优化场景

**核心参数**:
- `pop_size`: 种群大小 (默认50)
- `F`: 差分权重因子 (默认0.8)
- `CR`: 交叉概率 (默认0.7)
- `max_iter`: 最大迭代次数 (默认500)

#### 🧬 NSGA-II算法

**特点**:
- 多目标优化，全局搜索能力强
- 帕累托前沿生成
- 支持多种选择策略
- 适合复杂决策场景

**选择策略**:
- `utopia`: 理想点法选择
- `dynamic`: 动态策略选择
- `min_risk`: 最小风险选择
- `max_advantage`: 最大优势选择

### 6. 行为树模块

行为树模块提供基于规则的快速决策能力，支持复杂的决策逻辑建模。

#### 🌳 节点类型

**条件节点**:
- `IsAdvantageCondition`: 优势态势判断
- `IsDisadvantageCondition`: 劣势态势判断
- `HasOptimalTargetCondition`: 最佳目标存在判断

**动作节点**:
- `AttackOptimalTargetAction`: 攻击最佳目标
- `EvadeMaxThreatAction`: 规避最大威胁
- `ImprovePositionAction`: 改善位置

**控制节点**:
- `SelectorNode`: 选择器节点
- `SequenceNode`: 序列节点

---

## 集成专家系统

### 🏗️ 核心设计理念

集成专家系统采用"威胁导向的智能分发"设计理念，根据飞机面临的威胁等级自动选择合适的决策策略：

1. **高威胁场景**: 导弹威胁值超过高威胁阈值时，使用防御专家系统
2. **低威胁场景**: 导弹威胁值低于低威胁阈值时，视为未被锁定
3. **未锁定场景**: 没有导弹威胁或威胁值很低时，使用攻击专家系统

### 📊 决策流程图

```mermaid
graph TD
    A[输入战场状态] --> B[解析飞机状态]
    B --> C[解析导弹状态]
    C --> D[计算威胁值]
    D --> E{威胁值 > 高阈值?}
    E -->|是| F[防御专家系统]
    E -->|否| G{威胁值 > 低阈值?}
    G -->|是| H[中等威胁处理]
    G -->|否| I[攻击专家系统]
    H --> J{是否视为高威胁?}
    J -->|是| F
    J -->|否| I
    F --> K[生成防御动作]
    I --> L[生成攻击动作]
    K --> M[整合决策结果]
    L --> M
    M --> N[生成决策解释]
    N --> O[输出最终结果]
```

### ⚙️ 威胁阈值机制

```python
# 威胁阈值配置
high_threat_threshold = 0.7  # 高威胁阈值
low_threat_threshold = 0.3   # 低威胁阈值

# 决策逻辑
if threat_value > high_threat_threshold:
    system = "defend"  # 使用防御系统
elif threat_value > low_threat_threshold:
    # 根据具体情况判断
    system = "defend" if treat_as_high_threat else "attack"
else:
    system = "attack"  # 使用攻击系统
```

### 🎯 智能分发算法

```python
def intelligent_dispatch(self, state):
    """智能分发算法"""
    aircrafts = state['our_aircrafts']
    missiles = state.get('missiles', [])
    
    results = {
        'actions': [],
        'explanations': [],
        'assignments': []
    }
    
    for i, aircraft in enumerate(aircrafts):
        # 1. 识别针对该飞机的导弹
        targeted_missiles = self._find_targeted_missiles(i, missiles)
        
        # 2. 计算威胁值
        threat_value = self._calculate_threat(aircraft, targeted_missiles)
        
        # 3. 决策分发
        if threat_value > self.high_threat_threshold:
            # 高威胁 -> 防御系统
            action, explanation = self._use_defend_system(aircraft, targeted_missiles)
            assignment = "defend"
        elif threat_value > self.low_threat_threshold:
            # 中等威胁 -> 根据配置决定
            if self._should_treat_as_high_threat(threat_value):
                action, explanation = self._use_defend_system(aircraft, targeted_missiles)
                assignment = "defend"
            else:
                action, explanation = self._use_attack_system(i, state)
                assignment = "attack"
        else:
            # 低威胁/无威胁 -> 攻击系统
            action, explanation = self._use_attack_system(i, state)
            assignment = "attack"
        
        results['actions'].append(action)
        results['explanations'].append(explanation)
        results['assignments'].append(assignment)
    
    return results
```

---

## 接口规格

### 🌐 主要API接口

#### 1. 集成专家系统接口

**ExpertSystem类主要方法**:

```python
class ExpertSystem:
    def __init__(self, attack_mode="behavior_tree", defend_mode="de", 
                 high_threat_threshold=0.7, low_threat_threshold=0.3, **kwargs):
        """初始化集成专家系统"""
        pass
    
    def get_all_actions(self, state):
        """获取所有飞机的决策动作和解释
        
        Args:
            state (dict): 战场状态
            
        Returns:
            dict: {
                'actions': [...],           # 动作列表
                'explanations': [...],      # 解释列表
                'decision_summary': {...}   # 决策总结
            }
        """
        pass
    
    def get_aircraft_action(self, aircraft_id, state):
        """获取指定飞机的决策动作和解释
        
        Args:
            aircraft_id (int): 飞机ID
            state (dict): 战场状态
            
        Returns:
            dict: {
                'aircraft_id': int,         # 飞机ID
                'action': dict,            # 动作字典
                'explanation': str,         # 详细解释
                'threat_value': float,      # 威胁值
                'system_used': str         # 使用的子系统
            }
        """
        pass
    
    def set_thresholds(self, high_threshold, low_threshold):
        """动态调整威胁阈值"""
        pass
    
    def print_system_status(self):
        """打印系统状态信息"""
        pass
```

#### 2. 攻击专家系统接口

```python
class AttackExpertSystem:
    def get_all_friendly_actions(self, state):
        """获取所有友机动作"""
        pass
    
    def get_friendly_action(self, aircraft_id, state):
        """获取指定友机动作"""
        pass
    
    def set_mode(self, mode):
        """切换运行模式 ('optimization' | 'behavior_tree')"""
        pass
    
    def get_decision_summary(self, state):
        """获取决策总结"""
        pass
```

#### 3. 防御专家系统接口

```python
class DefendExpertSystem:
    def process(self, state):
        """处理威胁规避"""
        pass
    
    def get_action_only(self, state):
        """仅获取动作结果"""
        pass
    
    def get_behavior_explanation(self, state):
        """获取行为解释"""
        pass
    
    def evaluate_current_threat(self, aircraft, missiles):
        """评估当前威胁度"""
        pass
```

#### 4. 威胁评估接口

```python
# 多机对多机威胁评估
class ThreatModel:
    def process_state(self, state):
        """处理状态，返回团队优势和风险"""
        pass
    
    def get_friendly_situations(self):
        """获取友机态势状态"""
        pass
    
    def get_optimal_target_per_friendly(self):
        """获取各友机的最佳攻击目标"""
        pass
    
    def get_max_threat_enemy_per_friendly(self):
        """获取各友机面临的最大威胁敌机"""
        pass

# 单机对多弹威胁评估
class SingleAirToMultiMissile:
    def evaluate_threats(self, plane, missiles):
        """评估威胁值列表"""
        pass
    
    def get_max_threat(self, plane, missiles):
        """获取最大威胁值和索引"""
        pass
    
    def get_threat_rankings(self, plane, missiles):
        """获取威胁排名"""
        pass
```

### 🔌 便捷函数接口

```python
# 集成系统便捷函数
from expert.expertsystem import create_expert_system, quick_decision

# 快速创建系统
expert = create_expert_system(config_path="configs/expert_config.yaml")

# 快速决策
result = quick_decision(state, high_threshold=0.7, low_threshold=0.3)

# 攻击系统便捷函数
from expert.attack_expertsystem import quick_attack_decision

attack_result = quick_attack_decision(state, mode="behavior_tree")

# 防御系统便捷函数
from expert.defend_expertsystem import quick_defend, optimize_aircraft_position

defend_result = quick_defend(aircraft, missiles, mode="de")
optimized = optimize_aircraft_position(aircraft, missiles)

# 威胁评估便捷函数
from expert.evalthreat.SingleAir_to_MulitMissile import evaluate_air_to_missiles
from expert.evalthreat.Mutilair_to_Mutilair import get_complete_analysis_from_state

# 单机对多弹评估
threats = evaluate_air_to_missiles(plane, missiles)

# 多机态势分析
analysis = get_complete_analysis_from_state(state)
```

---

## 输入输出格式

### 📥 标准输入格式

#### 单位制说明

**重要：系统采用混合单位制，请严格按照以下规范**

- **位置坐标**: 千米 (km) - 飞机和导弹的x-z平面位置
- **高度**: 米 (m) - 飞机和导弹的高度坐标  
- **速度**: 米/秒 (m/s) - 飞机和导弹的速度
- **角度**: 度 (°) - 航向角、方位角等

#### 战场状态格式 (state)

```python
state = {
    # 我方飞机列表
    'our_aircrafts': [
        {
            'speed': float,           # 速度 (m/s)
            'height': float,          # 高度 (m)
            'heading': float,         # 航向角度 (度, 0-360)
            'position': np.array([x, z])  # 位置 (km, x-z平面)
        },
        # ... 更多飞机
    ],
    
    # 敌方飞机列表
    'enemies': [
        {
            'speed': float,           # 速度 (m/s)
            'height': float,          # 高度 (m)
            'heading': float,         # 航向角度 (度, 0-360)
            'position': np.array([x, z])  # 位置 (km, x-z平面)
        },
        # ... 更多敌机
    ],
    
    # 导弹列表 (可选)
    'missiles': [
        {
            'position': [x, z],       # 位置 (km, x-z平面) ⚠️ 注意：已更新为千米
            'height': float,          # 高度 (m)
            'speed': float,           # 速度 (m/s)
            'target': int            # 目标飞机ID
        },
        # ... 更多导弹
    ]
}
```

#### 单机威胁评估格式

```python
# 单机对多弹威胁评估输入
aircraft_state = {
    'aircraft': {
        'position': [x, z],       # x-z平面坐标 (km)
        'height': float,          # 高度 (m)
        'speed': float,           # 速度 (m/s)
        'heading': float          # 朝向角度 (度)
    },
    'missiles': [
        {
            'position': [x, z],   # x-z平面坐标 (km) ⚠️ 注意：已更新为千米
            'height': float,      # 高度 (m)
            'speed': float        # 速度 (m/s)
        },
        # ... 更多导弹
    ]
}
```

#### 🔄 自动单位转换机制

系统内部实现了自动单位转换机制：

1. **输入预处理**: 位置坐标从千米自动转换为米，供底层威胁评估使用
2. **内部计算**: 所有威胁评估和优化计算均使用米制单位
3. **输出后处理**: 位置坐标从米自动转换回千米，保持输入输出单位一致

```python
# 示例：输入数据（用户提供）
input_data = {
    'position': [-59.357, -92.518],  # 千米
    'height': 15002,                 # 米  
    'speed': 390.5                   # 米/秒
}

# 内部处理（自动转换）
internal_data = {
    'position': [-59357, -92518],    # 转换为米
    'height': 15002,                 # 保持米
    'speed': 390.5                   # 保持米/秒
}

# 输出数据（返回给用户）
output_data = {
    'position': [-58.234, -91.087],  # 转换回千米
    'height': 15500,                 # 保持米
    'speed': 385.2                   # 保持米/秒
}
```

### 📤 标准输出格式

#### 🎯 飞机动作标准格式

所有专家系统都使用统一的飞机动作字典格式：

```python
aircraft_action = {
    'speed': float,           # 绝对速度值 (m/s)
    'height': float,          # 绝对高度值 (m)  
    'heading': float,         # 绝对航向角 (度, 0-360)
    'position': np.array([x, z])  # 绝对位置坐标 (km, x-z平面)
    'do_maneuver': True,  # 执行机动
    'launch_interceptor': True  # 发射导弹
}
```

#### 1. 集成专家系统输出

```python
# get_all_actions() 返回格式
{
    'actions': [
        {                               # 飞机0的动作字典
            'speed': 285.0,
            'height': 8500.0, 
            'heading': 45.0,
            'position': np.array([12.5, 18.2])
            'do_maneuver': True,  # 执行机动
            'launch_interceptor': True  # 发射导弹
        },
        {                               # 飞机1的动作字典
            'speed': 275.0,
            'height': 8200.0,
            'heading': 90.0, 
            'position': np.array([14.0, 20.1])
            'do_maneuver': True,  # 执行机动
            'launch_interceptor': True  # 发射导弹
        },
        # ...
    ],
    'explanations': [
        "飞机0: 防御决策(威胁值:0.766): 使用防御系统规避威胁",
        "飞机1: 攻击决策: 友机1处于优势态势，攻击最佳目标敌机2",
        # ...
    ],
    'decision_summary': {
        'total_aircrafts': int,          # 总飞机数
        'defend_aircrafts': int,         # 防御决策飞机数
        'attack_aircrafts': int,         # 攻击决策飞机数
        'unlocked_aircrafts': int,       # 未被锁定飞机数
        'average_threat': float,         # 平均威胁值
        'max_threat': float,             # 最大威胁值
        'threat_distribution': {         # 威胁分布
            'high': int,                 # 高威胁飞机数
            'medium': int,               # 中等威胁飞机数
            'low': int                   # 低威胁飞机数
        },
        'system_assignment': {           # 系统分配
            'defend_system': [0, 1],     # 使用防御系统的飞机ID
            'attack_system': [2, 3]      # 使用攻击系统的飞机ID
        }
    }
}

# get_aircraft_action() 返回格式
{
    'aircraft_id': int,                  # 飞机ID
    'action': {                          # 动作字典格式
        'speed': float,
        'height': float,
        'heading': float,
        'position': np.array([x, z])
    },
    'explanation': str,                  # 详细解释
    'threat_value': float,               # 威胁值
    'system_used': str,                  # 使用的子系统 ('attack'|'defend')
    'threat_sources': [                  # 威胁源信息
        {
            'type': 'missile',           # 威胁类型
            'id': int,                   # 威胁源ID
            'threat_value': float        # 威胁值
        }
    ]
}
```

#### 2. 攻击专家系统输出

```python
# 行为树模式输出
{
    'actions': [                         # 动作字典列表
        {
            'speed': 290.0,
            'height': 8500.0,
            'heading': 45.0,
            'position': np.array([12.5, 18.2])
            'do_maneuver': True,  # 执行机动
            'launch_interceptor': True  # 发射导弹
        },
        # ...
    ],
    'explanations': [
        "友机0处于优势态势(态势值:0.678)，选择攻击最佳目标敌机1",
        "友机1处于劣势态势，面临敌机0的高威胁(威胁值:0.821)，执行规避机动",
        # ...
    ]
}

# 优化模式输出
{
    'actions': [                         # 优化后的动作字典列表
        {
            'speed': 285.0,
            'height': 8300.0,
            'heading': 47.0,
            'position': np.array([12.3, 18.5])
        },
        # ...
    ]
}
```

#### 3. 防御专家系统输出

```python
# DE优化模式输出 (单机)
{
    'speed': 295.0,                     # 优化后绝对速度
    'height': 8800.0,                   # 优化后绝对高度
    'heading': 135.0,                   # 优化后绝对航向
    'position': np.array([10.2, 16.8])  # 优化后绝对位置
    'do_maneuver': True,  # 执行机动
    'launch_interceptor': True  # 发射导弹
}

# 行为树模式输出 (单机)
{
    'action': {                         # 动作字典
        'speed': 295.0,
        'height': 8800.0,
        'heading': 135.0,
        'position': np.array([10.2, 16.8])
        'do_maneuver': 1,  # 执行机动
        'launch_interceptor': 1  # 发射导弹
    },
    'explanation': str                   # 决策解释
}
```

#### 4. 威胁评估输出

```python
# 多机对多机威胁评估输出
{
    'team_advantage': float,             # 团队优势值 (0-1)
    'team_risk': float,                  # 团队风险值 (0-1)
    'friendly_situations': [             # 友机态势状态
        'advantage|neutral|disadvantage',
        # ...
    ],
    'threat_rankings': [                 # 威胁排名
        [(enemy_id, threat_value), ...], # 按威胁值降序排列
        # ...
    ],
    'optimal_targets': [int, ...],       # 各友机的最佳攻击目标
    'max_threat_enemies': [int, ...],    # 各友机面临的最大威胁敌机
    'situation_details': {
        'advantage_aircrafts': int,      # 优势飞机数
        'neutral_aircrafts': int,        # 中性飞机数
        'disadvantage_aircrafts': int    # 劣势飞机数
    }
}

# 单机对多弹威胁评估输出
{
    'threat_values': [float, ...],       # 各导弹威胁值
    'max_threat': float,                 # 最大威胁值
    'max_threat_index': int,             # 最大威胁导弹索引
    'threat_rankings': [                 # 威胁排名
        (missile_id, threat_value), ...
    ],
    'threat_levels': [                   # 威胁等级
        'low|medium|high', ...
    ],
    'high_threat_missiles': [            # 高威胁导弹列表
        {
            'id': int,
            'threat_value': float,
            'position': [float, float],
            'distance': float
        }
    ]
}
```

---

## 配置系统

### 🔧 配置文件结构

系统采用YAML格式的层次化配置文件，支持模块化配置和参数继承。

#### 集成专家系统配置 (integrated_expert_config.yaml)

```yaml
expert_system:
  # 基本参数
  attack_mode: "behavior_tree"          # 攻击模式: optimization | behavior_tree
  defend_mode: "de"                     # 防御模式: de | bt
  high_threat_threshold: 0.7            # 高威胁阈值
  low_threat_threshold: 0.3             # 低威胁阈值
  verbose: true                         # 详细输出模式
  
  # 攻击系统配置
  attack_system:
    threat_model: &threat_model
      target: expert.evalthreat.Mutilair_to_Mutilair.ThreatModel
      our_params:
        angle_params:
          theta_Rmax: 80
          theta_Max: 50
          theta_Maxmin: 30
        distance_params:
          D_Rmax: 120
          D_Mmax: 60
          D_Mmin: 5
          D_NZmax: 30
          D_NZmin: 5
      enemy_params:
        angle_params:
          phi_Rmax: 70
          phi_Max: 40
          phi_Maxmin: 20
        distance_params:
          D_Rmax: 100
          D_Mmax: 40
          D_Mmin: 5
          D_NZmax: 20
          D_NZmin: 2
      speed_params:
        D_high: 80
        V_high: 350
        D_low: 30
        V_low: 250
        V_base: 300
    
    optimization_module:
      target: expert.optimize.NSGA.NSGAOptimization
      situation_module: *threat_model
      bounds:
        delta_speed: 20
        delta_height: 1000
        delta_heading: 30
        delta_pos: 10
        abs_speed: [200, 350]
        abs_height: [5000, 10000]
        abs_heading: [0, 360]
        abs_pos_x: [-180, 180]
        abs_pos_y: [-90, 90]
      optimization_params:
        pop_size: 50
        n_gen: 100
    
    selection:
      strategy: "utopia"
  
  # 防御系统配置
  defend_system:
    mode: "de"
    de_config:
      pop_size: 50
      F: 0.8
      CR: 0.7
      max_iter: 300
      strategy: "rand/1/bin"
      tolerance: 1e-6
      bounds:
        delta_pos: 8.0
        delta_height: 800.0
        delta_speed: 25.0
        delta_heading: 45.0
    
    bt_config:
      evasion_distance: 15.0
      height_gain: 800.0
      speed_boost: 1.3
      max_height: 15000.0
      max_speed: 400.0
```

#### 攻击专家系统配置 (expert.yaml)

```yaml
# 威胁评估模型配置
threat_model: &threat_model
  target: expert.evalthreat.Mutilair_to_Mutilair.ThreatModel
  # ... 参数配置

# 优化模块配置  
optimization_module: &optimization_module
  target: expert.optimize.NSGA.NSGAOptimization
  situation_module: *threat_model
  # ... 参数配置

# 专家系统配置
expert_system:
  target: expert.attack_expertsystem.ExpertSystem
  threat_model: *threat_model
  optimization_module: *optimization_module
  mode: "behavior_tree"
  selection:
    strategy: "utopia"
```

#### 防御专家系统配置 (defend_expert.yaml)

```yaml
system:
  target: expert.defend_expertsystem.DefendExpertSystem
  mode: "de"
  verbose: true

system_config:
  mode: "de"
  de_config:
    pop_size: 50
    F: 0.8
    CR: 0.7
    max_iter: 300
    strategy: "rand/1/bin"
    tolerance: 1e-6
    bounds:
      delta_pos: 8.0
      delta_height: 800.0
      delta_speed: 25.0
      delta_heading: 45.0
  
  bt_config:
    evasion_distance: 15.0
    height_gain: 800.0
    speed_boost: 1.3
    max_height: 15000.0
    max_speed: 400.0
```

### 📋 配置参数说明

#### 威胁阈值参数
- `high_threat_threshold`: 高威胁阈值 (默认0.7)
- `low_threat_threshold`: 低威胁阈值 (默认0.3)

#### 优化算法参数
**差分进化(DE)**:
- `pop_size`: 种群大小 (30-100)
- `F`: 变异因子 (0.4-1.0)
- `CR`: 交叉概率 (0.0-1.0)
- `max_iter`: 最大迭代次数 (100-500)

**NSGA-II**:
- `pop_size`: 种群大小 (50-200)
- `n_gen`: 进化代数 (50-200)

#### 行为树参数
- `evasion_distance`: 逃逸距离 (km)
- `height_gain`: 高度提升 (m)
- `speed_boost`: 速度提升倍数

---

## 使用指南

### 🚀 快速开始

#### 1. 基本使用示例

```python
import numpy as np
from expert.expertsystem import ExpertSystem

# 创建集成专家系统
expert = ExpertSystem(
    attack_mode="behavior_tree",    # 攻击模式
    defend_mode="de",               # 防御模式
    high_threat_threshold=0.7,      # 高威胁阈值
    low_threat_threshold=0.3,       # 低威胁阈值
    verbose=True                    # 详细输出
)

# 定义战场状态
state = {
    'our_aircrafts': [
        {
            'speed': 280, 
            'height': 8000, 
            'heading': 45, 
            'position': np.array([10.0, 15.0])
        },
        {
            'speed': 275, 
            'height': 8200, 
            'heading': 90, 
            'position': np.array([12.0, 18.0])
        }
    ],
    'enemies': [
        {
            'speed': 260, 
            'height': 7500, 
            'heading': 225, 
            'position': np.array([50.0, 45.0])
        }
    ],
    'missiles': [
        {
            "position": [800, 600], 
            "height": 7900, 
            "speed": 300, 
            "target": 0
        }
    ]
}

# 获取所有飞机的决策
result = expert.get_all_actions(state)

# 查看结果
print("决策结果:")
for i, explanation in enumerate(result['explanations']):
    print(f"  飞机{i}: {explanation}")

print(f"\n决策总结:")
summary = result['decision_summary']
print(f"  总飞机数: {summary['total_aircrafts']}")
print(f"  防御决策: {summary['defend_aircrafts']} 架")
print(f"  攻击决策: {summary['attack_aircrafts']} 架")
```

#### 2. 配置文件使用

```python
import yaml
from expert.expertsystem import ExpertSystem
from common.registry import build

# 方法1: 直接从配置文件创建
with open('expert/integrated_expert_config.yaml', 'r', encoding='utf-8') as f:
    config = yaml.safe_load(f)

expert = ExpertSystem(**config['expert_system'])

# 方法2: 使用注册表系统构建
with open('configs/expert.yaml', 'r', encoding='utf-8') as f:
    attack_config = yaml.safe_load(f)

attack_system = build(attack_config, 'expert_system')

# 创建集成系统
expert = ExpertSystem(
    attack_system=attack_system,
    defend_mode="de",
    verbose=True
)
```

#### 3. 单个飞机查询

```python
# 查询特定飞机的决策
aircraft_id = 0
aircraft_result = expert.get_aircraft_action(aircraft_id, state)

print(f"飞机{aircraft_id}:")
print(f"  动作: {aircraft_result['action']}")
print(f"  解释: {aircraft_result['explanation']}")
print(f"  威胁值: {aircraft_result['threat_value']:.3f}")
print(f"  使用系统: {aircraft_result['system_used']}")
```

#### 4. 动态阈值调整

```python
# 调整威胁阈值
expert.set_thresholds(high_threshold=0.8, low_threshold=0.2)

# 重新评估
result_adjusted = expert.get_all_actions(state)

# 对比结果
print("阈值调整前后对比:")
print(f"  原始防御飞机数: {result['decision_summary']['defend_aircrafts']}")
print(f"  调整后防御飞机数: {result_adjusted['decision_summary']['defend_aircrafts']}")
```

### 🎛️ 高级使用

#### 1. 子系统独立使用

```python
# 攻击专家系统独立使用
from expert.attack_expertsystem import ExpertSystem as AttackSystem

attack_expert = AttackSystem(mode="behavior_tree")
attack_result = attack_expert.get_all_friendly_actions(state)

# 防御专家系统独立使用
from expert.defend_expertsystem import DefendExpertSystem

defend_expert = DefendExpertSystem(mode="de")
aircraft_state = {
    'aircraft': state['our_aircrafts'][0],
    'missiles': [m for m in state['missiles'] if m['target'] == 0]
}
defend_result = defend_expert.process(aircraft_state)
```

#### 2. 威胁评估独立使用

```python
# 多机对多机威胁评估
from expert.evalthreat.Mutilair_to_Mutilair import get_complete_analysis_from_state

analysis = get_complete_analysis_from_state(state)
print(f"团队态势: {analysis['team_situation']}")
print(f"最佳攻击目标: {analysis['optimal_targets']}")

# 单机对多弹威胁评估
from expert.evalthreat.SingleAir_to_MulitMissile import evaluate_air_to_missiles

aircraft = state['our_aircrafts'][0]
threats = evaluate_air_to_missiles(aircraft, state['missiles'])
print(f"威胁值: {threats}")
```

#### 3. 批量处理场景

```python
# 批量处理多个场景
scenarios = [
    create_scenario_1(),  # 高威胁场景
    create_scenario_2(),  # 混合威胁场景
    create_scenario_3(),  # 纯攻击场景
]

results = []
for i, scenario in enumerate(scenarios):
    result = expert.get_all_actions(scenario)
    results.append(result)
    print(f"场景{i+1}: {len(result['explanations'])} 架飞机处理完成")

# 统计分析
total_defend = sum(r['decision_summary']['defend_aircrafts'] for r in results)
total_attack = sum(r['decision_summary']['attack_aircrafts'] for r in results)
print(f"总计: 防御决策 {total_defend} 次, 攻击决策 {total_attack} 次")
```

### 📊 性能优化建议

#### 1. 参数调优

```python
# 高性能配置 (适合实时应用)
expert_fast = ExpertSystem(
    attack_mode="behavior_tree",  # 快速决策
    defend_mode="bt",             # 快速逃逸
    high_threat_threshold=0.6,    # 降低阈值减少防御调用
    low_threat_threshold=0.2
)

# 高精度配置 (适合离线规划)
expert_precise = ExpertSystem(
    attack_mode="optimization",   # 精确优化
    defend_mode="de",             # 全局优化
    high_threat_threshold=0.8,    # 提高阈值增加优化机会
    low_threat_threshold=0.4
)
```

#### 2. 缓存机制

```python
# 态势计算缓存
class CachedExpertSystem:
    def __init__(self, expert_system):
        self.expert = expert_system
        self.cache = {}
    
    def get_cached_actions(self, state):
        state_key = self._generate_state_key(state)
        if state_key in self.cache:
            return self.cache[state_key]
        
        result = self.expert.get_all_actions(state)
        self.cache[state_key] = result
        return result
```

---

## 性能分析

### ⚡ 性能指标

#### 响应时间分析

| 场景规模 | 行为树模式 | 优化模式 | DE模式 |
|---------|-----------|---------|--------|
| 2v1 (1弹) | ~10ms | ~2000ms | ~250ms |
| 4v3 (3弹) | ~15ms | ~5000ms | ~300ms |
| 6v5 (5弹) | ~20ms | ~8000ms | ~350ms |

#### 内存使用分析

| 组件 | 内存占用 | 说明 |
|------|---------|------|
| 集成系统 | ~5MB | 基础框架 |
| 攻击系统 | ~10MB | 包含优化算法 |
| 防御系统 | ~3MB | 轻量级设计 |
| 威胁评估 | ~2MB | 计算模块 |

#### 决策质量分析

**威胁规避效果**:
- DE优化模式: 威胁度平均降低12-15%
- 行为树模式: 威胁度平均降低8-10%

**攻击目标选择准确率**:
- 行为树模式: 85-90%
- 优化模式: 90-95%

### 📈 扩展性分析

#### 飞机数量扩展性

```python
# 时间复杂度分析
# 集成系统: O(n) - 线性增长
# 攻击系统: O(n×m) - n个友机, m个敌机
# 防御系统: O(n×k) - n个飞机, k个导弹
```

#### 算法收敛性

**DE算法收敛特性**:
- 通常在50-100代内收敛
- 收敛率: 95%以上
- 收敛判据: 适应度改善 < 1e-6

**NSGA-II收敛特性**:
- 需要100-200代达到良好分布
- 帕累托前沿质量指标IGD < 0.01

---

## 扩展开发

### 🔧 添加新的决策模式

#### 1. 攻击系统扩展

```python
# 在 attack_expertsystem.py 中添加新模式
class ExpertSystem:
    def __init__(self, mode='optimization', **kwargs):
        self.mode = mode
        if mode == 'reinforcement_learning':
            self.rl_agent = RLAgent(**kwargs)
    
    def _process_reinforcement_learning(self, state):
        """强化学习模式处理"""
        return self.rl_agent.get_action(state)
```

#### 2. 防御系统扩展

```python
# 在 defend_expertsystem.py 中添加新模式
class DefendExpertSystem:
    def __init__(self, mode="de", **kwargs):
        if mode == "neural_network":
            self.nn_model = NeuralNetworkModel(**kwargs)
    
    def _process_neural_network(self, state):
        """神经网络模式处理"""
        return self.nn_model.predict(state)
```

### 🧠 添加新的威胁评估模型

```python
# 创建新的威胁评估模型
class AdvancedThreatModel:
    def __init__(self, **params):
        self.params = params
    
    def evaluate_threat(self, aircraft, threats):
        """高级威胁评估算法"""
        pass
    
    def get_threat_matrix(self, state):
        """生成威胁矩阵"""
        pass

# 注册到系统中
from common.registry import register_class
register_class('AdvancedThreatModel', AdvancedThreatModel)
```

### 🌳 扩展行为树节点

```python
# 添加新的条件节点
class IsLowFuelCondition(ConditionNode):
    def execute(self, context):
        aircraft = context.get('aircraft')
        return aircraft.get('fuel', 100) < 20

# 添加新的动作节点
class RefuelAction(ActionNode):
    def execute(self, context):
        # 返回前往最近加油点的动作
        return self.calculate_refuel_action(context)

# 注册节点
from expert.behavior_tree.nodes import register_node
register_node('IsLowFuelCondition', IsLowFuelCondition)
register_node('RefuelAction', RefuelAction)
```

### 📊 添加新的优化算法

```python
# 创建新的优化算法
class ParticleSwarmOptimization:
    def __init__(self, **params):
        self.params = params
    
    def optimize(self, objective_function, bounds):
        """粒子群优化算法"""
        pass
    
    def process_state(self, state):
        """处理状态接口"""
        pass

# 集成到系统中
class ExpertSystem:
    def __init__(self, optimization_algorithm="nsga", **kwargs):
        if optimization_algorithm == "pso":
            self.optimizer = ParticleSwarmOptimization(**kwargs)
```

---

## 测试验证

### 🧪 测试框架

#### 集成测试

```bash
# 运行完整集成测试
python expert/test_expertsystem.py

# 运行演示程序
python expert/demo_expertsystem.py

# 运行性能测试
python test_performance.py
```

#### 单元测试

```bash
# 攻击系统测试
python test_attack_system.py

# 防御系统测试  
python test_defend_system.py

# 威胁评估测试
python test_threat_evaluation.py
```

### 📋 测试场景

#### 标准测试场景

1. **单机无威胁**: 验证攻击决策正确性
2. **单机高威胁**: 验证防御系统响应
3. **多机混合威胁**: 验证智能分发机制
4. **边界条件**: 验证系统健壮性


---

## 常见问题

### ❓ 系统集成问题

**Q: 如何解决攻击和防御系统的兼容性问题？**

A: 集成专家系统通过标准化的接口和数据格式确保兼容性：

```python
# 标准化接口确保兼容性
def get_action(self, aircraft_id, state):
    """统一的动作获取接口"""
    pass

def get_explanation(self, aircraft_id, state):
    """统一的解释获取接口"""
    pass
```

**Q: 威胁阈值如何设置？**

A: 威胁阈值设置建议：
- 高威胁阈值: 0.7-0.8 (保守) / 0.5-0.6 (激进)
- 低威胁阈值: 0.2-0.3 (保守) / 0.4-0.5 (激进)
- 根据实际作战需求和风险承受能力调整

### ⚙️ 性能优化问题

**Q: 如何提高系统响应速度？**

A: 性能优化策略：

1. **选择快速模式**:
   ```python
   expert = ExpertSystem(
       attack_mode="behavior_tree",  # 快速决策
       defend_mode="bt"              # 快速逃逸
   )
   ```

2. **减少优化迭代次数**:
   ```python
   de_config = {
       'pop_size': 30,    # 减少种群规模
       'max_iter': 100    # 减少迭代次数
   }
   ```

3. **使用缓存机制**:
   ```python
   # 缓存态势计算结果
   cached_expert = CachedExpertSystem(expert)
   ```

**Q: 内存使用过高怎么办？**

A: 内存优化方法：
- 及时清理中间计算结果
- 使用流式处理大批量数据
- 调整优化算法的种群大小

### 🐛 常见错误处理

**Q: 配置文件加载失败**

A: 检查配置文件格式和路径：
```python
try:
    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
except FileNotFoundError:
    print(f"配置文件未找到: {config_path}")
except yaml.YAMLError as e:
    print(f"配置文件格式错误: {e}")
```

**Q: 状态数据格式错误**

A: 验证输入数据格式：
```python
def validate_state(state):
    """验证状态数据格式"""
    required_keys = ['our_aircrafts', 'enemies']
    for key in required_keys:
        if key not in state:
            raise ValueError(f"缺少必需字段: {key}")
    
    # 验证飞机数据格式
    for aircraft in state['our_aircrafts']:
        required_aircraft_keys = ['speed', 'height', 'heading', 'position']
        for key in required_aircraft_keys:
            if key not in aircraft:
                raise ValueError(f"飞机数据缺少字段: {key}")
```

---

## 总结

智能飞机作战专家系统是一个功能完整、架构清晰、性能优良的综合性决策支持系统。通过模块化设计和智能分发机制，系统能够在复杂战场环境中为多架飞机提供实时、准确的作战决策指导。

### 🎯 核心优势

1. **智能化**: 基于威胁感知的自适应决策
2. **模块化**: 松耦合的组件设计，易于扩展
3. **高性能**: 毫秒级响应时间，满足实时需求
4. **可解释**: 详细的决策推理过程
5. **灵活性**: 多种算法模式和配置选项

### 🚀 未来发展

1. **深度学习集成**: 引入神经网络决策模型
2. **多目标协同**: 扩展到更复杂的协同作战场景
3. **自适应学习**: 基于历史数据的参数自动调优
4. **分布式部署**: 支持大规模分布式计算
5. **可视化界面**: 直观的决策过程展示


---

**版本信息**: v2.0.0  
**最后更新**: 2025年7月4日  
**文档作者**: 郑文博
