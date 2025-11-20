"""
新架构使用示例
演示如何使用重构后的TD3架构进行Actor监督预训练和强化学习
"""
import numpy as np
import torch
from datetime import datetime
import os
import sys
import yaml
import logging
import time
import glob
# 添加项目根目录到路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 使用绝对导入替代相对导入
from env.pyarkservice import arksim_env
from TD3 import GlobalTD3Agent, create_global_actor_pretrainer
from utils import ReplayBuffer, get_supervised_data, inverse_transform_actions, transform_state, DataProcessor, plot_training_curves, calculate_binary_action_accuracy, plot_reinforcement_learning_curves, plot_individual_agent_rewards, plot_q_value_analysis
from interface import convert_neural_actions_to_expert_actions,convert_obs_to_model_input
from expert.expertsystem import create_expert_system_from_config
from generators import RandomScenarioModifier
# 配置日志
# 定义绿色ANSI转义码
GREEN = "\033[32m"
RESET = "\033[0m"

class GreenInfoFormatter(logging.Formatter):
    def format(self, record):
        msg = super().format(record)
        if record.levelno == logging.INFO:
            return f"{GREEN}{msg}{RESET}"
        return msg

# 用你原来的格式
fmt = "%(asctime)s %(levelname)s [%(name)s] %(message)s"

# 新建StreamHandler并设置自定义Formatter
handler = logging.StreamHandler()
handler.setFormatter(GreenInfoFormatter(fmt))

# 重新设置root logger
logging.root.handlers = [handler]
logging.root.setLevel(logging.INFO)

logger = logging.getLogger(__name__)

def load_config(path: str = "configs/generators.yaml") -> dict:
    if not os.path.isabs(path):
        # 用项目根目录和 path 拼接
        # 先找到当前文件（generators.py）路径的上一级（即项目根目录）
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        
        #path = os.path.join(project_root, path)
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def custom_train_test_split(*arrays, test_size=0.1, random_state=None, shuffle=True):
    """
    自定义数据分割函数，用于替代sklearn.model_selection.train_test_split
    
    Args:
        *arrays: 需要分割的数组列表
        test_size: 测试集比例 (0-1)
        random_state: 随机种子
        shuffle: 是否随机打乱数据
    
    Returns:
        分割后的数组列表 [train_array1, test_array1, train_array2, test_array2, ...]
    """
    if len(arrays) == 0:
        raise ValueError("至少需要提供一个数组")
    
    # 检查所有数组的长度是否一致
    n_samples = len(arrays[0])
    for i, array in enumerate(arrays[1:], 1):
        if len(array) != n_samples:
            raise ValueError(f"数组 {i} 的长度 ({len(array)}) 与第一个数组的长度 ({n_samples}) 不一致")
    
    # 设置随机种子
    if random_state is not None:
        np.random.seed(random_state)
    
    # 创建索引数组
    indices = np.arange(n_samples)
    
    # 随机打乱索引
    if shuffle:
        np.random.shuffle(indices)
    
    # 计算分割点
    test_samples = int(n_samples * test_size)
    train_samples = n_samples - test_samples
    
    # 分割索引
    train_indices = indices[:train_samples]
    test_indices = indices[train_samples:]
    
    # 分割所有数组
    result = []
    for array in arrays:
        array = np.array(array)  # 确保是numpy数组
        train_array = array[train_indices]
        test_array = array[test_indices]
        result.extend([train_array, test_array])
    
    return result

def load_all_pkl_files(data_dir, global_obs_dim, num_agents, action_dim, use_data_preprocessing=True, normalization_method='standardization'):
    """
    加载指定目录下的所有.pkl文件并合并数据
    
    Args:
        data_dir: 数据目录路径
        global_obs_dim: 全局观测维度
        num_agents: 智能体数量
        action_dim: 单个智能体动作维度
        use_data_preprocessing: 是否使用数据预处理
        normalization_method: 数据预处理方法
    
    Returns:
        合并后的obs_data, action_data, prev_action_data, reward_data
    """
    all_obs = []
    all_actions = []
    all_prev_actions = []
    all_rewards = []
    
    # 构建完整路径
    if not os.path.isabs(data_dir):
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        data_dir = os.path.join(project_root, "reinforcelearning", data_dir)
    
    # 查找所有.pkl文件
    pkl_files = glob.glob(os.path.join(data_dir, "*.pkl"))
    
    if not pkl_files:
        raise ValueError(f"在目录 {data_dir} 中未找到任何.pkl文件")
    
    print(f"找到 {len(pkl_files)} 个数据文件:")
    for file_path in pkl_files:
        print(f"  - {os.path.basename(file_path)}")
    
    # 逐个加载文件
    for file_path in pkl_files:
        try:
            print(f"正在加载文件: {os.path.basename(file_path)}")
            
            if use_data_preprocessing:
                # 使用DataProcessor处理数据
                processor = DataProcessor()
                obs, actions, prev_actions, rewards = processor.process_dataset(
                    expert_data_path=file_path,
                    obs_padding_dim=global_obs_dim,
                    num_agents=num_agents,
                    action_dim_per_agent=action_dim,
                    normalization_method=normalization_method
                )
            else:
                # 使用原始数据加载方法
                obs, actions, prev_actions, rewards = get_supervised_data(
                    expert_data_path=file_path,
                    obs_padding_dim=global_obs_dim,
                    num_agents=num_agents,
                    action_dim_per_agent=action_dim,
                )
            
            # 合并数据
            all_obs.append(obs)
            all_actions.append(actions)
            all_prev_actions.append(prev_actions)
            all_rewards.append(rewards)
            
            print(f"  成功加载 {len(obs)} 条数据")
            
        except Exception as e:
            print(f"警告: 加载文件 {os.path.basename(file_path)} 时出错: {e}")
            continue
    
    # 合并所有数据
    if not all_obs:
        raise ValueError("未能成功加载任何数据文件")
    
    combined_obs = np.concatenate(all_obs, axis=0)
    combined_actions = np.concatenate(all_actions, axis=0)
    combined_prev_actions = np.concatenate(all_prev_actions, axis=0)
    combined_rewards = np.concatenate(all_rewards, axis=0)
    
    print(f"数据合并完成，总共 {len(combined_obs)} 条数据")
    
    return combined_obs, combined_actions, combined_prev_actions, combined_rewards

