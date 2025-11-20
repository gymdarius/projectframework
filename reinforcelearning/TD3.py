"""
TD3算法实现
Twin Delayed Deep Deterministic Policy Gradient
重构版本:支持Actor监督学习预训练和权重迁移
移除冗余共享编码器架构，简化代码结构
"""
import torch
import torch.nn.functional as F
import copy

from model import GlobalTD3Networks
from utils import soft_update_from_to, to_tensor, to_numpy, get_device


class GlobalActorSupervisedPretrainer:
    """
    全局Actor监督学习预训练器 - 集中式控制
    用于使用监督数据预训练完整的全局Actor网络
    """
    def __init__(
        self,
        networks,
        learning_rate=1e-5,
        device=None,
        use_lr_scheduler=False,
        scheduler_type='step',
        scheduler_params=None,
    ):
        self.networks = networks
        self.device = device or get_device()
        self.use_lr_scheduler = use_lr_scheduler
        
        # 创建监督学习优化器（只优化Actor网络）
        self.optimizer = torch.optim.Adam(
            self.networks.actor.parameters(),
            lr=learning_rate
        )
        
        # 创建学习率调度器（如果启用）
        self.scheduler = None
        if use_lr_scheduler:
            self._setup_scheduler(scheduler_type, scheduler_params or {})
    
    def _setup_scheduler(self, scheduler_type, scheduler_params):
        """
        设置学习率调度器
        
        Args:
            scheduler_type: 调度器类型 ('step', 'plateau', 'cosine')
            scheduler_params: 调度器参数字典
        """
        if scheduler_type == 'step':
            # StepLR: 每隔step_size个epoch降低学习率
            step_size = scheduler_params.get('step_size', 100)
            gamma = scheduler_params.get('gamma', 0.5)
            self.scheduler = torch.optim.lr_scheduler.StepLR(
                self.optimizer, step_size=step_size, gamma=gamma
            )
            print(f"使用StepLR调度器: step_size={step_size}, gamma={gamma}")
            
        elif scheduler_type == 'plateau':
            # ReduceLROnPlateau: 当损失停止改善时降低学习率
            factor = scheduler_params.get('factor', 0.5)
            patience = scheduler_params.get('patience', 10)
            threshold = scheduler_params.get('threshold', 1e-4)
            self.scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
                self.optimizer, mode='min', factor=factor, patience=patience, threshold=threshold
            )
            print(f"使用ReduceLROnPlateau调度器: factor={factor}, patience={patience}, threshold={threshold}")
            
        elif scheduler_type == 'cosine':
            # CosineAnnealingLR: 余弦退火调度器
            T_max = scheduler_params.get('T_max', 200)
            eta_min = scheduler_params.get('eta_min', 1e-7)
            self.scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
                self.optimizer, T_max=T_max, eta_min=eta_min
            )
            print(f"使用CosineAnnealingLR调度器: T_max={T_max}, eta_min={eta_min}")
            
        else:
            raise ValueError(f"不支持的调度器类型: {scheduler_type}")
    
    def step_scheduler(self, loss=None):
        """
        更新学习率调度器
        
        Args:
            loss: 当前损失值（用于ReduceLROnPlateau）
        """
        if self.scheduler is not None:
            if isinstance(self.scheduler, torch.optim.lr_scheduler.ReduceLROnPlateau):
                if loss is not None:
                    self.scheduler.step(loss)
            else:
                self.scheduler.step()
    
    def get_current_lr(self):
        """获取当前学习率"""
        return self.optimizer.param_groups[0]['lr']
    
    def train_step(self, global_obs_batch, global_action_batch, prev_global_action_batch=None, reward_batch=None):
        """
        监督学习训练步骤
        :param global_obs_batch: 全局观测批次 (batch_size, global_obs_dim)
        :param global_action_batch: 全局目标动作批次 (batch_size, global_action_dim)
        :param prev_global_action_batch: 上次全局动作批次 (batch_size, global_action_dim)
        :param reward_batch: 奖励批次 (batch_size, reward_dim)
        :return: 损失值
        """
        global_obs_batch = to_tensor(global_obs_batch)
        global_action_batch = to_tensor(global_action_batch)
        
        batch_size = global_obs_batch.shape[0]
        
        # 准备输入
        if prev_global_action_batch is None:
            prev_global_action_batch = torch.zeros(batch_size, self.networks.global_action_dim, device=self.device)
        else:
            prev_global_action_batch = to_tensor(prev_global_action_batch)
        
        if reward_batch is None:
            reward_batch = torch.zeros(batch_size, self.networks.reward_dim, device=self.device)
        else:
            reward_batch = to_tensor(reward_batch)
        
        # Actor前向传播 - 监督学习时直接使用sigmoid输出
        embed1, embed2, embed3, embed4 = self.networks.actor.forward_embeddings(global_obs_batch, prev_global_action_batch, reward_batch)
        rnn_output, _ = self.networks.actor.forward_rnn(embed2, embed3, embed4, None)
        mlp_input = torch.cat([embed1, rnn_output], dim=-1)
        
        if self.networks.binary_action:
            # 对于二进制动作，在监督学习中直接使用sigmoid输出，不通过STE
            predicted_global_actions = self.networks.actor.mlp(mlp_input)  # sigmoid输出
            loss = F.binary_cross_entropy(predicted_global_actions, global_action_batch)
        else:
            # 连续动作：正常前向传播
            predicted_global_actions, _ = self.networks.actor(global_obs_batch, prev_global_action_batch, reward_batch, None, deterministic=True)
            loss = F.mse_loss(predicted_global_actions, global_action_batch)
        
        # 反向传播
        self.optimizer.zero_grad()
        loss.backward()
        self.optimizer.step()
        
        return loss.item()
    
    def evaluate(self, global_obs_batch, global_action_batch, prev_global_action_batch=None, reward_batch=None):
        """
        评估监督学习性能
        """
        with torch.no_grad():
            global_obs_batch = to_tensor(global_obs_batch)
            global_action_batch = to_tensor(global_action_batch)
            
            batch_size = global_obs_batch.shape[0]
            
            # 准备输入
            if prev_global_action_batch is None:
                prev_global_action_batch = torch.zeros(batch_size, self.networks.global_action_dim, device=self.device)
            else:
                prev_global_action_batch = to_tensor(prev_global_action_batch)
            
            if reward_batch is None:
                reward_batch = torch.zeros(batch_size, self.networks.reward_dim, device=self.device)
            else:
                reward_batch = to_tensor(reward_batch)
            
            # Actor前向传播 - 评估时也直接使用sigmoid输出
            embed1, embed2, embed3, embed4 = self.networks.actor.forward_embeddings(global_obs_batch, prev_global_action_batch, reward_batch)
            rnn_output, _ = self.networks.actor.forward_rnn(embed2, embed3, embed4, None)
            mlp_input = torch.cat([embed1, rnn_output], dim=-1)
            
            if self.networks.binary_action:
                # 对于二进制动作，直接使用sigmoid输出
                predicted_global_actions = self.networks.actor.mlp(mlp_input)  # sigmoid输出
                loss = F.binary_cross_entropy(predicted_global_actions, global_action_batch)
                # 计算准确率
                accuracy = ((predicted_global_actions > 0.5) == (global_action_batch > 0.5)).float().mean()
                return loss.item(), accuracy.item()
            else:
                # 连续动作：正常前向传播
                predicted_global_actions, _ = self.networks.actor(global_obs_batch, prev_global_action_batch, reward_batch, None, deterministic=True)
                loss = F.mse_loss(predicted_global_actions, global_action_batch)
                return loss.item()


