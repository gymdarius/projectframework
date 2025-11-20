# TD3 Baseline

Twin Delayed Deep Deterministic Policy Gradient (TD3) 算法实现，支持监督学习预训练和强化学习微调的共享参数结构。

## 特性

- **完整的TD3算法实现**：包含Actor-Critic网络、目标网络、延迟策略更新等核心特性
- **共享参数结构**：支持监督学习预训练后进行强化学习微调
- **模块化设计**：易于扩展和自定义
- **虚假测试环境**：内置测试环境，便于快速验证算法功能
- **完整的使用示例**：包含训练、评估、可视化等完整流程

## 文件结构

```
td3_baseline/
├── __init__.py          # 包初始化文件
├── TD3.py              # TD3算法核心实现
├── model.py            # 网络模型定义
├── utils.py            # 工具函数
├── fake_env.py         # 虚假测试环境
├── example_usage.py    # 使用示例
└── README.md           # 说明文档
```

## 安装依赖

```bash
pip install torch numpy matplotlib
```

## 快速开始

### 1. 基本使用

```python
from td3_baseline import TD3Agent, create_fake_env, EnvWrapper

# 创建环境
env = create_fake_env("default")
env = EnvWrapper(env)

# 创建TD3智能体
agent = TD3Agent(
    obs_dim=env.obs_dim,
    action_dim=env.action_dim,
    max_action=env.action_high,
    use_shared_encoder=True
)

# 训练循环示例
obs = env.reset()
for step in range(1000):
    action = agent.select_action(obs, deterministic=False)
    next_obs, reward, done, info = env.step(action)
    
    # 存储经验并训练（需要经验回放缓冲区）
    # ...
    
    if done:
        obs = env.reset()
    else:
        obs = next_obs
```

### 2. 完整训练流程

```python
from td3_baseline import train_td3_agent, evaluate_agent, plot_training_results

# 训练TD3智能体
training_history = train_td3_agent(
    env_type="default",
    total_timesteps=50000,
    use_pretrained_encoder=False,
    verbose=True
)

# 绘制训练结果
plot_training_results(training_history, "training_results.png")
```

### 3. 监督学习预训练

```python
from td3_baseline import pretrain_encoder, TD3Agent

# 预训练编码器
pretrain_encoder(
    env_type="default",
    num_samples=10000,
    num_epochs=100,
    save_path="pretrained_encoder.pth"
)

# 使用预训练编码器创建智能体
agent = TD3Agent(
    obs_dim=20,  # 根据环境设置
    action_dim=3,
    use_shared_encoder=True
)
agent.load_pretrained_encoder("pretrained_encoder.pth")
```

## 主要组件

### TD3Agent

TD3算法的主要实现类，包含以下功能：

- `select_action(obs, deterministic=False)`: 选择动作
- `train(batch)`: 训练网络
- `save(filepath)`: 保存模型
- `load(filepath)`: 加载模型
- `load_pretrained_encoder(filepath)`: 加载预训练编码器

### 网络模型

- `TD3Networks`: 完整的TD3网络集合（Actor + 2个Critic）
- `DeterministicPolicy`: 确定性策略网络（Actor）
- `QNetwork`: Q值网络（Critic）
- `SharedEncoder`: 共享编码器，支持预训练

### 环境

- `FakeEnv`: 通用虚假连续控制环境
- `FakeCartPoleEnv`: CartPole风格的连续控制环境
- `EnvWrapper`: 环境包装器，提供标准化接口

## 配置参数

### TD3Agent参数