def supervised_pretraining(
        num_agents=2,  # 智能体数量
        global_obs_dim=128,  # 多智能体观测维度 
        action_dim=4,  # 更新为4维动作
        num_episodes=500,
        batch_size=64,
        embedding_hidden_size=128,
        embedding_output_size=64,
        rnn_type='LSTM',
        rnn_hidden_size=256,
        sequence_length=32,
        actor_mlp_hidden_sizes=[256, 256],
        critic_mlp_hidden_sizes=[256, 256],
        binary_action=True,
        max_action=1.0,
        learning_rate=1e-5,
        save_frequency=50,  # 每隔多少episode保存一次模型
        expert_data_path=None,
        save_path="models/pretrained_models/",
        use_data_preprocessing=True,  # 是否使用数据预处理
        normalization_method='standardization',  # 数据预处理方法：'standardization' 或 'min_max'
        # 学习率调度器参数
        use_lr_scheduler=False,  # 是否启用学习率调度器
        scheduler_type='step',  # 调度器类型：'step', 'plateau', 'cosine'
        scheduler_params=None,  # 调度器参数字典
        # 可视化参数
        enable_visualization=True,  # 是否启用训练可视化
        # 新增参数：数据分割和验证
        validation_split=0.1,  # 验证集比例，默认为10%
        random_seed=42,       # 随机种子，默认为42
        validation_frequency=100,  # 每隔多少epoch进行一次验证
        load_all_pkl_data=True,  # 是否加载目录下的所有.pkl文件
        ):
    """
    监督学习预训练示例
    Args:
        num_agents: 智能体数量
        global_obs_dim: 观测维度（包含身份编码）
        action_dim: 动作维度
        num_episodes: 训练轮数
        batch_size: 训练批次大小
        save_frequency: 每隔多少episode保存一次模型
        expert_data_path: 专家数据路径
    """   
    print("=== 监督学习预训练示例 ===")
    global_action_dim = action_dim * num_agents  # 全局动作维度
    
    # 设置随机种子以确保可重复性
    print(f"设置随机种子: {random_seed}")
    np.random.seed(random_seed)
    torch.manual_seed(random_seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed(random_seed)
        torch.cuda.manual_seed_all(random_seed)
    
    # 数据加载：支持多文件或单文件加载
    if load_all_pkl_data and expert_data_path and os.path.isdir(expert_data_path):
        print("使用多文件数据加载模式...")
        obs_data, action_data, prev_action_data, reward_data = load_all_pkl_files(
            data_dir=expert_data_path,
            global_obs_dim=global_obs_dim,
            num_agents=num_agents,
            action_dim=action_dim,
            use_data_preprocessing=use_data_preprocessing,
            normalization_method=normalization_method
        )
    elif use_data_preprocessing:
        # 使用DataProcessor处理数据
        print("使用DataProcessor处理监督学习数据...")
        processor = DataProcessor()
        obs_data, action_data, prev_action_data, reward_data = processor.process_dataset(
            expert_data_path=expert_data_path,
            obs_padding_dim=global_obs_dim,
            num_agents=num_agents,
            action_dim_per_agent=action_dim,
            normalization_method=normalization_method  # 对obs数据进行预处理
        )        
    else:
        # 直接使用原始数据，不进行预处理
        print("直接加载原始数据，不使用数据预处理...")
        obs_data, action_data, prev_action_data, reward_data = get_supervised_data(
            expert_data_path=expert_data_path,
            obs_padding_dim=global_obs_dim,
            num_agents=num_agents,
            action_dim_per_agent=action_dim,
        )
    
    # 数据分割：训练集和验证集
    print(f"数据分割：训练集 {1-validation_split:.0%}，验证集 {validation_split:.0%}")
    split_result = custom_train_test_split(
        obs_data, action_data, prev_action_data, reward_data,
        test_size=validation_split,
        random_state=random_seed,
        shuffle=True
    )
    
    # 解包分割结果
    train_obs, val_obs = split_result[0], split_result[1]
    train_action, val_action = split_result[2], split_result[3]
    train_prev_action, val_prev_action = split_result[4], split_result[5]
    train_reward, val_reward = split_result[6], split_result[7]
    
    # 确保所有数据都是numpy数组
    train_obs = np.array(train_obs)
    val_obs = np.array(val_obs)
    train_action = np.array(train_action)
    val_action = np.array(val_action)
    train_prev_action = np.array(train_prev_action)
    val_prev_action = np.array(val_prev_action)
    train_reward = np.array(train_reward)
    val_reward = np.array(val_reward)
    
    print(f"训练集大小: {len(train_obs)}, 验证集大小: {len(val_obs)}")
    
    # 创建全局Actor预训练器（支持学习率调度器）
    print("创建全局Actor预训练器...")
    pretrainer, networks = create_global_actor_pretrainer(
        global_obs_dim=global_obs_dim,
        global_action_dim=global_action_dim,
        num_agents=num_agents,
        action_dim_per_agent=action_dim,
        reward_dim=num_agents,
        embedding_hidden_size=embedding_hidden_size,
        embedding_output_size=embedding_output_size,
        rnn_type=rnn_type,
        rnn_hidden_size=rnn_hidden_size,
        sequence_length=sequence_length,
        actor_mlp_hidden_sizes=actor_mlp_hidden_sizes,
        critic_mlp_hidden_sizes=critic_mlp_hidden_sizes,
        binary_action=binary_action,
        max_action=max_action,
        learning_rate=learning_rate,
        use_lr_scheduler=use_lr_scheduler,
        scheduler_type=scheduler_type,
        scheduler_params=scheduler_params,
    )
    
    # 准备可视化数据收集
    losses_history = []
    accuracies_history = []
    val_losses_history = []
    val_accuracies_history = []
    learning_rates_history = []
    
    # 监督学习训练
    print("开始监督学习训练...")    
    
    for epoch in range(num_episodes):
        epoch_losses = []
        epoch_accuracies = []
        
        # 随机打乱训练数据
        indices = np.random.permutation(len(train_obs))
        
        for i in range(0, len(train_obs), batch_size):
            batch_indices = indices[i:i+batch_size]
            obs_batch = train_obs[batch_indices]
            action_batch = train_action[batch_indices]
            prev_action_batch = train_prev_action[batch_indices]
            reward_batch = train_reward[batch_indices]
            
            # 训练步骤
            loss = pretrainer.train_step(obs_batch, action_batch, prev_action_batch, reward_batch)
            epoch_losses.append(loss)
            
            # 计算训练准确率（对于二进制动作）
            if binary_action:
                accuracy = calculate_binary_action_accuracy(
                    pretrainer.networks.actor.mlp(
                        torch.cat([
                            pretrainer.networks.actor.forward_embeddings(
                                torch.from_numpy(obs_batch).float().to(pretrainer.device),
                                torch.from_numpy(prev_action_batch).float().to(pretrainer.device),
                                torch.from_numpy(reward_batch).float().to(pretrainer.device)
                            )[0],
                            pretrainer.networks.actor.forward_rnn(
                                *pretrainer.networks.actor.forward_embeddings(
                                    torch.from_numpy(obs_batch).float().to(pretrainer.device),
                                    torch.from_numpy(prev_action_batch).float().to(pretrainer.device),
                                    torch.from_numpy(reward_batch).float().to(pretrainer.device)
                                )[1:4], None
                            )[0]
                        ], dim=-1)
                    ).detach(),
                    action_batch
                )
                epoch_accuracies.append(accuracy)
        
        # 记录epoch统计数据
        avg_loss = np.mean(epoch_losses)
        avg_accuracy = np.mean(epoch_accuracies) if epoch_accuracies else 0.0
        current_lr = pretrainer.get_current_lr()
        
        losses_history.append(avg_loss)
        accuracies_history.append(avg_accuracy)
        learning_rates_history.append(current_lr)
        
        # 验证评估
        val_loss = 0.0
        val_accuracy = 0.0
        if (epoch + 1) % validation_frequency == 0:
            print(f"  进行验证评估...")
            
            # 在验证集上评估
            with torch.no_grad():
                val_losses = []
                val_accuracies = []
                
                for i in range(0, len(val_obs), batch_size):
                    val_obs_batch = val_obs[i:i+batch_size]
                    val_action_batch = val_action[i:i+batch_size]
                    val_prev_action_batch = val_prev_action[i:i+batch_size]
                    val_reward_batch = val_reward[i:i+batch_size]
                    
                    # 确保数据类型正确
                    val_obs_batch = np.array(val_obs_batch)
                    val_action_batch = np.array(val_action_batch)  
                    val_prev_action_batch = np.array(val_prev_action_batch)
                    val_reward_batch = np.array(val_reward_batch)
                    
                    # 计算验证损失（不进行反向传播）
                    val_predictions = pretrainer.networks.actor.forward(
                        torch.from_numpy(val_obs_batch).float().to(pretrainer.device),
                        torch.from_numpy(val_prev_action_batch).float().to(pretrainer.device),
                        torch.from_numpy(val_reward_batch).float().to(pretrainer.device)
                    )
                    
                    # 如果forward返回tuple，取第一个元素（预测结果）
                    if isinstance(val_predictions, tuple):
                        val_predictions = val_predictions[0]
                    
                    val_targets = torch.from_numpy(val_action_batch).float().to(pretrainer.device)
                    
                    if binary_action:
                        val_loss_batch = torch.nn.functional.binary_cross_entropy_with_logits(
                            val_predictions, val_targets, reduction='mean'
                        ).item()
                    else:
                        val_loss_batch = torch.nn.functional.mse_loss(
                            val_predictions, val_targets, reduction='mean'
                        ).item()
                    
                    val_losses.append(val_loss_batch)
                    
                    # 计算验证准确率
                    if binary_action:
                        val_acc_batch = calculate_binary_action_accuracy(val_predictions.detach(), val_action_batch)
                        val_accuracies.append(val_acc_batch)
                
                val_loss = np.mean(val_losses)
                val_accuracy = np.mean(val_accuracies) if val_accuracies else 0.0
                
                print(f"  验证损失: {val_loss:.6f}, 验证准确率: {val_accuracy:.4f}")
        
        # 记录验证指标（如果没有进行验证，使用上一次的值或0）
        if len(val_losses_history) == 0:
            val_losses_history.append(val_loss)
            val_accuracies_history.append(val_accuracy)
        elif (epoch + 1) % validation_frequency == 0:
            val_losses_history.append(val_loss)
            val_accuracies_history.append(val_accuracy)
        else:
            val_losses_history.append(val_losses_history[-1])
            val_accuracies_history.append(val_accuracies_history[-1])
        
        # 更新学习率调度器
        if use_lr_scheduler:
            pretrainer.step_scheduler(avg_loss)
        
        # 打印训练进度
        if (epoch+1) % 10 == 0 or epoch == 0:
            lr_info = f", LR: {current_lr:.2e}" if use_lr_scheduler else ""
            acc_info = f", Accuracy: {avg_accuracy:.4f}" if binary_action else ""
            val_info = f", Val Loss: {val_losses_history[-1]:.6f}, Val Acc: {val_accuracies_history[-1]:.4f}" if binary_action else f", Val Loss: {val_losses_history[-1]:.6f}"
            print(f"Epoch {epoch+1}/{num_episodes}, Loss: {avg_loss:.6f}{acc_info}{lr_info}{val_info}")
        
        # 定期保存模型
        if (epoch+1) % save_frequency == 0:
            pretrained_actor_path = save_path + "pretrained_global_actor_"+str(epoch+1)+".pth"
            os.makedirs(os.path.dirname(pretrained_actor_path), exist_ok=True)
            networks.save_pretrained_actor(pretrained_actor_path)
            #print(f"预训练全局Actor权重已保存: {pretrained_actor_path}")
    
    # 保存最终模型
    final_pretrained_path = save_path + "pretrained_global_actor_final.pth"
    os.makedirs(os.path.dirname(final_pretrained_path), exist_ok=True)
    networks.save_pretrained_actor(final_pretrained_path)
    #print(f"最终预训练全局Actor权重已保存: {final_pretrained_path}")
    
    # 生成训练可视化图表
    if enable_visualization and len(losses_history) > 1:
        print("\n=== 生成训练可视化图表 ===")
        try:
            plot_results = plot_training_curves(
                losses=losses_history,
                accuracies=accuracies_history,
                learning_rates=learning_rates_history,
                save_dir=save_path
            )
            print("训练可视化图表生成完成!")
        except Exception as e:
            print(f"生成可视化图表时发生错误: {e}")
    
    # 训练总结
    print(f"\n=== 监督学习训练总结 ===")
    print(f"总训练轮数: {num_episodes}")
    print(f"最终损失: {losses_history[-1]:.6f}")
    print(f"最佳损失: {min(losses_history):.6f}")
    if binary_action and accuracies_history:
        print(f"最终准确率: {accuracies_history[-1]:.4f}")
        print(f"最佳准确率: {max(accuracies_history):.4f}")
        print(f"最终验证准确率: {val_accuracies_history[-1]:.4f}")
        print(f"最佳验证准确率: {max(val_accuracies_history):.4f}")
    if use_lr_scheduler:
        print(f"初始学习率: {learning_rates_history[0]:.2e}")
        print(f"最终学习率: {learning_rates_history[-1]:.2e}")
    
    return final_pretrained_path

def obs_convert(obs_dict,expert,global_obs_dim):
    global_obs_row = convert_obs_to_model_input(obs_dict,expert)
    padding = np.array([0]*(global_obs_dim-len(global_obs_row)))
    result = np.concatenate((global_obs_row, padding))
    return result

def actions_convert(actions_list,action_dim=4,state={},expert=None):
    return convert_neural_actions_to_expert_actions(actions_list,action_dim,state,expert)

def reinforcement_learning(
        pretrained_actor_path=None,
        save_model_path=None,
        num_agents=2,  # 智能体数量
        global_obs_dim=128,  # 多智能体总体观测维度
        action_dim=4,
        embedding_hidden_size=128,
        embedding_output_size=64,
        rnn_hidden_size=256,
        exploration_noise=0.1,
        actor_lr=1e-5,
        critic_lr=1e-5,
        policy_delay=2,
        target_noise=0.2,
        target_noise_clip=0.5,
        gamma=0.99,
        tau=0.005,
        service_address="tcp://127.0.0.1:60004",
        scenario_paths=["E:/ark/smart_air_arksim/2v2_six_dof.txt"],
        num_episodes=100,
        max_steps_per_episode=200,
        batch_size=64,
        buffer_capacity=100000,
        start_training=2000,  # 开始训练的最小经验数
        train_frequency=100,  # 每隔多少步训练一次
        save_frequency=10,  # 每隔多少episode保存一次模型
        ):
    """
    多智能体强化学习训练 - 集中化训练共享网络
    
    Args:
        pretrained_actor_path: 预训练actor权重路径
        num_agents: 智能体数量
        obs_dim: 观测维度（包含身份编码）
        action_dim: 动作维度
        service_address: 环境服务地址
        scenario_paths: 场景文件路径列表
        num_episodes: 训练轮数
        max_steps_per_episode: 每轮最大步数
        batch_size: 训练批次大小
        buffer_capacity: 经验回放缓冲区容量
        start_training: 开始训练的最小经验数
        train_frequency: 训练频率
        save_frequency: 模型保存频率
    """
    print("\n=== 多智能体强化学习训练开始 ===")
    print(f"配置参数:")
    print(f"  智能体数量: {num_agents}")
    print(f"  智能体总体观测维度: {global_obs_dim}")
    print(f"  单智能体动作维度: {action_dim}")
    print(f"  训练轮数: {num_episodes}")
    print(f"  批次大小: {batch_size}")
    print(f"  缓冲区容量: {buffer_capacity}")
    print(f"  开始训练步数: {start_training}")
    # 获取场景修改器配置并传递给 RandomScenarioModifier
    cfg = load_config("../configs/generators.yaml")
    gen_cfg = cfg.get('generator', {})
    scenario_modifier_config = gen_cfg.get('scenario_modifier', {})
    scenario_path = gen_cfg.get('scenario', ["scenarios/2v2_six_dof.txt"])[0]
    scenario_modifier = RandomScenarioModifier(scenario_path, scenario_modifier_config)
    
    # 创建环境
    print("初始化环境...")
    env = arksim_env(service_address, scenario_paths)
    
    # 创建全局TD3智能体
    print("创建全局TD3智能体...")
    global_action_dim = action_dim * num_agents  # 全局动作维度=单个智能体的动作加编号
    
    agent = GlobalTD3Agent(
        global_obs_dim=global_obs_dim,
        global_action_dim=global_action_dim,
        num_agents=num_agents,
        action_dim_per_agent=action_dim,
        binary_action=True,
        reward_dim=num_agents,
        embedding_hidden_size=embedding_hidden_size,
        embedding_output_size=embedding_output_size,
        rnn_hidden_size=rnn_hidden_size,
        exploration_noise=exploration_noise,
        actor_lr=actor_lr,
        critic_lr=critic_lr,
        policy_delay=policy_delay,
        target_noise=target_noise,
        target_noise_clip=target_noise_clip,
        gamma=gamma,
        tau=tau,
    )
    
    # 加载预训练权重
    if pretrained_actor_path and os.path.exists(pretrained_actor_path):
        print("加载预训练Actor权重...")
        agent.load_pretrained_actor(pretrained_actor_path)
        
        print("将Actor编码器权重复制到Critic网络...")
        agent.load_actor_weights_to_critic()
    else:
        print("未找到预训练权重，从随机初始化开始训练")
    
    # 创建经验回放缓冲区
    print("初始化经验回放缓冲区...")
    buffer = ReplayBuffer(
        capacity=buffer_capacity,
        global_obs_dim=global_obs_dim,
        global_action_dim=global_action_dim,
        global_reward_dim=num_agents,  # 修改为支持多智能体奖励
    )
    
    # 训练统计 - 增强版本，支持更多指标
    all_episode_rewards = []  # 存储每个episode的总奖励
    individual_episode_rewards = []  # 存储各智能体单独奖励
    episode_lengths = []
    training_losses = {'actor': [], 'critic': []}
    q_values_history = []  # 存储Q值统计信息
    exploration_noise_history = []  # 存储探索噪声（如果需要动态调整）
    learning_rates_history = []  # 存储学习率（如果使用调度器）
    total_steps = 0
    
    #创建专家系统
    # 动态计算配置文件路径，确保无论从哪里运行都能找到配置文件
    config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "configs", "generators.yaml")
    expert = create_expert_system_from_config(config_path)
    print("开始强化学习训练...")
    
    try:
        for episode in range(num_episodes):
             # 1. 随机化战场想定
            logger.info("步骤 1: 随机化战场想定参数...")
            aircraft_params = scenario_modifier.randomize_scenario()
            if not aircraft_params:
                raise Exception("战场想定随机化失败")
            # 记录随机化参数
            logger.info("随机化参数详情:")
            for aircraft_name, params in aircraft_params.items():
                logger.info(f"  {aircraft_name}:")
                logger.info(f"    速度: 北{params['velocity'][0]:.1f} 东{params['velocity'][1]:.1f} fps")
                logger.info(f"    位置: 纬度{params['position'][0]:.2f} 经度{params['position'][1]:.2f}")
                logger.info(f"    高度: {params['altitude']:.0f} m")
                logger.info(f"    航向: {params['heading']:.1f}°")
            # 重置环境
            global_obs_raw = env.reset()
            while (not global_obs_raw):
                time.sleep(1)
                global_obs_raw = env.get_obs()
            # 初始化所有智能体的状态
            prev_actions = [np.zeros(action_dim, dtype=np.float32) for _ in range(num_agents)]
            episode_rewards = [0.0] * num_agents
            episode_step = 0
            episode_actor_losses = []
            episode_critic_losses = []
            prev_rewards = np.zeros(num_agents, dtype=np.float32)
            print(f"\nEpisode {episode+1}/{num_episodes}")
            
            for step in range(max_steps_per_episode):
                # 构建全局动作列表
                actions_list = []                                   
                # 构建前一步全局动作
                prev_global_action = np.concatenate(prev_actions)
                #转换obs格式
                global_obs = obs_convert(global_obs_raw,expert,global_obs_dim)
                # 选择全局动作（一次性为所有智能体选择动作）
                if step == 0:  # 第一步重置隐藏状态
                    actions_list, global_action = agent.select_global_action(
                        global_obs, prev_global_action, deterministic=False, reset_hidden=True
                    )
                else:
                    actions_list, global_action = agent.select_global_action(
                        global_obs, prev_global_action, reward=prev_rewards,deterministic=False, reset_hidden=False
                    )
                
                # 转换动作格式并执行
                result = actions_convert(global_action,action_dim,global_obs_raw,expert)                
                actions_row =result['actions']
                 # 转换actions格式：从专家系统的NED坐标转换为环境所需的[纬度,经度]格式
                converted_actions = inverse_transform_actions(actions_row)
                actions_row = converted_actions
                # 环境交互
                next_global_obs_raw, _, done, info = env.step(actions_row)
                
                #计算奖励
                transformed_next_global_obs_raw = transform_state(next_global_obs_raw)
                transformed_global_obs_raw = transform_state(global_obs_raw)
                raw_rewards = calculate_rewards(transformed_global_obs_raw, transformed_next_global_obs_raw,expert)
                
                # 修正奖励的位置映射
                rewards = fix_rewards_mapping(raw_rewards, global_obs_raw, num_agents)
                prev_rewards = rewards
                #print("修正奖励：",rewards)
                # 转换格式
                next_global_obs = obs_convert(next_global_obs_raw,expert,global_obs_dim)
               
                # 处理完成标志
                if not isinstance(done, list):
                    done = [done] * num_agents
                
                # 确保奖励和完成标志的长度匹配智能体数量
                while len(rewards) < num_agents:
                    rewards.append(0.0)
                while len(done) < num_agents:
                    done.append(False)
                #print("原始奖励：",rewards)                
                # 处理奖励数据 - 保持向量形式以匹配网络期望的维度
                global_rewards = np.array(rewards[:num_agents], dtype=np.float32)
                #print("奖励：",global_rewards)
                # 如果智能体数量不足，用0补齐
                if len(global_rewards) < num_agents:
                    global_rewards = np.pad(global_rewards, (0, num_agents - len(global_rewards)), 'constant', constant_values=0.0)
                
                # 使用全局完成标志（任一智能体完成则认为全局完成）
                global_done = any(done[:num_agents])
                
                # 添加全局经验到缓冲区
                buffer.add(
                    global_obs=global_obs,
                    global_action=global_action,
                    reward=global_rewards,  # 传递向量形式的奖励
                    next_global_obs=next_global_obs,
                    done=global_done,
                    prev_global_action=prev_global_action
                )
                
                # 累计各智能体奖励（用于统计）
                for agent_id in range(num_agents):
                    reward = rewards[agent_id] if agent_id < len(rewards) else 0.0
                    episode_rewards[agent_id] += reward
                
                episode_step += 1
                total_steps += 1
                
                # 训练智能体（使用共享缓冲区的经验）
                if (len(buffer) >= start_training and 
                    total_steps % train_frequency == 0):
                    
                    # 从缓冲区采样批次
                    batch = buffer.sample(batch_size)
                                        
                    # 训练智能体
                    train_info = agent.train(batch)
                    
                    # 记录损失
                    episode_critic_losses.append(train_info['critic_loss'])
                    if train_info['actor_loss'] is not None:
                        episode_actor_losses.append(train_info['actor_loss'])
                    
                    # 记录Q值统计信息（每次训练时）
                    if 'q_value_stats' in train_info:
                        q_values_history.append(train_info['q_value_stats'])
                
                # 打印训练进度
                if step % 50 == 0:
                    avg_reward = np.mean([rewards[i] for i in range(min(len(rewards), num_agents))])
                    print(f"  Step {step}, Avg Reward: {avg_reward:.3f}, Buffer: {len(buffer)}")
                
                # 更新状态
                for agent_id in range(num_agents):
                    if agent_id < len(actions_list):
                        prev_actions[agent_id] = actions_list[agent_id].copy()
                
                global_obs_raw = next_global_obs_raw
                
                # 检查是否有智能体完成
                if any(done):
                    print(f"  Episode结束于step {step}")
                    break
            
            # Episode统计
            total_episode_reward = sum(episode_rewards)  # 所有智能体的总奖励
            all_episode_rewards.append(total_episode_reward)
            individual_episode_rewards.append(episode_rewards.copy())  # 记录各智能体单独奖励
            episode_lengths.append(episode_step)
            
            # 记录探索噪声（当前为固定值，如果使用动态调整可以在这里更新）
            exploration_noise_history.append(exploration_noise)
            
            # 记录学习率（当前为固定值，如果使用调度器可以在这里获取实际值）
            learning_rates_history.append(actor_lr)
            
            avg_actor_loss = np.mean(episode_actor_losses) if episode_actor_losses else None
            avg_critic_loss = np.mean(episode_critic_losses) if episode_critic_losses else None
            
            # 记录损失（支持None值）
            training_losses['actor'].append(avg_actor_loss)
            training_losses['critic'].append(avg_critic_loss)
            
            # 打印Episode总结
            recent_rewards = all_episode_rewards[-10:] if len(all_episode_rewards) >= 10 else all_episode_rewards
            avg_recent_reward = np.mean(recent_rewards)

            if (episode+1) % 10 == 0 or episode == num_episodes - 1:
                print(f"Episode {episode+1} 完成:")
                print(f"  所有智能体总奖励: {total_episode_reward:.2f}")
                print(f"  各智能体奖励: {[f'{r:.2f}' for r in episode_rewards]}")
                print(f"  步数: {episode_step}")
                print(f"  平均Actor损失: {avg_actor_loss:.4f}"if avg_actor_loss is not None else "  平均Actor损失: 暂无数据")
                print(f"  平均Critic损失: {avg_critic_loss:.4f}"if avg_critic_loss is not None else "  平均Critic损失: 暂无数据")
                print(f"  最近10轮平均奖励: {avg_recent_reward:.2f}")
                print(f"  缓冲区大小: {len(buffer)}")
                print(f"  总训练步数: {total_steps}")
            
            # 定期保存模型
            if (episode + 1) % save_frequency == 0:
                checkpoint_path = save_model_path + f"td3_checkpoint_episode_{episode+1}.pth"
                os.makedirs(os.path.dirname(checkpoint_path), exist_ok=True)
                agent.save(checkpoint_path)
                print(f"  模型已保存: {checkpoint_path}")
        
        # 训练完成，保存最终模型
        final_model_path = save_model_path + "final_td3_agent.pth"
        os.makedirs(os.path.dirname(final_model_path), exist_ok=True)
        agent.save(final_model_path)
        print(f"\n最终模型已保存: {final_model_path}")
        
        # 生成强化学习可视化图表
        print("\n=== 生成强化学习可视化图表 ===")
        try:
            # 主仪表板
            dashboard_path = plot_reinforcement_learning_curves(
                episode_rewards=all_episode_rewards,
                actor_losses=training_losses['actor'],
                critic_losses=training_losses['critic'],
                q_values_stats=q_values_history,
                episode_lengths=episode_lengths,
                individual_rewards=individual_episode_rewards,
                exploration_noise_history=exploration_noise_history,
                learning_rates_history=learning_rates_history,
                save_dir=save_model_path,
                window_size=10
            )
            
            # 各智能体奖励图表
            if individual_episode_rewards:
                agent_rewards_path = plot_individual_agent_rewards(
                    individual_rewards=individual_episode_rewards,
                    save_dir=save_model_path,
                    window_size=10
                )
            
            # Q值详细分析
            if q_values_history:
                q_analysis_path = plot_q_value_analysis(
                    q_values_stats=q_values_history,
                    save_dir=save_model_path
                )
            
            print("强化学习可视化图表生成完成!")
            
        except Exception as e:
            print(f"生成强化学习可视化图表时发生错误: {e}")
            import traceback
            traceback.print_exc()
        
        # 训练总结
        print("\n=== 训练总结 ===")
        print(f"总训练轮数: {num_episodes}")
        print(f"总训练步数: {total_steps}")
        print(f"平均奖励: {np.mean(all_episode_rewards):.2f}")
        print(f"最大奖励: {np.max(all_episode_rewards):.2f}")
        print(f"平均轮长: {np.mean(episode_lengths):.1f}")
        
        if training_losses['actor']:
            valid_actor_losses = [l for l in training_losses['actor'] if l is not None]
            if valid_actor_losses:
                print(f"平均Actor损失: {np.mean(valid_actor_losses):.4f}")
        if training_losses['critic']:
            valid_critic_losses = [l for l in training_losses['critic'] if l is not None]
            if valid_critic_losses:
                print(f"平均Critic损失: {np.mean(valid_critic_losses):.4f}")
        
        if q_values_history:
            print(f"Q值统计记录数: {len(q_values_history)}")
        
        return {
            'episode_rewards': all_episode_rewards,
            'individual_rewards': individual_episode_rewards,
            'episode_lengths': episode_lengths,
            'training_losses': training_losses,
            'q_values_history': q_values_history,
            'final_model_path': final_model_path
        }
    
    except KeyboardInterrupt:
        print("\n训练被用户中断")
        # 保存中断时的模型
        interrupt_model_path = save_model_path+"interrupted_td3_agent.pth"
        os.makedirs(os.path.dirname(interrupt_model_path), exist_ok=True)
        agent.save(interrupt_model_path)
        print(f"中断时模型已保存: {interrupt_model_path}")
    
    except Exception as e:
        print(f"\n训练过程中发生错误: {e}")
        # 保存错误时的模型
        error_model_path = save_model_path+"error_td3_agent.pth"
        os.makedirs(os.path.dirname(error_model_path), exist_ok=True)
        agent.save(error_model_path)
        print(f"错误时模型已保存: {error_model_path}")
        raise
    
    finally:
        # 清理环境
        try:
            env.close()
        except:
            pass