class GlobalTD3Agent:
    """
    全局TD3智能体 - 集中式控制
    支持Actor预训练权重加载和独立网络训练
    """
    def __init__(
        self,
        global_obs_dim,  # 全局观测维度
        global_action_dim,  # 全局动作维度
        num_agents,  # 智能体数量
        action_dim_per_agent,  # 每个智能体的动作维度
        max_action=1.0,
        # 网络参数
        actor_hidden_sizes=[256, 256],
        critic_hidden_sizes=[256, 256],
        # 复杂网络参数
        reward_dim=1,
        embedding_hidden_size=128,
        embedding_output_size=64,
        rnn_type='LSTM',
        rnn_hidden_size=256,
        sequence_length=32,
        binary_action=True,
        # TD3参数
        exploration_noise=0.1,
        target_noise=0.2,
        target_noise_clip=0.5,
        policy_delay=2,
        # 训练参数
        actor_lr=3e-4,
        critic_lr=3e-4,
        gamma=0.99,
        tau=0.005,
        device=None,
    ):
        self.global_obs_dim = global_obs_dim
        self.global_action_dim = global_action_dim
        self.num_agents = num_agents
        self.action_dim_per_agent = action_dim_per_agent
        self.reward_dim = reward_dim
        self.max_action = max_action
        self.binary_action = binary_action
        
        # TD3参数
        self.exploration_noise = exploration_noise
        self.target_noise = target_noise
        self.target_noise_clip = target_noise_clip
        self.policy_delay = policy_delay
        
        # 训练参数
        self.gamma = gamma
        self.tau = tau
        self.device = device or get_device()
        
        # 创建全局复杂网络
        self.networks = GlobalTD3Networks(
            global_obs_dim=global_obs_dim,
            global_action_dim=global_action_dim,
            num_agents=num_agents,
            action_dim_per_agent=action_dim_per_agent,
            reward_dim=reward_dim,
            embedding_hidden_size=embedding_hidden_size,
            embedding_output_size=embedding_output_size,
            rnn_type=rnn_type,
            rnn_hidden_size=rnn_hidden_size,
            sequence_length=sequence_length,
            actor_mlp_hidden_sizes=actor_hidden_sizes,
            critic_mlp_hidden_sizes=critic_hidden_sizes,
            binary_action=binary_action,
            max_action=max_action,
        ).to(self.device)
        
        # 创建目标网络
        self.target_networks = copy.deepcopy(self.networks).to(self.device)
        
        # 创建优化器
        self.actor_optimizer = torch.optim.Adam(
            self.networks.actor.parameters(), lr=actor_lr
        )
        
        critic_params = list(self.networks.critic1.parameters()) + list(self.networks.critic2.parameters())
        self.critic_optimizer = torch.optim.Adam(critic_params, lr=critic_lr)
        
        # 训练计数器
        self.total_it = 0
        
        # RNN隐藏状态管理
        self.hidden_states = None
        self.target_hidden_states = None
    
    def select_global_action(self, global_obs, prev_global_action=None, reward=None, deterministic=False, reset_hidden=False):
        """
        选择全局动作并拆分为各个智能体的动作
        """
        global_obs = to_tensor(global_obs).unsqueeze(0) if len(global_obs.shape) == 1 else to_tensor(global_obs)
        batch_size = global_obs.shape[0]
        
        # 初始化或重置隐藏状态
        if self.hidden_states is None or reset_hidden:
            self.hidden_states = self.networks.init_hidden_states(batch_size)
        
        with torch.no_grad():
            # 准备复杂网络的输入
            if prev_global_action is None:
                prev_global_action = torch.zeros(batch_size, self.global_action_dim, device=self.device)
            else:
                prev_global_action = to_tensor(prev_global_action).unsqueeze(0) if len(prev_global_action.shape) == 1 else to_tensor(prev_global_action)
            
            if reward is None:
                reward = torch.zeros(batch_size, self.reward_dim, device=self.device)
            else:
                reward = to_tensor(reward).unsqueeze(0) if len(reward.shape) == 1 else to_tensor(reward)
            
            # 获取actor隐藏状态
            actor_hidden = None if self.hidden_states is None else self.hidden_states['actor']
            global_action, new_hidden = self.networks.get_global_action(
                global_obs, prev_global_action, reward, actor_hidden, deterministic
            )
            
            # 更新隐藏状态
            if self.hidden_states is not None:
                self.hidden_states['actor'] = new_hidden
            
            # 添加探索噪声
            if not deterministic:
                if self.binary_action:
                    # 二进制动作：添加概率性噪声
                    noise = torch.randn_like(global_action) * self.exploration_noise
                    action_prob = torch.sigmoid(torch.logit(global_action.clamp(1e-6, 1-1e-6)) + noise)
                    global_action = (action_prob > 0.5).float()
                else:
                    # 连续动作：添加高斯噪声
                    noise = torch.randn_like(global_action) * self.exploration_noise
                    global_action = (global_action + noise).clamp(-self.max_action, self.max_action)
        
        # 拆分全局动作为各个智能体的动作
        actions_list = self.networks.split_global_action(global_action)
        actions_numpy = [to_numpy(action.squeeze(0)) for action in actions_list]
        
        return actions_numpy, to_numpy(global_action.squeeze(0))
    
    def train(self, batch):
        """
        训练网络
        """
        self.total_it += 1
        
        # 解析批次数据
        global_obs = batch['global_observations']
        global_actions = batch['global_actions']
        rewards = batch['rewards']
        next_global_obs = batch['next_global_observations']
        dones = batch['dones']
        prev_global_actions = batch.get('prev_global_actions', None)
        
        # 训练Critic网络
        critic_loss = self._update_critic(global_obs, global_actions, rewards, next_global_obs, dones, prev_global_actions)
        
        # 计算当前Q值统计（用于可视化）
        with torch.no_grad():
            batch_size = global_obs.shape[0]
            if prev_global_actions is None:
                prev_global_actions = torch.zeros(batch_size, self.global_action_dim, device=self.device)
            (current_q1, current_q2), _ = self.networks.get_q_values(
                global_obs, global_actions, prev_global_actions, rewards, None
            )
            q_value_stats = {
                'q1_mean': current_q1.mean().item(),
                'q2_mean': current_q2.mean().item(),
                'q1_std': current_q1.std().item(),
                'q2_std': current_q2.std().item(),
                'q_min': torch.min(current_q1, current_q2).mean().item(),
                'q_max': torch.max(current_q1, current_q2).mean().item()
            }

        # 延迟更新Actor网络
        actor_loss = None
        if self.total_it % self.policy_delay == 0:
            actor_loss = self._update_actor(global_obs, prev_global_actions, rewards)
            
            # 软更新目标网络
            soft_update_from_to(self.networks.actor, self.target_networks.actor, self.tau)
            soft_update_from_to(self.networks.critic1, self.target_networks.critic1, self.tau)
            soft_update_from_to(self.networks.critic2, self.target_networks.critic2, self.tau)
        
        return {
            'critic_loss': critic_loss,
            'actor_loss': actor_loss,
            'q_value_stats': q_value_stats,
            'total_it': self.total_it
        }

    def get_q_values_for_visualization(self, global_obs, global_actions, prev_global_actions=None, rewards=None):
        """
        获取Q值用于可视化（不更新隐藏状态）
        """
        with torch.no_grad():
            batch_size = global_obs.shape[0] if len(global_obs.shape) > 1 else 1
            
            # 确保输入是tensor并有正确的形状
            global_obs = to_tensor(global_obs)
            if len(global_obs.shape) == 1:
                global_obs = global_obs.unsqueeze(0)
                
            global_actions = to_tensor(global_actions)
            if len(global_actions.shape) == 1:
                global_actions = global_actions.unsqueeze(0)
            
            # 准备输入
            if prev_global_actions is None:
                prev_global_actions = torch.zeros(batch_size, self.global_action_dim, device=self.device)
            else:
                prev_global_actions = to_tensor(prev_global_actions)
                if len(prev_global_actions.shape) == 1:
                    prev_global_actions = prev_global_actions.unsqueeze(0)
            
            if rewards is None:
                rewards = torch.zeros(batch_size, self.reward_dim, device=self.device)
            else:
                rewards = to_tensor(rewards)
                if len(rewards.shape) == 1:
                    rewards = rewards.unsqueeze(0)
            
            # 获取Q值
            (q1, q2), _ = self.networks.get_q_values(
                global_obs, global_actions, prev_global_actions, rewards, None
            )
            
            return {
                'q1': q1.cpu().numpy(),
                'q2': q2.cpu().numpy(),
                'q_mean': ((q1 + q2) / 2).cpu().numpy()
            }    

    def _update_critic(self, global_obs, global_actions, rewards, next_global_obs, dones, prev_global_actions=None):
        """
        更新Critic网络
        """
        batch_size = global_obs.shape[0]
        
        with torch.no_grad():
            # 准备复杂网络的输入
            if prev_global_actions is None:
                prev_global_actions = torch.zeros(batch_size, self.global_action_dim, device=self.device)
            
            # 计算目标动作
            next_global_actions, _ = self.target_networks.get_global_action(
                next_global_obs, global_actions, rewards, None, deterministic=True
            )
            
            # 添加目标噪声
            if self.binary_action:
                # 二进制动作：添加概率性噪声
                noise = torch.randn_like(next_global_actions) * self.target_noise
                action_prob = torch.sigmoid(torch.logit(next_global_actions.clamp(1e-6, 1-1e-6)) + noise)
                next_global_actions = (action_prob > 0.5).float()
            else:
                # 连续动作：添加高斯噪声
                noise = (torch.randn_like(next_global_actions) * self.target_noise).clamp(
                    -self.target_noise_clip, self.target_noise_clip
                )
                next_global_actions = (next_global_actions + noise).clamp(-self.max_action, self.max_action)
            
            # 计算目标Q值
            (target_q1, target_q2), _ = self.target_networks.get_q_values(
                next_global_obs, next_global_actions, global_actions, rewards, None
            )
            
            target_q = torch.min(target_q1, target_q2)
            # 使用reward的平均值作为标量reward用于Q值计算
            scalar_rewards = rewards.mean(dim=1, keepdim=True)
            target_q = scalar_rewards + (1 - dones) * self.gamma * target_q
        
        # 计算当前Q值
        if prev_global_actions is None:
            prev_global_actions = torch.zeros(batch_size, self.global_action_dim, device=self.device)
        (current_q1, current_q2), _ = self.networks.get_q_values(
            global_obs, global_actions, prev_global_actions, rewards, None
        )
        
        # 计算Critic损失
        critic_loss = F.mse_loss(current_q1, target_q) + F.mse_loss(current_q2, target_q)
        
        # 更新Critic网络
        self.critic_optimizer.zero_grad()
        critic_loss.backward()
        self.critic_optimizer.step()
        
        return critic_loss.item()
    
    def _update_actor(self, global_obs, prev_global_actions=None, rewards=None):
        """
        更新Actor网络
        """
        batch_size = global_obs.shape[0]
        
        # 准备复杂网络的输入
        if prev_global_actions is None:
            prev_global_actions = torch.zeros(batch_size, self.global_action_dim, device=self.device)
        if rewards is None:
            rewards = torch.zeros(batch_size, self.reward_dim, device=self.device)
        
        # 计算Actor损失
        global_actions, _ = self.networks.get_global_action(global_obs, prev_global_actions, rewards, None, deterministic=True)
        (q1, _), _ = self.networks.get_q_values(global_obs, global_actions, prev_global_actions, rewards, None)
        
        actor_loss = -q1.mean()
        
        # 更新Actor网络
        self.actor_optimizer.zero_grad()
        actor_loss.backward()
        self.actor_optimizer.step()
        
        return actor_loss.item()
    
    def load_pretrained_actor(self, filepath):
        """
        加载预训练的Actor权重
        """
        self.networks.load_pretrained_actor(filepath)
        # 同步目标网络
        self.target_networks.load_pretrained_actor(filepath)
    
    def load_actor_weights_to_critic(self):
        """
        将Actor的编码器权重复制到Critic网络
        """
        self.networks.load_actor_weights_to_critic()
        # 同步目标网络
        self.target_networks.load_actor_weights_to_critic()
    
    def save(self, filepath):
        """
        保存模型，同时导出ONNX格式
        """
        # 保存PyTorch格式
        torch.save({
            'networks': self.networks.state_dict(),
            'target_networks': self.target_networks.state_dict(),
            'actor_optimizer': self.actor_optimizer.state_dict(),
            'critic_optimizer': self.critic_optimizer.state_dict(),
            'total_it': self.total_it,
        }, filepath)
        print(f"已保存TD3模型检查点: {filepath}")
        
        # 导入ONNX导出函数
        try:
            from utils import export_actor_to_onnx, export_critic_to_onnx, get_onnx_filepath
        except ImportError:
            try:
                from .utils import export_actor_to_onnx, export_critic_to_onnx, get_onnx_filepath
            except ImportError:
                print("无法导入ONNX导出函数，跳过ONNX导出")
                return
        
        # 导出Actor ONNX格式
        actor_onnx_filepath = get_onnx_filepath(filepath.replace('.pth', '_actor.pth'))
        try:
            success = export_actor_to_onnx(
                actor_model=self.networks.actor,
                filepath=actor_onnx_filepath,
                global_obs_dim=self.global_obs_dim,
                global_action_dim=self.global_action_dim,
                reward_dim=self.reward_dim
            )
            if success:
                print(f"已保存Actor ONNX模型: {actor_onnx_filepath}")
        except Exception as e:
            print(f"Actor ONNX导出时发生错误: {str(e)}")
        
        # 导出Critic1 ONNX格式
        critic1_onnx_filepath = get_onnx_filepath(filepath.replace('.pth', '_critic1.pth'))
        try:
            success = export_critic_to_onnx(
                critic_model=self.networks.critic1,
                filepath=critic1_onnx_filepath,
                global_obs_dim=self.global_obs_dim,
                global_action_dim=self.global_action_dim,
                reward_dim=self.reward_dim
            )
            if success:
                print(f"已保存Critic1 ONNX模型: {critic1_onnx_filepath}")
        except Exception as e:
            print(f"Critic1 ONNX导出时发生错误: {str(e)}")
        
        # 导出Critic2 ONNX格式
        critic2_onnx_filepath = get_onnx_filepath(filepath.replace('.pth', '_critic2.pth'))
        try:
            success = export_critic_to_onnx(
                critic_model=self.networks.critic2,
                filepath=critic2_onnx_filepath,
                global_obs_dim=self.global_obs_dim,
                global_action_dim=self.global_action_dim,
                reward_dim=self.reward_dim
            )
            if success:
                print(f"已保存Critic2 ONNX模型: {critic2_onnx_filepath}")
        except Exception as e:
            print(f"Critic2 ONNX导出时发生错误: {str(e)}")
    
    def load(self, filepath):
        """
        加载模型
        """
        checkpoint = torch.load(filepath, map_location=self.device)
        self.networks.load_state_dict(checkpoint['networks'])
        self.target_networks.load_state_dict(checkpoint['target_networks'])
        self.actor_optimizer.load_state_dict(checkpoint['actor_optimizer'])
        self.critic_optimizer.load_state_dict(checkpoint['critic_optimizer'])
        self.total_it = checkpoint['total_it']
    
    def set_train_mode(self):
        """
        设置为训练模式
        """
        self.networks.train()
        self.target_networks.train()
    
    def set_eval_mode(self):
        """
        设置为评估模式
        """
        self.networks.eval()
        self.target_networks.eval()


