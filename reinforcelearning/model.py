"""
模型定义模块
重构后的TD3算法网络结构
支持Actor监督学习预训练和权重迁移到Critic
简化架构，移除冗余共享编码器机制
"""
import torch
import torch.nn as nn
import torch.nn.functional as F
import numpy as np
try:
    from .utils import fanin_init, identity, get_device
except ImportError:
    from utils import fanin_init, identity, get_device


class Mlp(nn.Module):
    """
    多层感知机基础类
    """
    def __init__(
        self,
        hidden_sizes,
        output_size,
        input_size,
        init_w=3e-3,
        hidden_activation=F.relu,
        output_activation=identity,
        b_init_value=0.1,
        layer_norm=False,
    ):
        super().__init__()
        
        self.input_size = input_size
        self.output_size = output_size
        self.hidden_sizes = hidden_sizes
        self.hidden_activation = hidden_activation
        self.output_activation = output_activation
        self.layer_norm = layer_norm
        
        # 构建网络层
        self.fcs = []
        self.layer_norms = []
        in_size = input_size

        for i, next_size in enumerate(hidden_sizes):
            fc = nn.Linear(in_size, next_size)
            in_size = next_size
            fanin_init(fc.weight)
            fc.bias.data.fill_(b_init_value)
            self.__setattr__(f"fc{i}", fc)
            self.fcs.append(fc)

            if self.layer_norm:
                ln = nn.LayerNorm(next_size)
                self.__setattr__(f"layer_norm{i}", ln)
                self.layer_norms.append(ln)

        self.last_fc = nn.Linear(in_size, output_size)
        self.last_fc.weight.data.uniform_(-init_w, init_w)
        self.last_fc.bias.data.uniform_(-init_w, init_w)

    def forward(self, input_tensor, return_preactivations=False):
        h = input_tensor
        for i, fc in enumerate(self.fcs):
            h = fc(h)
            if self.layer_norm and i < len(self.fcs) - 1:
                h = self.layer_norms[i](h)
            h = self.hidden_activation(h)
        
        preactivation = self.last_fc(h)
        output = self.output_activation(preactivation)
        
        if return_preactivations:
            return output, preactivation
        else:
            return output


class FlattenMlp(Mlp):
    """
    扁平化多层感知机
    如果有多个输入，沿最后一个维度连接
    """
    def forward(self, *inputs, **kwargs):
        flat_inputs = torch.cat(inputs, dim=-1)
        return super().forward(flat_inputs, **kwargs)


class EmbeddingLayer(nn.Module):
    """
    嵌入层，包含一个隐藏层
    """
    def __init__(self, input_size, hidden_size=128, output_size=64):
        super().__init__()
        self.input_size = input_size
        self.hidden_size = hidden_size
        self.output_size = output_size
        
        self.fc1 = nn.Linear(input_size, hidden_size)
        self.fc2 = nn.Linear(hidden_size, output_size)
        
        # 初始化权重
        fanin_init(self.fc1.weight)
        fanin_init(self.fc2.weight)
        
    def forward(self, x):
        h = F.relu(self.fc1(x))
        return self.fc2(h)