# 导入威胁评估便捷函数
from expert.evalthreat.Mutilair_to_Mutilair import (
    get_optimal_targets_from_state, 
    get_max_threats_from_state
)
from expert.evalthreat.SingleAir_to_MulitMissile import get_max_threat_missile
def calculate_situation_metrics(obs, expert):
    """计算态势评估指标"""
    metrics = {}
    
    try:
        # 处理状态以获取态势矩阵
        expert.attack_system.threat_model.process_state(obs)
        situation_matrix = expert.attack_system.threat_model.situation_matrix
        
        # 获取最优攻击目标和最大威胁敌方
        optimal_targets = get_optimal_targets_from_state(obs, expert.attack_system.threat_model)
        max_threat_enemies = get_max_threats_from_state(obs, expert.attack_system.threat_model)
        
        num_aircraft = len(obs['our_aircrafts'])
        
        # 1. 最优攻击目标态势值
        optimal_situation_values = []
        for i, target_idx in enumerate(optimal_targets):
            if (situation_matrix is not None and target_idx >= 0 
                and target_idx < situation_matrix.shape[1]):
                value = float(situation_matrix[i, target_idx])
            else:
                value = 0.0
            optimal_situation_values.append(value)
        
        # 2. 最大威胁敌方威胁值
        threat_values = []
        for i, threat_idx in enumerate(max_threat_enemies):
            if (situation_matrix is not None and threat_idx >= 0 
                and threat_idx < situation_matrix.shape[1]):
                value = float(1.0 - situation_matrix[i, threat_idx])
            else:
                value = 0.0
            threat_values.append(value)
        
        # 3. 导弹威胁值和锁定状态
        missile_threat_values = []
        missile_locked_status = []
        missiles = obs.get('missiles', [])
        
        for i, aircraft in enumerate(obs['our_aircrafts']):
            if missiles:
                locked_missiles = []
                for missile in missiles:
                    if missile.get('target') == i:
                        locked_missiles.append(missile)
                
                if locked_missiles:
                    # 进行单位转换以保持与expertsystem.py的一致性
                    # 将位置从千米转换为米，供威胁评估使用
                    converted_aircraft = convert_aircraft_units_to_meters(aircraft)
                    converted_missiles = convert_missiles_units_to_meters(locked_missiles)
                    threat_value, _ = get_max_threat_missile(converted_aircraft, converted_missiles)
                    missile_threat_values.append(float(threat_value))
                    missile_locked_status.append(True)
                else:
                    missile_threat_values.append(0.0)
                    missile_locked_status.append(False)
            else:
                missile_threat_values.append(0.0)
                missile_locked_status.append(False)
        
        metrics = {
            'optimal_situation_values': optimal_situation_values,
            'threat_values': threat_values,
            'missile_threat_values': missile_threat_values,
            'missile_locked_status': missile_locked_status
        }
        
    except Exception as e:
        logger.warning(f"计算态势指标失败: {e}")
        num_aircraft = len(obs['our_aircrafts'])
        metrics = {
            'optimal_situation_values': [0.0] * num_aircraft,
            'threat_values': [0.0] * num_aircraft,
            'missile_threat_values': [0.0] * num_aircraft,
            'missile_locked_status': [False] * num_aircraft
        }
    
    return metrics