def create_global_actor_pretrainer(
        global_obs_dim, 
        global_action_dim, 
        num_agents, 
        action_dim_per_agent, 
        reward_dim,  # 显式接收 reward_dim 参数
        embedding_hidden_size,
        embedding_output_size,
        rnn_type,
        rnn_hidden_size,
        sequence_length,
        actor_mlp_hidden_sizes,
        critic_mlp_hidden_sizes,
        binary_action,
        max_action,
        learning_rate,
        use_lr_scheduler=False,
        scheduler_type='step',
        scheduler_params=None,
        **kwargs):
    """
    创建全局Actor预训练器的便捷函数
    """
    # 创建全局网络
    networks = GlobalTD3Networks(
        global_obs_dim=global_obs_dim,
        global_action_dim=global_action_dim,
        num_agents=num_agents,
        action_dim_per_agent=action_dim_per_agent,
        reward_dim=reward_dim,  # 使用传入的 reward_dim 参数
        embedding_hidden_size=embedding_hidden_size,
        embedding_output_size=embedding_output_size,
        rnn_type=rnn_type,
        rnn_hidden_size=rnn_hidden_size,
        sequence_length=sequence_length,
        actor_mlp_hidden_sizes=actor_mlp_hidden_sizes,
        critic_mlp_hidden_sizes=critic_mlp_hidden_sizes,
        binary_action=binary_action,
        max_action=max_action,
        **kwargs
    )
    
    # 创建全局预训练器
    pretrainer = GlobalActorSupervisedPretrainer(
        networks=networks,
        learning_rate=learning_rate,
        use_lr_scheduler=use_lr_scheduler,
        scheduler_type=scheduler_type,
        scheduler_params=scheduler_params
    )
    
    return pretrainer, networks