class ComplexBaseNetwork(nn.Module):
    """
    复杂基础网络，包含4个嵌入层和RNN层
    """
    def __init__(
        self,
        obs_dim,
        action_dim,
        reward_dim=1,
        embedding_hidden_size=128,
        embedding_output_size=64,
        rnn_type='LSTM',  # 'LSTM' or 'GRU'
        rnn_hidden_size=256,
        sequence_length=32,
        mlp_hidden_sizes=[256, 256],
    ):
        super().__init__()
        
        self.obs_dim = obs_dim
        self.action_dim = action_dim
        self.reward_dim = reward_dim
        self.embedding_output_size = embedding_output_size
        self.rnn_type = rnn_type
        self.rnn_hidden_size = rnn_hidden_size
        self.sequence_length = sequence_length
        self.mlp_hidden_sizes = mlp_hidden_sizes
        
        # 4个独立嵌入层
        self.embedder1 = EmbeddingLayer(obs_dim, embedding_hidden_size, embedding_output_size)  # 观测A
        self.embedder2 = EmbeddingLayer(obs_dim, embedding_hidden_size, embedding_output_size)  # 观测B
        self.embedder3 = EmbeddingLayer(action_dim, embedding_hidden_size, embedding_output_size)  # 上次动作
        self.embedder4 = EmbeddingLayer(reward_dim, embedding_hidden_size, embedding_output_size)  # 奖励
        
        # RNN层
        rnn_input_size = embedding_output_size * 3  # embedder2, 3, 4的输出
        if rnn_type == 'LSTM':
            self.rnn = nn.LSTM(rnn_input_size, rnn_hidden_size, batch_first=True)
        elif rnn_type == 'GRU':
            self.rnn = nn.GRU(rnn_input_size, rnn_hidden_size, batch_first=True)
        else:
            raise ValueError(f"Unsupported RNN type: {rnn_type}")
        
        # MLP输入维度：embedder1输出 + RNN输出
        self.mlp_input_size = embedding_output_size + rnn_hidden_size
        
    def forward_embeddings(self, obs, prev_action, reward):
        """
        前向传播嵌入层
        """
        embed1 = self.embedder1(obs)  # 直接连接到MLP
        embed2 = self.embedder2(obs)  # 连接到RNN
        embed3 = self.embedder3(prev_action)  # 连接到RNN
        embed4 = self.embedder4(reward)  # 连接到RNN
        
        return embed1, embed2, embed3, embed4
    
    def forward_embeddings_for_onnx(self, obs_1,obs_2, prev_action, reward):
        """
        前向传播嵌入层
        """
        embed1 = self.embedder1(obs_1)  # 直接连接到MLP
        embed2 = self.embedder2(obs_2)  # 连接到RNN
        embed3 = self.embedder3(prev_action)  # 连接到RNN
        embed4 = self.embedder4(reward)  # 连接到RNN
        
        return embed1, embed2, embed3, embed4
    
    def forward_rnn(self, embed2, embed3, embed4, hidden_state=None):
        """
        前向传播RNN层
        """
        # 拼接embedder2, 3, 4的输出作为RNN输入
        rnn_input = torch.cat([embed2, embed3, embed4], dim=-1)
        
        # 如果输入是2D，需要添加序列维度
        if len(rnn_input.shape) == 2:
            rnn_input = rnn_input.unsqueeze(1)  # (batch, 1, features)
        
        # RNN前向传播
        if hidden_state is not None:
            rnn_output, new_hidden = self.rnn(rnn_input, hidden_state)
        else:
            rnn_output, new_hidden = self.rnn(rnn_input)
        
        # 取最后一个时间步的输出
        if len(rnn_output.shape) == 3:
            rnn_output = rnn_output[:, -1, :]  # (batch, hidden_size)
        
        return rnn_output, new_hidden
    
    def init_hidden_state(self, batch_size):
        """
        初始化RNN隐藏状态
        """
        device = next(self.parameters()).device
        if self.rnn_type == 'LSTM':
            h0 = torch.zeros(1, batch_size, self.rnn_hidden_size, device=device)
            c0 = torch.zeros(1, batch_size, self.rnn_hidden_size, device=device)
            return (h0, c0)
        else:  # GRU
            h0 = torch.zeros(1, batch_size, self.rnn_hidden_size, device=device)
            return h0


class StraightThroughEstimator(torch.autograd.Function):
    """
    Straight-Through Estimator (STE)
    前向传播时二值化，反向传播时传递梯度
    """
    @staticmethod
    def forward(ctx, input):
        # 前向传播：使用阈值0.5进行二值化，但保持梯度信息
        ctx.save_for_backward(input)
        return (input > 0.5).float()
    
    @staticmethod
    def backward(ctx, grad_output):
        # 反向传播：直接传递梯度
        input, = ctx.saved_tensors
        # 返回与输入相同形状的梯度
        return grad_output.clone()