def calculate_rewards(obs, next_obs,expert):
    """计算基于态势评估对比的奖励"""
    try:
        # 计算当前状态和下一状态的态势指标
        current_metrics = calculate_situation_metrics(obs,expert)
        next_metrics = calculate_situation_metrics(next_obs,expert)
        
        num_aircraft = len(obs['our_aircrafts'])
        rewards = []
        
        # 奖励权重配置
        OPTIMAL_SITUATION_WEIGHT = 0.6  # 最优攻击目标态势奖励权重
        THREAT_RESPONSE_WEIGHT = 0.4    # 威胁应对奖励权重
        MISSILE_EVASION_WEIGHT = 0.8    # 导弹规避奖励权重（被锁定时）
        SURVIVAL_BONUS_WEIGHT = 0.2     # 生存奖励权重（被锁定时）
        
        # 态势值阈值
        HIGH_SITUATION_THRESHOLD = 0.5
        
        for i in range(num_aircraft):
            # 获取当前和下一状态的指标
            curr_optimal_situation = current_metrics['optimal_situation_values'][i]
            next_optimal_situation = next_metrics['optimal_situation_values'][i]
            
            curr_threat_value = current_metrics['threat_values'][i]
            next_threat_value = next_metrics['threat_values'][i]
            
            curr_missile_threat = current_metrics['missile_threat_values'][i]
            next_missile_threat = next_metrics['missile_threat_values'][i]
            
            is_missile_locked = current_metrics['missile_locked_status'][i]
            
            # 计算各项奖励分量
            
            # 1. 最优攻击目标态势奖励
            situation_improvement = (next_optimal_situation - curr_optimal_situation) * 4
            high_situation_bonus = 0.2 if next_optimal_situation > HIGH_SITUATION_THRESHOLD else 0.0
            optimal_situation_reward = situation_improvement + high_situation_bonus
            
            # 2. 威胁应对奖励（威胁值降低）
            threat_reduction = (curr_threat_value - next_threat_value) * 1.5
            threat_response_reward = max(0.0, threat_reduction)  # 只奖励威胁降低
            
            # 3. 导弹威胁规避奖励
            missile_evasion_reward = (curr_missile_threat - next_missile_threat) * 10
            
            # 根据导弹锁定状态选择不同的奖励策略
            if is_missile_locked:
                # 被导弹锁定时：优先考虑导弹规避，忽略态势恶化的负面影响
                reward = (MISSILE_EVASION_WEIGHT * missile_evasion_reward + 
                            SURVIVAL_BONUS_WEIGHT * max(0.0, optimal_situation_reward))
                
                logger.info(f"友机{i}被导弹锁定: 导弹威胁{curr_missile_threat:.3f}->{next_missile_threat:.3f}, "
                            f"规避奖励={missile_evasion_reward:.3f}, 总奖励={reward:.3f}")
            else:
                # 正常状态：平衡攻击态势和防御应对
                reward = (OPTIMAL_SITUATION_WEIGHT * optimal_situation_reward + 
                            THREAT_RESPONSE_WEIGHT * threat_response_reward)
                
                logger.info(f"友机{i}正常状态: 态势{curr_optimal_situation:.3f}->{next_optimal_situation:.3f}, "
                            f"威胁{curr_threat_value:.3f}->{next_threat_value:.3f}, "
                            f"态势奖励={optimal_situation_reward:.3f}, 威胁奖励={threat_response_reward:.3f}, "
                            f"总奖励={reward:.3f}")
            
            rewards.append(float(reward))
        
        return rewards
        
    except Exception as e:
        logger.warning(f"计算奖励失败: {e}")
        # 返回默认奖励（0奖励）
        return [0.0] * len(obs['our_aircrafts'])