```python
agent = TD3Agent(
    obs_dim=20,                    # 观测维度
    action_dim=3,                  # 动作维度
    max_action=1.0,                # 最大动作值
    
    # 网络参数
    actor_hidden_sizes=[256, 256],      # Actor隐藏层大小
    critic_hidden_sizes=[256, 256],     # Critic隐藏层大小
    use_shared_encoder=True,            # 是否使用共享编码器
    encoder_hidden_sizes=[256, 256],    # 编码器隐藏层大小
    encoder_output_size=256,            # 编码器输出大小
    
    # TD3参数
    exploration_noise=0.1,         # 探索噪声
    target_noise=0.2,              # 目标噪声
    target_noise_clip=0.5,         # 目标噪声裁剪
    policy_delay=2,                # 策略延迟更新
    
    # 训练参数
    actor_lr=3e-4,                 # Actor学习率
    critic_lr=3e-4,                # Critic学习率
    gamma=0.99,                    # 折扣因子
    tau=0.005,                     # 软更新系数
)
```

### 训练参数

```python
training_history = train_td3_agent(
    env_type="default",                 # 环境类型
    total_timesteps=50000,              # 总训练步数
    batch_size=256,                     # 批次大小
    buffer_size=100000,                 # 经验回放缓冲区大小
    start_timesteps=1000,               # 开始训练前的随机探索步数
    eval_freq=5000,                     # 评估频率
    save_model=True,                    # 是否保存模型
    model_save_path="td3_model.pth",    # 模型保存路径
    use_pretrained_encoder=False,       # 是否使用预训练编码器
    pretrained_encoder_path="pretrained_encoder.pth",  # 预训练编码器路径
    seed=42,                            # 随机种子
    verbose=True                        # 是否打印详细信息
)
```

## 使用自定义环境

要使用自定义环境，您的环境需要实现以下接口：

```python
class CustomEnv:
    def reset(self) -> np.ndarray:
        """重置环境，返回初始观测"""
        pass
    
    def step(self, action: np.ndarray) -> Tuple[np.ndarray, float, bool, Dict]:
        """执行动作，返回(下一个观测, 奖励, 是否结束, 额外信息)"""
        pass
    
    def get_obs_dim(self) -> int:
        """返回观测维度"""
        pass
    
    def get_action_dim(self) -> int:
        """返回动作维度"""
        pass
    
    def get_action_bounds(self) -> Tuple[float, float]:
        """返回动作边界(最小值, 最大值)"""
        pass

# 使用自定义环境
custom_env = CustomEnv()
env = EnvWrapper(custom_env)

agent = TD3Agent(
    obs_dim=env.obs_dim,
    action_dim=env.action_dim,
    max_action=env.action_high
)
```

## 运行示例

运行完整的训练示例：

```bash
cd td3_baseline
python example_usage.py
```

这将执行以下步骤：
1. 监督学习预训练编码器
2. TD3强化学习训练
3. 评估训练好的智能体
4. 绘制训练结果

## 注意事项

1. **设备支持**：代码自动检测并使用GPU（如果可用），否则使用CPU
2. **随机种子**：为了结果的可重现性，建议设置随机种子
3. **内存使用**：经验回放缓冲区会占用一定内存，可根据需要调整`buffer_size`
4. **训练稳定性**：TD3算法相对稳定，但在某些环境中可能需要调整超参数

## 扩展和自定义

### 自定义网络结构

```python
from td3_baseline import TD3Networks

# 创建自定义网络
networks = TD3Networks(
    obs_dim=20,
    action_dim=3,
    actor_hidden_sizes=[512, 512, 256],     # 更深的Actor网络
    critic_hidden_sizes=[512, 512, 256],    # 更深的Critic网络
    use_shared_encoder=True,
    encoder_hidden_sizes=[512, 256],        # 自定义编码器结构
    encoder_output_size=128
)
```

### 自定义奖励函数

在自定义环境中实现特定的奖励函数：

```python
def _compute_reward(self, action):
    # 自定义奖励计算逻辑
    distance_reward = -np.linalg.norm(self.state - self.target)
    action_penalty = -0.01 * np.sum(action ** 2)
    success_bonus = 10.0 if self.is_success() else 0.0
    
    return distance_reward + action_penalty + success_bonus
```

## 许可证

本项目基于原始POMDP baselines项目提取，遵循相应的开源许可证。

## 贡献

欢迎提交问题和改进建议！