class GlobalComplexActor(ComplexBaseNetwork):
    """
    全局复杂Actor网络 - 集中式控制
    输入全局观测，输出所有智能体的动作
    """
    def __init__(
        self,
        global_obs_dim,  # 全局观测维度 (num_agents * obs_dim_per_agent)
        global_action_dim,  # 全局动作维度 (num_agents * action_dim_per_agent)
        num_agents,  # 智能体数量
        action_dim_per_agent,  # 每个智能体的动作维度
        reward_dim=1,
        embedding_hidden_size=128,
        embedding_output_size=64,
        rnn_type='LSTM',
        rnn_hidden_size=256,
        sequence_length=32,
        mlp_hidden_sizes=[256, 256],
        binary_action=True,
    ):
        super().__init__(
            obs_dim=global_obs_dim,
            action_dim=global_action_dim,
            reward_dim=reward_dim,
            embedding_hidden_size=embedding_hidden_size,
            embedding_output_size=embedding_output_size,
            rnn_type=rnn_type,
            rnn_hidden_size=rnn_hidden_size,
            sequence_length=sequence_length,
            mlp_hidden_sizes=mlp_hidden_sizes,
        )
        
        self.global_obs_dim = global_obs_dim
        self.global_action_dim = global_action_dim
        self.num_agents = num_agents
        self.action_dim_per_agent = action_dim_per_agent
        self.binary_action = binary_action
        
        # MLP输出层
        if binary_action:
            # 二进制动作：使用sigmoid激活
            self.mlp = Mlp(
                hidden_sizes=mlp_hidden_sizes,
                output_size=global_action_dim,
                input_size=self.mlp_input_size,
                output_activation=torch.sigmoid,  # 输出范围[0, 1]
            )
        else:
            # 连续动作：使用tanh激活
            self.mlp = Mlp(
                hidden_sizes=mlp_hidden_sizes,
                output_size=global_action_dim,
                input_size=self.mlp_input_size,
                output_activation=torch.tanh,  # 输出范围[-1, 1]
            )
    
    def forward(self, global_obs, prev_global_action, reward, hidden_state=None, deterministic=False):
        """
        前向传播
        """
        # 嵌入层前向传播
        embed1, embed2, embed3, embed4 = self.forward_embeddings(global_obs, prev_global_action, reward)
        
        # RNN前向传播
        rnn_output, new_hidden = self.forward_rnn(embed2, embed3, embed4, hidden_state)
        
        # MLP前向传播：结合embed1和rnn_output
        mlp_input = torch.cat([embed1, rnn_output], dim=-1)
        
        if self.binary_action:
            # 二进制动作输出
            global_prob = self.mlp(mlp_input)  # sigmoid输出，范围[0, 1]
            
            if deterministic:
                # 确定性输出：直接使用阈值
                global_action = (global_prob > 0.5).float()
            else:
                # 使用STE进行二值化，保持梯度流动
                global_action = StraightThroughEstimator.apply(global_prob)
            
            return global_action, new_hidden
        else:
            # 连续动作输出
            global_action = self.mlp(mlp_input)
            return global_action, new_hidden
    
    def split_global_action(self, global_action):
        """
        将全局动作拆分为各个智能体的动作
        """
        actions_list = []
        for i in range(self.num_agents):
            start_idx = i * self.action_dim_per_agent
            end_idx = (i + 1) * self.action_dim_per_agent
            agent_action = global_action[..., start_idx:end_idx]
            actions_list.append(agent_action)
        return actions_list