def convert_aircraft_units_to_meters(aircraft):
        """
        将飞机状态的位置单位从千米转换为米
        
        参数:
            aircraft: 飞机状态字典，位置单位为千米
        
        返回:
            转换后的飞机状态字典，位置单位为米
        """
        converted_aircraft = aircraft.copy()
        if 'position' in converted_aircraft:
            # 将位置从千米转换为米
            converted_aircraft['position'] = [coord * 1000 for coord in converted_aircraft['position']]
        return converted_aircraft
    
def convert_missiles_units_to_meters(missiles):
    """
    将导弹列表的位置单位从千米转换为米
    
    参数:
        missiles: 导弹列表，位置单位为千米
    
    返回:
        转换后的导弹列表，位置单位为米
    """
    converted_missiles = []
    for missile in missiles:
        converted_missile = missile.copy()
        if 'position' in converted_missile:
            # 将位置从千米转换为米
            converted_missile['position'] = [coord * 1000 for coord in converted_missile['position']]
        converted_missiles.append(converted_missile)
    return converted_missiles

def fix_rewards_mapping(raw_rewards, global_obs_raw, num_agents):
    """
    修正奖励数组的位置映射
    
    Args:
        raw_rewards: 原始奖励数组
        global_obs_raw: 原始全局观察状态
        num_agents: 智能体总数
    
    Returns:
        修正后的奖励数组，长度为num_agents，按固定位置排列
    """
    # 建立原始索引到飞机名称的映射
    original_blue_index_to_name = {}
    our_aircrafts = global_obs_raw.get('our_aircrafts', [])
    for idx, aircraft in enumerate(our_aircrafts):
        name = aircraft.get('name', '')
        if name:
            original_blue_index_to_name[idx] = name
    
    # 创建目标奖励数组
    target_rewards = [0.0] * num_agents
    
    # 根据飞机名称映射到正确位置
    for original_idx, reward in enumerate(raw_rewards):
        if original_idx in original_blue_index_to_name:
            aircraft_name = original_blue_index_to_name[original_idx]
            # 从飞机名称解析目标位置 (例如: blue_1 -> 0, blue_2 -> 1)
            if aircraft_name.startswith('blue_'):
                try:
                    target_idx = int(aircraft_name.split('_')[1]) - 1
                    if 0 <= target_idx < num_agents:
                        target_rewards[target_idx] = reward
                except (ValueError, IndexError):
                    pass
    
    return np.array(target_rewards) 

