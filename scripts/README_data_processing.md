# 数据处理脚本说明

此目录包含处理全局状态数据集的脚本，用于将原始的战场仿真数据转换为神经网络训练所需的格式。

## 文件说明

### 核心脚本

- **`process_global_dataset.py`** - 主要数据处理脚本
- **`test_data_processing.py`** - 数据处理功能测试脚本
- **`inspect_data.py`** - 数据结构检查工具

### 功能概述

#### `process_global_dataset.py`

**主要功能：**
1. **补充坠毁飞机信息**：当飞机坠毁后，原始数据中缺失该飞机的状态信息，脚本会自动补充这些缺失信息，保持数据完整性
2. **数据格式转换**：将原始的战场状态数据转换为适合神经网络训练的输入-输出格式
3. **决策动作处理**：提取和合并决策标志位，生成标准化的决策向量

**处理逻辑：**

0. **pkl文件读取**：脚本现在支持追加写入的pkl文件，会循环调用`pickle.load()`直到文件结束，确保读取所有的数据对象。

1. **坠毁飞机补充规则：**
   - 我方飞机 (`our_aircrafts`) 和敌方飞机 (`enemies`) 的缺失信息用 `-1` 填充
   - `enhanced_info` 字段：
     - `optimal_targets`, `max_threat_enemies` 缺失值用 `-1` 填充
     - `optimal_targets_evalThreatValue`, `max_threat_enemies_evalThreatValue`, `friendly_situation_values` 缺失值用 `0.0` 填充
     - `overall_situation_value` 缺失值用 `0.0` 填充
     - `max_threat_missiles` 缺失值用 `(0.0, -1)` 填充
   - `actions` 所有字段用 `-1` 填充
   - `rewards` 用 `0.0` 填充

2. **输出格式转换：**
   - `input_obs`: 包含 `our_aircrafts` + `enemies` + `enhanced_info` + `missiles` 的特征向量
   - `input_last_action`: 上一步的动作（由于数据结构限制，当前统一设为0）
   - `input_reward`: 当前步骤所有飞机奖励的总和
   - `output_actions`: 决策向量，每架飞机3个决策：[合并防御攻击决策, 支援决策, 雷达决策]

3. **决策合并逻辑：**
   - `use_defense_decision` 和 `use_attack_decision` 互斥，合并为第0位：
     - 防御决策=1 → 合并决策=0
     - 攻击决策=1 → 合并决策=1
     - 其他情况 → 合并决策=-1
   - `use_support_decision` 作为第1位
   - `use_radar_decision` 作为第2位

## 使用方法

### 基本用法

```bash
# 处理数据集
python scripts/process_global_dataset.py \
  --input data/global_state_dataset.pkl \
  --output data/processed_global_dataset.pkl \
  --validate

# 查看帮助
python scripts/process_global_dataset.py --help
```

### 参数说明

- `--input, -i`: 输入pkl文件路径（默认: `data/global_state_dataset.pkl`）
- `--output, -o`: 输出pkl文件路径（默认: `data/processed_global_dataset.pkl`）
- `--config, -c`: 配置文件路径，用于获取飞机数量（默认: `configs/generators.yaml`）
- `--validate`: 处理完成后验证数据格式

### 测试和验证

```bash
# 运行测试脚本（创建测试数据并验证处理流程）
python scripts/test_data_processing.py

# 检查原始数据结构
python scripts/inspect_data.py
```

## 数据格式说明

### 输入格式（原始pkl数据）

```python
# 每个步骤的数据结构
{
    'state': {
        'raw_state': {
            'our_aircrafts': [
                {
                    'position': array([float, float]),
                    'speed': float,
                    'height': float,
                    'heading': float,
                    'Interceptor_missile_nums': int,
                    'name': string
                }
            ],
            'enemies': [...],  # 同our_aircrafts格式
            'missiles': [...]  # 导弹信息列表
        },
        'enhanced_info': {
            'optimal_targets': [int, ...],
            'max_threat_enemies': [int, ...],
            'optimal_targets_evalThreatValue': [float, ...],
            'max_threat_enemies_evalThreatValue': [float, ...],
            'friendly_situation_values': [float, ...],
            'overall_situation_value': float,
            'max_threat_missiles': [(float, int), ...]
        }
    },
    'actions': [
        {
            'speed': float,
            'height': float,
            'heading': float,
            'position': array([float, float]),
            'do_maneuver': bool,
            'launch_missile': bool,
            'use_defense_decision': int,
            'use_attack_decision': int,
            'use_support_decision': int,
            'use_radar_decision': int
        }
    ],
    'rewards': [float, ...]
}
```

### 输出格式（处理后的训练数据）

```python
{
    'input_obs': np.array([...], dtype=float32),        # 观察向量
    'input_last_action': np.array([...], dtype=float64), # 上一步动作
    'input_reward': float,                              # 奖励总和
    'output_actions': np.array([...], dtype=int32)     # 决策向量
}
```

## 处理结果示例

### 原始数据分析
经过测试，`global_state_dataset.pkl` 文件的实际结构：
- 使用追加写入方式保存，包含多个pickle对象
- 每个pickle对象是一场完整对局（包含多个步骤的列表）
- 示例：2场对局，每场70个步骤，总计140个训练步骤

### 处理结果
```
数据处理完成！
============================================================
输入文件: data/global_state_dataset.pkl  
输出文件: data/processed_global_dataset_with_names.pkl
总对局数: 2
总步数: 140
训练样本数: 140
输入观察维度: 43
输出动作维度: 6
============================================================
```

**维度说明：**
- 输入观察维度43 = 我方飞机×7特征×2架 + 敌方飞机×7特征×2架 + enhanced_info(15维) + missiles变长(0)
- 每架飞机7特征 = position(2) + speed + height + heading + missile_nums + name_id  
- enhanced_info(15维) = optimal_targets(2) + max_threat_enemies(2) + eval威胁值(6) + overall_value(1) + max_threat_missiles(4)
- 输出动作维度6 = 飞机数2 × 决策类型3

**实际name ID验证：**
- 蓝方飞机IDs: [1.0, 2.0] (从blue_1, blue_2提取)  
- 红方飞机IDs: [1.0, 2.0] (从red_1, red_2提取)

## 注意事项

1. **配置文件依赖**：脚本会尝试从配置文件读取飞机数量，如果配置文件不存在，默认使用2v2设置

2. **数据完整性**：脚本会自动处理坠毁飞机的情况，确保所有输出样本的维度一致

3. **内存使用**：处理大型数据集时请注意内存使用情况

4. **数据验证**：建议使用 `--validate` 参数在处理后检查数据格式的正确性

## 日志文件

处理过程中的详细日志会保存到 `scripts/dataset_processing.log` 文件中，便于调试和监控处理进度。

## 扩展和定制

如需修改处理逻辑，主要关注 `GlobalDatasetProcessor` 类中的以下方法：

- `complete_crashed_aircraft_info()`: 修改坠毁飞机信息补充规则
- `_build_input_obs()`: 调整输入观察向量的构建方式  
- `_extract_decision_actions()`: 修改决策动作的提取和合并逻辑