class GlobalComplexCritic(ComplexBaseNetwork):
    """
    全局复杂Critic网络 - 集中式控制
    输入全局观测和全局动作，输出Q值
    """
    def __init__(
        self,
        global_obs_dim,  # 全局观测维度 (num_agents * obs_dim_per_agent)
        global_action_dim,  # 全局动作维度 (num_agents * action_dim_per_agent)
        reward_dim=1,
        embedding_hidden_size=128,
        embedding_output_size=64,
        rnn_type='LSTM',
        rnn_hidden_size=256,
        sequence_length=32,
        mlp_hidden_sizes=[256, 256],
    ):
        super().__init__(
            obs_dim=global_obs_dim,
            action_dim=global_action_dim,
            reward_dim=reward_dim,
            embedding_hidden_size=embedding_hidden_size,
            embedding_output_size=embedding_output_size,
            rnn_type=rnn_type,
            rnn_hidden_size=rnn_hidden_size,
            sequence_length=sequence_length,
            mlp_hidden_sizes=mlp_hidden_sizes,
        )
        
        self.global_obs_dim = global_obs_dim
        self.global_action_dim = global_action_dim
        
        # 重新定义embedder1，输入包含全局观测和全局动作
        self.embedder1 = EmbeddingLayer(
            global_obs_dim + global_action_dim, 
            embedding_hidden_size, 
            embedding_output_size
        )
        
        # 双MLP输出层（TD3需要两个Q网络）
        self.mlp1 = Mlp(
            hidden_sizes=mlp_hidden_sizes,
            output_size=1,  # Q值是标量
            input_size=self.mlp_input_size,
            output_activation=identity,
        )
        
        self.mlp2 = Mlp(
            hidden_sizes=mlp_hidden_sizes,
            output_size=1,  # Q值是标量
            input_size=self.mlp_input_size,
            output_activation=identity,
        )
    
    def forward(self, global_obs, global_action, prev_global_action, reward, hidden_state=None):
        """
        前向传播
        """
        # 嵌入层前向传播（embedder1输入包含全局观测和全局动作）
        obs_action = torch.cat([global_obs, global_action], dim=-1)
        embed1 = self.embedder1(obs_action)  # 直接连接到MLP
        embed2 = self.embedder2(global_obs)  # 连接到RNN
        embed3 = self.embedder3(prev_global_action)  # 连接到RNN
        embed4 = self.embedder4(reward)  # 连接到RNN
        
        # RNN前向传播
        rnn_output, new_hidden = self.forward_rnn(embed2, embed3, embed4, hidden_state)
        
        # 双MLP前向传播：结合embed1和rnn_output
        mlp_input = torch.cat([embed1, rnn_output], dim=-1)
        q1 = self.mlp1(mlp_input)
        q2 = self.mlp2(mlp_input)
        
        return (q1, q2), new_hidden