def main():
    """
    主函数：完整的工作流程
    """
    print("新架构TD3算法 - 强化学习训练")
    print("=" * 50)
    
    # 配置是否运行监督学习预训练    
    run_pretraining = True # 设置为False跳过预训练，直接进行强化学习
    run_reinfoecement_learning = False  # 设置为False跳过强化学习训练
    pretrained_actor_path = "models/pretrained_models/2025-09-14 19-05-57/pretrained_global_actor_final.pth"
    
    if run_pretraining:
        # 第一阶段：监督学习预训练
        print("第一阶段：监督学习预训练")
        pretrained_actor_path = supervised_pretraining(
        num_agents=3,  # 智能体数量
        global_obs_dim=128,  # 多智能体观测维度 
        action_dim=4,  # 更新为4维动作
        num_episodes=1000,
        learning_rate=1e-4,
        batch_size=64,
        embedding_hidden_size=128,
        embedding_output_size=64,
        rnn_type='LSTM',
        rnn_hidden_size=256,
        sequence_length=32,
        actor_mlp_hidden_sizes=[256, 256],
        critic_mlp_hidden_sizes=[256, 256],
        binary_action=True,
        max_action=1.0,        
        save_frequency=200,  # 每隔多少episode保存一次模型
        expert_data_path="global_dataset/",
        save_path="models/pretrained_models/"+datetime.now().strftime("%Y-%m-%d %H-%M-%S")+"/",
        use_data_preprocessing=True,  # 是否使用数据预处理
        normalization_method='standardization',  # 数据预处理方法
        # 学习率调度器配置
        use_lr_scheduler=True,  # 启用学习率调度器
        scheduler_type='step',  # 使用StepLR调度器
        scheduler_params={'step_size': 300, 'gamma': 0.5},  # 每300个epoch学习率减半
        # 可视化配置
        enable_visualization=True,  # 启用训练可视化
        load_all_pkl_data=True,  # 加载所有.pkl文件
        )
    else:
        # 使用现有的预训练权重
        if os.path.exists(pretrained_actor_path):
            print(f"使用现有预训练权重: {pretrained_actor_path}")
        else:
            print("未找到预训练权重，将从随机初始化开始")
            pretrained_actor_path = None
    
    # 第二阶段：多智能体强化学习训练
    if run_reinfoecement_learning:
        print("\n第二阶段:多智能体强化学习训练")
        reinforcement_learning(
        pretrained_actor_path=pretrained_actor_path,        
        num_agents=3,  # 智能体数量
        global_obs_dim=128,  # 多智能体总体观测维度
        action_dim=4,
        embedding_hidden_size=128,
        embedding_output_size=64,
        rnn_hidden_size=256,
        exploration_noise=0.1,
        actor_lr=1e-5,
        critic_lr=1e-5,
        policy_delay=2,
        target_noise=0.2,
        target_noise_clip=0.5,
        gamma=0.99,
        tau=0.005,
        service_address="tcp://127.0.0.1:60004",
        scenario_paths=["D:/Code/luoyang2025/arksim_project/smart_air_arksim/2v2_six_dof.txt"],
        num_episodes=10,
        max_steps_per_episode=10,
        batch_size=64,
        buffer_capacity=100000,
        start_training=20,  # 开始训练的最小经验数
        train_frequency=10,  # 每隔多少步训练一次
        save_frequency=10,  # 每隔多少episode保存一次模型
        save_model_path="models/trained_models/"+datetime.now().strftime("%Y-%m-%d %H-%M-%S")+"/",
        )
  
    
    print("\n=== 完整流程结束 ===")
    print("工作流程总结：")
    print("1. [可选] 使用监督数据预训练Actor网络")
    print("2. 在强化学习中加载预训练权重")
    print("3. 将Actor编码器权重复制到Critic网络")
    print("4. 进行TD3强化学习训练，使用经验回放")
    print("5. 定期保存模型检查点")

if __name__ == "__main__":
    main()