class GlobalTD3Networks(nn.Module):
    """
    全局TD3网络集合 - 集中式控制
    包含全局复杂的Actor和两个Critic网络
    支持Actor权重预训练和迁移到Critic
    """
    def __init__(
        self,
        global_obs_dim,  # 全局观测维度 (num_agents * obs_dim_per_agent)
        global_action_dim,  # 全局动作维度 (num_agents * action_dim_per_agent)
        num_agents,  # 智能体数量
        action_dim_per_agent,  # 每个智能体的动作维度
        reward_dim,
        embedding_hidden_size=128,
        embedding_output_size=64,
        rnn_type='LSTM',
        rnn_hidden_size=256,
        sequence_length=32,
        actor_mlp_hidden_sizes=[256, 256],
        critic_mlp_hidden_sizes=[256, 256],
        binary_action=True,
        max_action=1.0,
    ):
        super().__init__()
        
        self.global_obs_dim = global_obs_dim
        self.global_action_dim = global_action_dim
        self.num_agents = num_agents
        self.action_dim_per_agent = action_dim_per_agent
        self.reward_dim = reward_dim
        self.rnn_type = rnn_type
        self.sequence_length = sequence_length
        self.max_action = max_action
        self.binary_action = binary_action
        
        # 创建全局复杂Actor网络
        self.actor = GlobalComplexActor(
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
            mlp_hidden_sizes=actor_mlp_hidden_sizes,
            binary_action=binary_action,
        )
        
        # 创建两个全局复杂Critic网络
        self.critic1 = GlobalComplexCritic(
            global_obs_dim=global_obs_dim,
            global_action_dim=global_action_dim,
            reward_dim=reward_dim,
            embedding_hidden_size=embedding_hidden_size,
            embedding_output_size=embedding_output_size,
            rnn_type=rnn_type,
            rnn_hidden_size=rnn_hidden_size,
            sequence_length=sequence_length,
            mlp_hidden_sizes=critic_mlp_hidden_sizes,
        )
        
        self.critic2 = GlobalComplexCritic(
            global_obs_dim=global_obs_dim,
            global_action_dim=global_action_dim,
            reward_dim=reward_dim,
            embedding_hidden_size=embedding_hidden_size,
            embedding_output_size=embedding_output_size,
            rnn_type=rnn_type,
            rnn_hidden_size=rnn_hidden_size,
            sequence_length=sequence_length,
            mlp_hidden_sizes=critic_mlp_hidden_sizes,
        )
    
    def get_global_action(self, global_obs, prev_global_action=None, reward=None, hidden_state=None, deterministic=True):
        """
        获取全局动作
        """
        if prev_global_action is None:
            prev_global_action = torch.zeros(global_obs.shape[0], self.global_action_dim, device=global_obs.device)
        if reward is None:
            reward = torch.zeros(global_obs.shape[0], self.reward_dim, device=global_obs.device)
        
        global_action, new_hidden = self.actor(global_obs, prev_global_action, reward, hidden_state, deterministic)
        
        # 对于二进制动作，不进行max_action缩放
        if not self.binary_action:
            global_action = global_action * self.max_action  # 仅对连续动作缩放
        
        return global_action, new_hidden
    
    def split_global_action(self, global_action):
        """
        将全局动作拆分为各个智能体的动作
        """
        return self.actor.split_global_action(global_action)
    
    def get_q_values(self, global_obs, global_action, prev_global_action=None, reward=None, hidden_state=None):
        """
        获取Q值
        """
        if prev_global_action is None:
            prev_global_action = torch.zeros(global_obs.shape[0], self.global_action_dim, device=global_obs.device)
        if reward is None:
            reward = torch.zeros(global_obs.shape[0], self.reward_dim, device=global_obs.device)
        
        (q1, q2), new_hidden1 = self.critic1(global_obs, global_action, prev_global_action, reward, hidden_state)
        (q1_2, q2_2), new_hidden2 = self.critic2(global_obs, global_action, prev_global_action, reward, hidden_state)
        return (q1, q1_2), (new_hidden1, new_hidden2)
    
    def init_hidden_states(self, batch_size):
        """
        初始化所有网络的隐藏状态
        """
        actor_hidden = self.actor.init_hidden_state(batch_size)
        critic1_hidden = self.critic1.init_hidden_state(batch_size)
        critic2_hidden = self.critic2.init_hidden_state(batch_size)
        return {
            'actor': actor_hidden,
            'critic1': critic1_hidden,
            'critic2': critic2_hidden,
        }
    
    def load_pretrained_actor(self, filepath):
        """
        加载预训练的Actor权重
        """
        checkpoint = torch.load(filepath, map_location=get_device())
        self.actor.load_state_dict(checkpoint)
        print(f"已加载预训练全局Actor权重: {filepath}")
    
    def save_pretrained_actor(self, filepath):
        """
        保存预训练的Actor权重，同时导出ONNX格式
        """
        # 保存PyTorch格式
        torch.save(self.actor.state_dict(), filepath)
        print(f"已保存预训练全局Actor权重: {filepath}")
        
        # 导入ONNX导出函数
        try:
            from .utils import export_actor_to_onnx, get_onnx_filepath
        except ImportError:
            from utils import export_actor_to_onnx, get_onnx_filepath
        
        # 导出ONNX格式
        onnx_filepath = get_onnx_filepath(filepath)
        try:
            success = export_actor_to_onnx(
                actor_model=self.actor,
                filepath=onnx_filepath,
                global_obs_dim=self.global_obs_dim,
                global_action_dim=self.global_action_dim,
                reward_dim=self.reward_dim
            )
            if success:
                print(f"已保存预训练全局Actor ONNX模型: {onnx_filepath}")
            else:
                print(f"预训练全局Actor ONNX导出失败，但PyTorch模型已正常保存")
        except Exception as e:
            print(f"预训练全局Actor ONNX导出时发生错误: {str(e)}")
            print("PyTorch模型已正常保存，ONNX导出被跳过")
    
    def load_actor_weights_to_critic(self):
        """
        将Actor的编码器权重复制到Critic网络
        仅复制兼容的权重（embedder2, embedder3, embedder4, rnn）
        """
        # 复制embedder2权重（obs编码器）
        self.critic1.embedder2.load_state_dict(self.actor.embedder2.state_dict())
        self.critic2.embedder2.load_state_dict(self.actor.embedder2.state_dict())
        
        # 复制embedder3权重（action编码器）
        self.critic1.embedder3.load_state_dict(self.actor.embedder3.state_dict())
        self.critic2.embedder3.load_state_dict(self.actor.embedder3.state_dict())
        
        # 复制embedder4权重（reward编码器）
        self.critic1.embedder4.load_state_dict(self.actor.embedder4.state_dict())
        self.critic2.embedder4.load_state_dict(self.actor.embedder4.state_dict())
        
        # 复制RNN权重
        self.critic1.rnn.load_state_dict(self.actor.rnn.state_dict())
        self.critic2.rnn.load_state_dict(self.actor.rnn.state_dict())
        
        print("已将全局Actor的编码器权重复制到Critic网络")
