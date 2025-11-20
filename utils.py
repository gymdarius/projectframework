import torch
import numpy as np
import math

# 地球半径常量 (km) - 使用球面近似模型
EARTH_RADIUS = 6371.0

def llh_to_ned(lat, lon, alt, ref_llh=(0, 0, 0)):
    """
    经纬高转NED坐标系（球面近似）
    
    Args:
        lat (float): 纬度 (度)
        lon (float): 经度 (度)
        alt (float): 高度 (米，海拔高度)
        ref_llh (tuple): 参考点 (纬度, 经度, 高度)，默认为(0, 0, 0)
    
    Returns:
        tuple: (北向距离(km), 天向高度(米), 东向距离(km))
    """
    ref_lat, ref_lon, ref_alt = ref_llh
    
    # 转换为弧度进行计算
    lat_rad = math.radians(lat)
    ref_lat_rad = math.radians(ref_lat)
    
    # 计算北向距离 (km)
    north = EARTH_RADIUS * math.radians(lat - ref_lat)
    
    # 计算东向距离 (km) - 考虑纬度对经度距离的影响
    east = EARTH_RADIUS * math.radians(lon - ref_lon) * math.cos(lat_rad)
    
    # 高度差 (米)
    up = alt - ref_alt
    
    return north, up, east

def heading_180_to_360(input_heading):
    """
    航向角转换：从-180~180度转换到0~360度
    
    Args:
        input_heading (float): 输入航向角 (-180~180度)
                              0表示正北，90表示正东，-90表示正西
    
    Returns:
        float: 输出航向角 (0~360度)
               0表示正北，90表示正东，270表示正西
    """
    output_heading = input_heading % 360
    return output_heading

def ned_to_llh(north, east, up, ref_llh=(0, 0, 0)):
    """
    NED坐标转经纬高坐标（球面近似）
    
    Args:
        north (float): 北向距离 (km)
        east (float): 东向距离 (km)
        up (float): 天向高度 (米)
        ref_llh (tuple): 参考点 (纬度, 经度, 高度)，默认为(0, 0, 0)
    
    Returns:
        tuple: (纬度(度), 经度(度), 高度(米))
    """
    ref_lat, ref_lon, ref_alt = ref_llh
    
    # 计算纬度
    lat = ref_lat + math.degrees(north / EARTH_RADIUS)
    
    # 计算经度 - 考虑纬度对经度距离的影响
    lat_rad = math.radians(lat)
    lon = ref_lon + math.degrees(east / (EARTH_RADIUS * math.cos(lat_rad)))
    
    # 计算高度
    alt = ref_alt + up
    
    return lat, lon, alt

def heading_360_to_180(input_heading):
    """
    航向角转换：从0~360度转换到-180~180度
    
    Args:
        input_heading (float): 输入航向角 (0~360度)
    
    Returns:
        float: 输出航向角 (-180~180度)
    """
    output_heading = (input_heading + 180) % 360 - 180
    return output_heading

def inverse_transform_actions(actions, ref_llh=(0, 0, 0)):
    """
    将专家系统输出的动作转换为环境所需格式
    
    Args:
        actions (List[dict]): 专家系统输出的动作列表
                             位置格式：[北向距离(km), 东向距离(km)]
                             航向角格式：0~360度
        ref_llh (tuple): 参考点 (纬度, 经度, 高度)，默认为(0, 0, 0)
    
    Returns:
        List[dict]: 转换后的动作列表
                   位置格式：[纬度, 经度]
                   航向角格式：0~360度
    """
    transformed_actions = []
    for act in actions:
        transformed = act.copy()
        
        # 转换位置：NED坐标转经纬度
        if 'position' in act:
            north, east = act['position']
            lat, lon, _ = ned_to_llh(north, east, 0, ref_llh)  # 高度保持不变
            transformed['position'] = [lat, lon]
        
        # # 转换航向：0~360度转-180~180度
        # if 'heading' in act:
        #     transformed['heading'] = heading_360_to_180(act['heading'])
        
        transformed_actions.append(transformed)
    return transformed_actions

def transform_state(state):
    """
    输入数据预处理：转换状态字典中的坐标和航向角
    
    Args:
        state (dict): 输入状态字典，包含我方飞机、敌方飞机和导弹信息
                     位置格式：[纬度, 经度]
                     航向角格式：-180~180度
    
    Returns:
        dict: 转换后的状态字典
              位置格式：[北向距离(km), 东向距离(km)]  # x-z平面
              航向角格式：0~360度
    """
    # 深拷贝状态字典以避免修改原始数据
    transformed_state = {
        'our_aircrafts': [],
        'enemies': [],
        'missiles': []
    }
    
    # 转换我方飞机数据
    for aircraft in state.get('our_aircrafts', []):
        transformed_aircraft = aircraft.copy()
        if 'position' in aircraft and 'height' in aircraft:
            lat, lon = aircraft['position']
            north, up, east = llh_to_ned(lat, lon, aircraft['height'])
            transformed_aircraft['position'] = np.array([north, east])  # x-z平面 (北-东)
        
        if 'heading' in aircraft:
            transformed_aircraft['heading'] = heading_180_to_360(aircraft['heading'])
        
        transformed_state['our_aircrafts'].append(transformed_aircraft)
    
    # 转换敌方飞机数据
    for enemy in state.get('enemies', []):
        transformed_enemy = enemy.copy()
        if 'position' in enemy and 'height' in enemy:
            lat, lon = enemy['position']
            north, up, east = llh_to_ned(lat, lon, enemy['height'])
            transformed_enemy['position'] = np.array([north, east])  # x-z平面 (北-东)
        
        if 'heading' in enemy:
            transformed_enemy['heading'] = heading_180_to_360(enemy['heading'])
        
        transformed_state['enemies'].append(transformed_enemy)
    
    # 转换导弹数据
    for missile in state.get('missiles', []):
        transformed_missile = missile.copy()
        if 'position' in missile and 'height' in missile:
            lat, lon = missile['position']
            north, up, east = llh_to_ned(lat, lon, missile['height'])
            transformed_missile['position'] = [north , east ]  # x-z平面 (北-东)
        
        transformed_state['missiles'].append(transformed_missile)
    
    return transformed_state

def normalize(x, min_v, max_v):
    """Min-max归一化，支持 numpy 或 torch.Tensor"""
    if isinstance(x, np.ndarray):
        return (x - min_v) / (max_v - min_v + 1e-8)
    else:  # torch.Tensor
        return (x - torch.from_numpy(min_v).to(x.device)) / (torch.from_numpy(max_v - min_v + 1e-8).to(x.device))

def denormalize(x, min_v, max_v):
    """Min-max反归一化，支持 numpy 或 torch.Tensor"""
    if isinstance(x, np.ndarray):
        return x * (max_v - min_v) + min_v
    else:  # torch.Tensor
        return x * (torch.from_numpy(max_v - min_v).to(x.device)) + torch.from_numpy(min_v).to(x.device)
# 示例使用方法
if __name__ == "__main__":
    # 示例1：单个坐标转换
    print("=== 坐标转换示例 ===")
    lat, lon, alt = 30.0, 120.0, 5000  # 纬度30度，经度120度，高度5000米
    north, up, east = llh_to_ned(lat, lon, alt)
    print(f"输入: 纬度{lat}°, 经度{lon}°, 高度{alt}m")
    print(f"输出: 北向{north:.2f}km, 天向{up}m, 东向{east:.2f}km")
    
    # 示例2：航向角转换
    print("\n=== 航向角转换示例 ===")
    headings = [-180, -90, 0, 90, 180]
    for h in headings:
        converted = heading_180_to_360(h)
        print(f"{h}° -> {converted}°")
    
    # 示例3：完整状态转换
    print("\n=== 状态转换示例 ===")
    sample_state = {
        'our_aircrafts': [
            {
                'speed': 250.0,
                'height': 5000.0,
                'heading': -90.0,  # 正西方向
                'position': np.array([30.0, 120.0])  # 纬度30度，经度120度
            }
        ],
        'enemies': [
            {
                'speed': 300.0,
                'height': 6000.0,
                'heading': 180.0,  # 正南方向
                'position': np.array([35.0, 125.0])  # 纬度35度，经度125度
            }
        ],
        'missiles': [
            {
                'position': [32.0, 122.0],  # 纬度32度，经度122度
                'height': 3000.0,
                'speed': 800.0,
                'target': 1
            }
        ]
    }
    
    transformed = transform_state(sample_state)
    print("转换后的我方飞机位置:", transformed['our_aircrafts'][0]['position'])
    print("转换后的我方飞机航向:", transformed['our_aircrafts'][0]['heading'])
    print("转换后的敌方飞机位置:", transformed['enemies'][0]['position'])
    print("转换后的敌方飞机航向:", transformed['enemies'][0]['heading'])
    print("转换后的导弹位置:", transformed['missiles'][0]['position'])

import torch
import numpy as np
import torch.nn.functional as F
import pickle

def identity(x):
    """恒等函数"""
    return x


def expand_action_dimensions(action_array, num_agents, original_action_dim, target_action_dim):
    """
    将3维动作扩展为4维动作
    转换规则：
    - 如果第一位出现-1，则全部为0
    - 当前三位在正常范围内时，第四位一直置1
    
    Args:
        action_array: 原始动作数组，形状为(num_agents * original_action_dim,)
        num_agents: 智能体数量
        original_action_dim: 原始动作维度（通常为3）
        target_action_dim: 目标动作维度（通常为4）
    
    Returns:
        expanded_action: 扩展后的动作数组，形状为(num_agents * target_action_dim,)
    """
    if target_action_dim != 4 or original_action_dim != 3:
        raise ValueError("当前只支持从3维扩展到4维")
    
    # 将动作数组重构为(num_agents, original_action_dim)
    action_reshaped = action_array.reshape(num_agents, original_action_dim)
    
    # 初始化扩展后的动作数组
    expanded_actions = np.zeros((num_agents, target_action_dim), dtype=np.float32)
    
    for agent_id in range(num_agents):
        agent_action = action_reshaped[agent_id]
        
        # 检查第一维是否为-1
        if agent_action[0] == -1.0:
            # 如果第一位出现-1，则全部为0
            expanded_actions[agent_id, 0] = 0.0
            expanded_actions[agent_id, 1] = 0.0
            expanded_actions[agent_id, 2] = 0.0
            expanded_actions[agent_id, 3] = 0.0
        else:
            # 当前三位在正常范围内时，第四位一直置1
            expanded_actions[agent_id, 0] = agent_action[0]
            expanded_actions[agent_id, 1] = agent_action[1]
            expanded_actions[agent_id, 2] = agent_action[2]
            expanded_actions[agent_id, 3] = 1.0
    
    # 重新展平为一维数组
    return expanded_actions.flatten()


def soft_update_from_to(source, target, tau):
    """
    软更新目标网络参数
    target = (1-tau) * target + tau * source
    """
    for target_param, param in zip(target.parameters(), source.parameters()):
        target_param.data.copy_(target_param.data * (1.0 - tau) + param.data * tau)


def fanin_init(tensor):
    """
    Fan-in初始化
    """
    size = tensor.size()
    if len(size) == 2:
        fan_in = size[0]
    elif len(size) > 2:
        fan_in = np.prod(size[1:])
    else:
        raise Exception("Shape must be have dimension at least 2.")
    bound = 1.0 / np.sqrt(fan_in)
    return tensor.data.uniform_(-bound, bound)


def get_device():
    """
    获取当前设备
    """
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")

# 全局设备设置
_use_gpu = torch.cuda.is_available()
device = get_device()


def to_tensor(data, device=None):
    """
    将数据转换为tensor
    """
    if device is None:
        device = get_device()
    
    if isinstance(data, np.ndarray):
        return torch.from_numpy(data).float().to(device)
    elif isinstance(data, torch.Tensor):
        return data.float().to(device)
    else:
        return torch.tensor(data).float().to(device)


def to_numpy(tensor):
    """
    将tensor转换为numpy数组
    """
    return tensor.cpu().detach().numpy()


class ReplayBuffer:
    """
    全局经验回放缓冲区 - 支持多智能体集中式训练
    """
    def __init__(self, capacity, global_obs_dim, global_action_dim, global_reward_dim):
        self.capacity = capacity
        self.global_obs_dim = global_obs_dim
        self.global_action_dim = global_action_dim
        
        # 初始化缓冲区 - 存储全局经验
        self.global_observations = np.zeros((capacity, global_obs_dim), dtype=np.float32)
        self.global_actions = np.zeros((capacity, global_action_dim), dtype=np.float32)
        self.rewards = np.zeros((capacity, global_reward_dim), dtype=np.float32)  # 修改为2维以支持多智能体奖励
        self.next_global_observations = np.zeros((capacity, global_obs_dim), dtype=np.float32)
        self.dones = np.zeros((capacity, 1), dtype=np.float32)
        self.prev_global_actions = np.zeros((capacity, global_action_dim), dtype=np.float32)
        
        self.ptr = 0
        self.size = 0
    
    def add(self, global_obs, global_action, reward, next_global_obs, done, prev_global_action=None):
        """添加全局经验"""
        self.global_observations[self.ptr] = global_obs
        self.global_actions[self.ptr] = global_action
        self.rewards[self.ptr] = reward
        self.next_global_observations[self.ptr] = next_global_obs
        self.dones[self.ptr] = done
        
        # 处理前一步全局动作
        if prev_global_action is not None:
            self.prev_global_actions[self.ptr] = prev_global_action
        else:
            self.prev_global_actions[self.ptr] = np.zeros(self.global_action_dim, dtype=np.float32)
        
        self.ptr = (self.ptr + 1) % self.capacity
        self.size = min(self.size + 1, self.capacity)
    
    def sample(self, batch_size):
        """采样批次数据"""
        indices = np.random.randint(0, self.size, size=batch_size)
        
        batch = {
            'global_observations': to_tensor(self.global_observations[indices]),
            'global_actions': to_tensor(self.global_actions[indices]),
            'rewards': to_tensor(self.rewards[indices]),
            'next_global_observations': to_tensor(self.next_global_observations[indices]),
            'dones': to_tensor(self.dones[indices]),
            'prev_global_actions': to_tensor(self.prev_global_actions[indices])
        }
        
        return batch
    
    def __len__(self):
        return self.size


def get_supervised_data(expert_data_path, obs_padding_dim=128, num_agents=2, action_dim_per_agent=4):
    """
    从专家数据pkl文件中提取监督学习所需的数据
    支持动作维度扩展：将3维动作转换为4维动作，第4维作为特殊标志位
    支持奖励数据的智能体级处理：
    - 旧格式：单个全局奖励，复制给所有智能体
    - 新格式：每个智能体的独立奖励列表，根据num_agents进行截断或补全
    
    Args:
        expert_data_path: pkl文件路径
        obs_padding_dim: 观测数据填充后的维度（默认128）
        num_agents: 智能体个数（默认2）
        action_dim_per_agent: 每个智能体的动作维度（默认4，从3扩展）
        
    Returns:
        obs_data: 填充到指定维度的观测数据数组，形状为(n_samples, obs_padding_dim)
        action_data: 动作数据数组，形状为(n_samples, num_agents * action_dim_per_agent)
        prev_action_data: 前一步动作数据数组，形状为(n_samples, num_agents * action_dim_per_agent)
        reward_data: 奖励数据数组，形状为(n_samples, num_agents)
    """
    # 原始动作维度（从数据中读取的）
    original_action_dim_per_agent = 3
    # 计算原始总动作维度
    original_total_action_dim = num_agents * original_action_dim_per_agent
    # 计算扩展后总动作维度
    total_action_dim = num_agents * action_dim_per_agent
    
    try:
        # 加载pkl文件
        with open(expert_data_path, 'rb') as f:
            data = pickle.load(f)
        
        if not isinstance(data, list):
            raise ValueError("pkl文件应包含字典列表格式的数据")
        
        # 初始化列表存储数据
        obs_list = []
        action_list = []
        prev_action_list = []
        reward_list = []
        
        # 处理每个样本
        for i, sample in enumerate(data):
            if not isinstance(sample, dict):
                raise ValueError(f"样本 {i} 应为字典格式")
            
            # 检查必需的键
            required_keys = ['input_obs', 'output_actions', 'input_last_action', 'input_reward']
            for key in required_keys:
                if key not in sample:
                    raise ValueError(f"样本 {i} 缺少必需的键: {key}")
            
            # 提取并处理obs数据
            obs = sample['input_obs']
            if not isinstance(obs, np.ndarray):
                obs = np.array(obs, dtype=np.float32)
            
            # 填充或截断obs到指定维度
            if len(obs) > obs_padding_dim:
                obs = obs[:obs_padding_dim]
            else:
                obs = np.pad(obs, (0, obs_padding_dim - len(obs)), 'constant', constant_values=0)
            
            obs_list.append(obs)
            
            # 提取动作数据
            action = sample['output_actions']
            if not isinstance(action, np.ndarray):
                action = np.array(action, dtype=np.float32)
            
            # 检查原始动作维度并进行转换
            if len(action) == original_total_action_dim:
                # 需要从3维转换为4维
                expanded_action = expand_action_dimensions(action, num_agents, original_action_dim_per_agent, action_dim_per_agent)
                action_list.append(expanded_action)
            elif len(action) == total_action_dim:
                # 已经是4维，直接使用
                action_list.append(action)
            else:
                raise ValueError(f"样本 {i} 动作维度不匹配: 期望{original_total_action_dim}或{total_action_dim}, 实际{len(action)}")
            
            # 提取前一步动作数据
            prev_action = sample['input_last_action']
            if not isinstance(prev_action, np.ndarray):
                prev_action = np.array(prev_action, dtype=np.float32)
            
            # 检查前一步动作维度并进行转换
            if len(prev_action) == original_total_action_dim:
                # 需要从3维转换为4维
                expanded_prev_action = expand_action_dimensions(prev_action, num_agents, original_action_dim_per_agent, action_dim_per_agent)
                prev_action_list.append(expanded_prev_action)
            elif len(prev_action) == total_action_dim:
                # 已经是4维，直接使用
                prev_action_list.append(prev_action)
            else:
                raise ValueError(f"样本 {i} 前一步动作维度不匹配: 期望{original_total_action_dim}或{total_action_dim}, 实际{len(prev_action)}")
            
            # 提取奖励数据 - 支持单个全局奖励和每个智能体的奖励列表
            reward = sample['input_reward']
            
            if isinstance(reward, (list, np.ndarray)):
                # 新格式：奖励列表（每个智能体一个奖励）
                reward_array = np.array(reward, dtype=np.float32)
                
                if len(reward_array) > num_agents:
                    # 截断到前num_agents个奖励
                    agent_rewards = reward_array[:num_agents]
                elif len(reward_array) < num_agents:
                    # 用0.0补全到num_agents长度
                    agent_rewards = np.pad(reward_array, (0, num_agents - len(reward_array)), 'constant', constant_values=0.0)
                else:
                    # 长度正好匹配
                    agent_rewards = reward_array
            else:
                # 旧格式：单个全局奖励，复制到所有智能体
                single_reward = float(reward)
                agent_rewards = np.full(num_agents, single_reward, dtype=np.float32)
            
            reward_list.append(agent_rewards)
        
        # 转换为numpy数组
        obs_data = np.array(obs_list, dtype=np.float32)
        action_data = np.array(action_list, dtype=np.float32)
        prev_action_data = np.array(prev_action_list, dtype=np.float32)
        reward_data = np.array(reward_list, dtype=np.float32)  # 形状为(n_samples, num_agents)
        
        print(f"成功加载数据: {len(data)} 个样本")
        print(f"obs_data 形状: {obs_data.shape}")
        print(f"action_data 形状: {action_data.shape}")
        print(f"prev_action_data 形状: {prev_action_data.shape}")
        print(f"reward_data 形状: {reward_data.shape}")
        
        return obs_data, action_data, prev_action_data, reward_data
        
    except FileNotFoundError:
        raise FileNotFoundError(f"找不到文件: {expert_data_path}")
    except Exception as e:
        raise RuntimeError(f"处理数据时发生错误: {str(e)}")


class DataProcessor:
    """
    数据处理器 - 专门用于预处理观测数据，严格保持其他数据维度不变
    
    核心设计原则：
    1. 仅对观测(obs)数据进行标准化或归一化预处理
    2. 动作(action)、前一步动作(prev_action)、奖励(reward)数据保持原始维度和数值
    3. 提供可逆的变换操作，支持数据的正向和逆向转换
    4. 支持参数保存和加载，便于模型部署时的一致性处理
    """
    
    def __init__(self):
        """初始化数据处理器"""
        self.obs_mean = None
        self.obs_std = None
        self.obs_min = None
        self.obs_max = None
        self.normalization_method = None
        self.is_fitted = False
        self.obs_dim = None
    
    def fit_standardization(self, obs_data):
        """
        拟合Z-score标准化参数（均值为0，标准差为1）
        
        Args:
            obs_data: 观测数据，形状为(n_samples, obs_dim)
        """
        if not isinstance(obs_data, np.ndarray):
            obs_data = np.array(obs_data, dtype=np.float32)
        
        if obs_data.ndim != 2:
            raise ValueError(f"观测数据应为2维数组，当前维度: {obs_data.ndim}")
        
        self.obs_dim = obs_data.shape[1]
        self.obs_mean = np.mean(obs_data, axis=0)
        self.obs_std = np.std(obs_data, axis=0, ddof=0)
        
        # 避免除零错误，对标准差为0的特征使用1.0
        zero_std_mask = (self.obs_std == 0)
        self.obs_std = np.where(zero_std_mask, 1.0, self.obs_std)
        
        self.normalization_method = 'standardization'
        self.is_fitted = True
        
        # 输出统计信息
        print(f"[DataProcessor] Z-score标准化参数已拟合:")
        print(f"  观测数据形状: {obs_data.shape}")
        print(f"  观测维度: {self.obs_dim}")
        print(f"  均值范围: [{np.min(self.obs_mean):.6f}, {np.max(self.obs_mean):.6f}]")
        print(f"  标准差范围: [{np.min(self.obs_std):.6f}, {np.max(self.obs_std):.6f}]")
        if np.sum(zero_std_mask) > 0:
            print(f"  警告: {np.sum(zero_std_mask)} 个特征标准差为0，已设置为1.0")
    
    def fit_normalization(self, obs_data):
        """
        拟合Min-Max归一化参数（缩放到[0,1]区间）
        
        Args:
            obs_data: 观测数据，形状为(n_samples, obs_dim)
        """
        if not isinstance(obs_data, np.ndarray):
            obs_data = np.array(obs_data, dtype=np.float32)
        
        if obs_data.ndim != 2:
            raise ValueError(f"观测数据应为2维数组，当前维度: {obs_data.ndim}")
        
        self.obs_dim = obs_data.shape[1]
        self.obs_min = np.min(obs_data, axis=0)
        self.obs_max = np.max(obs_data, axis=0)
        
        # 避免除零错误，对范围为0的特征设置max=min+1
        zero_range_mask = (self.obs_max == self.obs_min)
        self.obs_max = np.where(zero_range_mask, self.obs_min + 1.0, self.obs_max)
        
        self.normalization_method = 'min_max'
        self.is_fitted = True
        
        # 输出统计信息
        print(f"[DataProcessor] Min-Max归一化参数已拟合:")
        print(f"  观测数据形状: {obs_data.shape}")
        print(f"  观测维度: {self.obs_dim}")
        print(f"  最小值范围: [{np.min(self.obs_min):.6f}, {np.max(self.obs_min):.6f}]")
        print(f"  最大值范围: [{np.min(self.obs_max):.6f}, {np.max(self.obs_max):.6f}]")
        if np.sum(zero_range_mask) > 0:
            print(f"  警告: {np.sum(zero_range_mask)} 个特征范围为0，已调整max值")
    
    def transform_obs(self, obs_data):
        """
        对观测数据应用预处理变换
        
        Args:
            obs_data: 观测数据，形状为(n_samples, obs_dim)或(obs_dim,)
            
        Returns:
            transformed_obs: 变换后的观测数据，形状与输入相同
        """
        if not self.is_fitted:
            raise ValueError("处理器未拟合，请先调用fit_standardization或fit_normalization方法")
        
        if not isinstance(obs_data, np.ndarray):
            obs_data = np.array(obs_data, dtype=np.float32)
        
        original_shape = obs_data.shape
        
        # 处理1D输入（单个样本）
        if obs_data.ndim == 1:
            if len(obs_data) != self.obs_dim:
                raise ValueError(f"输入观测维度不匹配: 期望{self.obs_dim}, 实际{len(obs_data)}")
            obs_data = obs_data.reshape(1, -1)
        elif obs_data.ndim == 2:
            if obs_data.shape[1] != self.obs_dim:
                raise ValueError(f"输入观测维度不匹配: 期望{self.obs_dim}, 实际{obs_data.shape[1]}")
        else:
            raise ValueError(f"不支持的输入维度: {obs_data.ndim}")
        
        # 应用变换
        if self.normalization_method == 'standardization':
            transformed_obs = (obs_data - self.obs_mean) / self.obs_std
        elif self.normalization_method == 'min_max':
            transformed_obs = (obs_data - self.obs_min) / (self.obs_max - self.obs_min)
        else:
            raise ValueError(f"未知的标准化方法: {self.normalization_method}")
        
        # 恢复原始形状
        return transformed_obs.reshape(original_shape)
    
    def inverse_transform_obs(self, transformed_obs):
        """
        对观测数据应用逆变换，恢复到原始数值范围
        
        Args:
            transformed_obs: 变换后的观测数据
            
        Returns:
            original_obs: 逆变换后的观测数据
        """
        if not self.is_fitted:
            raise ValueError("处理器未拟合，无法进行逆变换")
        
        if not isinstance(transformed_obs, np.ndarray):
            transformed_obs = np.array(transformed_obs, dtype=np.float32)
        
        original_shape = transformed_obs.shape
        
        # 处理1D输入
        if transformed_obs.ndim == 1:
            if len(transformed_obs) != self.obs_dim:
                raise ValueError(f"输入观测维度不匹配: 期望{self.obs_dim}, 实际{len(transformed_obs)}")
            transformed_obs = transformed_obs.reshape(1, -1)
        elif transformed_obs.ndim == 2:
            if transformed_obs.shape[1] != self.obs_dim:
                raise ValueError(f"输入观测维度不匹配: 期望{self.obs_dim}, 实际{transformed_obs.shape[1]}")
        
        # 应用逆变换
        if self.normalization_method == 'standardization':
            original_obs = transformed_obs * self.obs_std + self.obs_mean
        elif self.normalization_method == 'min_max':
            original_obs = transformed_obs * (self.obs_max - self.obs_min) + self.obs_min
        else:
            raise ValueError(f"未知的标准化方法: {self.normalization_method}")
        
        # 恢复原始形状
        return original_obs.reshape(original_shape)
    
    def process_dataset(self, expert_data_path, obs_padding_dim=128, num_agents=3, 
                       action_dim_per_agent=4, normalization_method='standardization'):
        """
        处理完整数据集，严格遵循仅预处理obs的原则
        
        Args:
            expert_data_path: 专家数据路径
            obs_padding_dim: 观测数据填充维度
            num_agents: 智能体数量
            action_dim_per_agent: 每个智能体动作维度
            normalization_method: 标准化方法 ('standardization' 或 'min_max')
            
        Returns:
            tuple: (processed_obs_data, original_action_data, original_prev_action_data, original_reward_data)
                  - processed_obs_data: 预处理后的观测数据
                  - 其他数据均保持原始维度和数值不变
        """
        print("=" * 60)
        print("[DataProcessor] 开始数据集处理（仅预处理obs部分）")
        print("=" * 60)
        
        # 1. 加载原始数据，确保维度不被修改
        try:
            obs_data, action_data, prev_action_data, reward_data = get_supervised_data(
                expert_data_path=expert_data_path,
                obs_padding_dim=obs_padding_dim,
                num_agents=num_agents,
                action_dim_per_agent=action_dim_per_agent,
            )
        except Exception as e:
            raise RuntimeError(f"加载数据失败: {str(e)}")
        
        print(f"\n[DataProcessor] 原始数据统计:")
        print(f"  观测数据: 形状={obs_data.shape}, 范围=[{np.min(obs_data):.6f}, {np.max(obs_data):.6f}]")
        print(f"  动作数据: 形状={action_data.shape}, 范围=[{np.min(action_data):.6f}, {np.max(action_data):.6f}]")
        print(f"  前一步动作: 形状={prev_action_data.shape}, 范围=[{np.min(prev_action_data):.6f}, {np.max(prev_action_data):.6f}]")
        print(f"  奖励数据: 形状={reward_data.shape}, 范围=[{np.min(reward_data):.6f}, {np.max(reward_data):.6f}]")
        
        # 2. 备份原始数据以确保不被修改
        original_action_data = action_data.copy()
        original_prev_action_data = prev_action_data.copy()
        original_reward_data = reward_data.copy()
        
        # 3. 仅对观测数据进行预处理
        print(f"\n[DataProcessor] 开始观测数据预处理...")
        
        if normalization_method == 'standardization':
            print(f"  -> 应用Z-score标准化")
            self.fit_standardization(obs_data)
            processed_obs_data = self.transform_obs(obs_data)
        elif normalization_method == 'min_max':
            print(f"  -> 应用Min-Max归一化")
            self.fit_normalization(obs_data)
            processed_obs_data = self.transform_obs(obs_data)
        else:
            raise ValueError(f"不支持的标准化方法: {normalization_method}。支持: 'standardization', 'min_max'")
        
        # 4. 验证处理结果
        print(f"\n[DataProcessor] 预处理结果验证:")
        print(f"  处理后观测数据: 形状={processed_obs_data.shape}")
        print(f"  处理后观测范围: [{np.min(processed_obs_data):.6f}, {np.max(processed_obs_data):.6f}]")
        print(f"  处理后观测统计: 均值={np.mean(processed_obs_data):.6f}, 标准差={np.std(processed_obs_data):.6f}")
        
        # 5. 确认其他数据未被修改
        assert np.array_equal(original_action_data, action_data), "动作数据被意外修改！"
        assert np.array_equal(original_prev_action_data, prev_action_data), "前一步动作数据被意外修改！"
        assert np.array_equal(original_reward_data, reward_data), "奖励数据被意外修改！"
        
        print(f"\n[DataProcessor] 数据维度保持验证:")
        print(f"  ✓ 动作数据维度保持不变: {action_data.shape}")
        print(f"  ✓ 前一步动作维度保持不变: {prev_action_data.shape}")
        print(f"  ✓ 奖励数据维度保持不变: {reward_data.shape}")
        print(f"  ✓ 所有非观测数据数值保持原始状态")
        
        print("=" * 60)
        print("[DataProcessor] 数据集处理完成")
        print("=" * 60)
        
        return processed_obs_data, action_data, prev_action_data, reward_data
    
    def save_params(self, save_path):
        """保存处理参数到文件"""
        if not self.is_fitted:
            raise ValueError("处理器未拟合，无法保存参数")
        
        import os
        params = {
            'obs_mean': self.obs_mean,
            'obs_std': self.obs_std,
            'obs_min': self.obs_min,
            'obs_max': self.obs_max,
            'normalization_method': self.normalization_method,
            'is_fitted': self.is_fitted,
            'obs_dim': self.obs_dim
        }
        
        # 确保目录存在
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        
        with open(save_path, 'wb') as f:
            pickle.dump(params, f)
        
        print(f"[DataProcessor] 处理参数已保存到: {save_path}")
        print(f"  标准化方法: {self.normalization_method}")
        print(f"  观测维度: {self.obs_dim}")
    
    def load_params(self, load_path):
        """从文件加载处理参数"""
        import os
        if not os.path.exists(load_path):
            raise FileNotFoundError(f"参数文件不存在: {load_path}")
        
        with open(load_path, 'rb') as f:
            params = pickle.load(f)
        
        self.obs_mean = params.get('obs_mean')
        self.obs_std = params.get('obs_std')
        self.obs_min = params.get('obs_min')
        self.obs_max = params.get('obs_max')
        self.normalization_method = params.get('normalization_method')
        self.is_fitted = params.get('is_fitted', False)
        self.obs_dim = params.get('obs_dim')
        
        print(f"[DataProcessor] 处理参数已从文件加载: {load_path}")
        print(f"  标准化方法: {self.normalization_method}")
        print(f"  观测维度: {self.obs_dim}")
        print(f"  参数状态: {'已拟合' if self.is_fitted else '未拟合'}")
    
    def get_stats(self):
        """获取处理器统计信息"""
        if not self.is_fitted:
            return {
                "status": "未拟合",
                "obs_dim": None,
                "normalization_method": None
            }
        
        stats = {
            "status": "已拟合",
            "obs_dim": self.obs_dim,
            "normalization_method": self.normalization_method,
        }
        
        if self.normalization_method == 'standardization':
            stats.update({
                "obs_mean_stats": {
                    "min": float(np.min(self.obs_mean)),
                    "max": float(np.max(self.obs_mean)),
                    "mean": float(np.mean(self.obs_mean))
                },
                "obs_std_stats": {
                    "min": float(np.min(self.obs_std)),
                    "max": float(np.max(self.obs_std)),
                    "mean": float(np.mean(self.obs_std))
                }
            })
        elif self.normalization_method == 'min_max':
            stats.update({
                "obs_min_stats": {
                    "min": float(np.min(self.obs_min)),
                    "max": float(np.max(self.obs_min)),
                    "mean": float(np.mean(self.obs_min))
                },
                "obs_max_stats": {
                    "min": float(np.min(self.obs_max)),
                    "max": float(np.max(self.obs_max)),
                    "mean": float(np.mean(self.obs_max))
                }
            })
        
        return stats


def calculate_binary_action_accuracy(predictions, targets, threshold=0.5):
    """
    计算二进制动作的准确率
    
    Args:
        predictions: 网络预测输出，形状为(batch_size, action_dim)
        targets: 目标动作，形状为(batch_size, action_dim)
        threshold: 二值化阈值，默认0.5
        
    Returns:
        accuracy: 准确率（完全匹配的比例）
    """
    if isinstance(predictions, torch.Tensor):
        predictions = predictions.cpu().numpy()
    if isinstance(targets, torch.Tensor):
        targets = targets.cpu().numpy()
    
    # 二值化预测值
    binary_predictions = (predictions > threshold).astype(np.float32)
    binary_targets = (targets > threshold).astype(np.float32)
    
    # 计算完全匹配的样本比例
    exact_matches = np.all(binary_predictions == binary_targets, axis=1)
    accuracy = np.mean(exact_matches)
    
    return accuracy


def plot_training_curves(losses, accuracies, learning_rates, save_dir):
    """
    绘制监督学习训练曲线
    
    Args:
        losses: 每个epoch的损失值列表
        accuracies: 每个epoch的准确率列表
        learning_rates: 每个epoch的学习率列表
        save_dir: 图表保存目录
    """
    # 解决OpenMP运行时冲突问题
    import os
    os.environ['KMP_DUPLICATE_LIB_OK'] = 'TRUE'
    
    # 使用非交互式后端避免显示相关问题
    import matplotlib
    matplotlib.use('Agg')  # 设置为非交互式后端
    import matplotlib.pyplot as plt
    
    plt.style.use('default')  # 使用默认样式
    plt.rcParams['font.sans-serif']=['Microsoft YaHei']
    plt.rcParams['axes.unicode_minus']=False  # 解决负号显示问题
    # 创建保存目录
    os.makedirs(save_dir, exist_ok=True)
    
    epochs = range(1, len(losses) + 1)
    
    # 1. 创建损失和准确率的双轴图
    fig, ax1 = plt.subplots(figsize=(12, 8))
    
    # 损失曲线（左轴）
    color1 = 'tab:red'
    ax1.set_xlabel('轮数', fontsize=12)
    ax1.set_ylabel('损失', color=color1, fontsize=12)
    line1 = ax1.plot(epochs, losses, color=color1, linewidth=2, label='训练损失')
    ax1.tick_params(axis='y', labelcolor=color1)
    ax1.grid(True, alpha=0.3)
    
    # 准确率曲线（右轴）
    ax2 = ax1.twinx()
    color2 = 'tab:blue'
    ax2.set_ylabel('准确率', color=color2, fontsize=12)
    line2 = ax2.plot(epochs, accuracies, color=color2, linewidth=2, label='动作准确率')
    ax2.tick_params(axis='y', labelcolor=color2)
    
    # 添加图例
    lines = line1 + line2
    labels = [l.get_label() for l in lines]
    ax1.legend(lines, labels, loc='center right')
    
    # 设置标题
    plt.title('监督学习 - 损失和准确率曲线', fontsize=14, fontweight='bold')
    plt.tight_layout()
    
    # 保存图表
    loss_accuracy_path = os.path.join(save_dir, 'loss_accuracy_curves.png')
    plt.savefig(loss_accuracy_path, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"损失和准确率曲线已保存: {loss_accuracy_path}")
    
    # 2. 单独的学习率曲线图
    plt.figure(figsize=(10, 6))
    plt.plot(epochs, learning_rates, color='tab:green', linewidth=2, marker='o', markersize=3)
    plt.xlabel('轮次', fontsize=12)
    plt.ylabel('学习率', fontsize=12)
    plt.title('学习率调度器', fontsize=14, fontweight='bold')
    plt.grid(True, alpha=0.3)
    plt.yscale('log')  # 使用对数刻度显示学习率
    plt.tight_layout()
    
    # 保存学习率图表
    lr_path = os.path.join(save_dir, 'learning_rate_curve.png')
    plt.savefig(lr_path, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"学习率曲线已保存: {lr_path}")
    
    # 3. 综合训练摘要图（2x2 子图）
    fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(15, 12))
    
    # 子图1: 损失曲线
    ax1.plot(epochs, losses, color='tab:red', linewidth=2)
    ax1.set_title('训练损失', fontweight='bold')
    ax1.set_xlabel('轮次')
    ax1.set_ylabel('损失')
    ax1.grid(True, alpha=0.3)
    
    # 子图2: 准确率曲线
    ax2.plot(epochs, accuracies, color='tab:blue', linewidth=2)
    ax2.set_title('动作准确率', fontweight='bold')
    ax2.set_xlabel('轮次')
    ax2.set_ylabel('准确率')
    ax2.grid(True, alpha=0.3)
    
    # 子图3: 学习率曲线
    ax3.plot(epochs, learning_rates, color='tab:green', linewidth=2, marker='o', markersize=2)
    ax3.set_title('学习率调度器', fontweight='bold')
    ax3.set_xlabel('轮次')
    ax3.set_ylabel('学习率')
    ax3.set_yscale('log')
    ax3.grid(True, alpha=0.3)
    
    # 子图4: 训练统计信息
    ax4.axis('off')
    stats_text = f"""训练数据:  

        总轮次: {len(epochs)}
        最终损失: {losses[-1]:.6f}
        最终准确率: {accuracies[-1]:.4f}
        最佳准确率: {max(accuracies):.4f}
        初始学习率: {learning_rates[0]:.2e}
        最终学习率: {learning_rates[-1]:.2e}

        损失降低: {((losses[0] - losses[-1]) / losses[0] * 100):.2f}%
        准确率提升: {((accuracies[-1] - accuracies[0]) / accuracies[0] * 100):.2f}%
    """
    ax4.text(0.2, 0.5, stats_text, fontsize=20, verticalalignment='center',
             bbox=dict(boxstyle="round,pad=0.3", facecolor="lightgray", alpha=0.5))
    
    plt.suptitle('监督学习训练总结', fontsize=16, fontweight='bold')
    plt.tight_layout()
    
    # 保存综合摘要图
    summary_path = os.path.join(save_dir, 'training_summary.png')
    plt.savefig(summary_path, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"训练摘要图已保存: {summary_path}")
    
    return {
        'loss_accuracy_path': loss_accuracy_path,
        'lr_path': lr_path,
        'summary_path': summary_path
    }


def plot_reinforcement_learning_curves(
    episode_rewards, 
    actor_losses, 
    critic_losses, 
    q_values_stats, 
    episode_lengths=None,
    individual_rewards=None,
    exploration_noise_history=None,
    learning_rates_history=None,
    save_dir=None,
    window_size=10
):
    """
    绘制强化学习训练曲线
    
    Args:
        episode_rewards: 每个episode的总奖励列表
        actor_losses: Actor损失列表（可能包含None值）
        critic_losses: Critic损失列表
        q_values_stats: Q值统计信息列表，每个元素是包含q_mean等键的字典
        episode_lengths: 每个episode的步数列表（可选）
        individual_rewards: 各智能体单独奖励列表（可选）
        exploration_noise_history: 探索噪声历史（可选）
        learning_rates_history: 学习率历史（可选）
        save_dir: 图表保存目录
        window_size: 滑动窗口大小，用于计算移动平均
    """
    # 解决OpenMP运行时冲突问题
    import os
    os.environ['KMP_DUPLICATE_LIB_OK'] = 'TRUE'
    
    # 使用非交互式后端避免显示相关问题
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    
    plt.style.use('default')
    plt.rcParams['font.sans-serif']=['Microsoft YaHei']
    plt.rcParams['axes.unicode_minus']=False  # 解决负号显示问题
    if save_dir:
        os.makedirs(save_dir, exist_ok=True)
    
    episodes = range(1, len(episode_rewards) + 1)
    
    # 计算移动平均
    def moving_average(data, window):
        if len(data) < window:
            return data
        return [np.mean(data[max(0, i-window+1):i+1]) for i in range(len(data))]
    
    reward_ma = moving_average(episode_rewards, window_size)
    
    # 处理包含None的损失数据
    def filter_none_values(data):
        return [(i, v) for i, v in enumerate(data) if v is not None]
    
    # 主仪表板（2x2网格）
    fig, axes = plt.subplots(2, 2, figsize=(16, 12))
    # 左上：Episode Rewards
    ax1 = axes[0, 0]
    ax1.plot(episodes, episode_rewards, alpha=0.3, color='lightblue', label='原始奖励')
    ax1.plot(episodes, reward_ma, color='blue', linewidth=2, label=f'{window_size}-轮次移动平均')
    ax1.set_title('轮次奖励', fontweight='bold', fontsize=14)
    ax1.set_xlabel('轮次')
    ax1.set_ylabel('总奖励')
    ax1.grid(True, alpha=0.3)
    ax1.legend()
    
    # 右上：Loss Curves
    ax2 = axes[0, 1]
    
    # 绘制Critic损失
    if critic_losses:
        critic_episodes, critic_vals = zip(*filter_none_values(critic_losses))
        if critic_vals:
            ax2.plot([episodes[i] for i in critic_episodes], critic_vals, 
                    color='red', linewidth=2, label='评论家网络损失', alpha=0.8)
    
    # 绘制Actor损失
    if actor_losses:
        actor_episodes, actor_vals = zip(*filter_none_values(actor_losses))
        if actor_vals:
            ax2.plot([episodes[i] for i in actor_episodes], actor_vals, 
                    color='green', linewidth=2, label='演员网络损失', alpha=0.8)
    
    ax2.set_title('训练损失', fontweight='bold', fontsize=14)
    ax2.set_xlabel('轮次')
    ax2.set_ylabel('损失')
    ax2.grid(True, alpha=0.3)
    ax2.legend()
    ax2.set_yscale('log')  # 使用对数刻度
    
    # 左下：Q Values
    ax3 = axes[1, 0]
    if q_values_stats:
        # 处理Q值数据可能比episode数据少的情况
        q_means = []
        q_mins = []
        q_maxs = []
        q_episodes = []
        
        for i, stat in enumerate(q_values_stats):
            if stat:
                # 计算对应的episode索引（假设Q值按某种间隔记录）
                episode_idx = min(i * len(episodes) // len(q_values_stats), len(episodes) - 1)
                q_episodes.append(episodes[episode_idx])
                
                # 如果没有q_mean，则用q1_mean和q2_mean的平均值
                if 'q_mean' in stat:
                    q_means.append(stat['q_mean'])
                elif 'q1_mean' in stat and 'q2_mean' in stat:
                    q_means.append((stat['q1_mean'] + stat['q2_mean']) / 2)
                else:
                    q_means.append(0)
                
                q_mins.append(stat.get('q_min', 0))
                q_maxs.append(stat.get('q_max', 0))
        
        if q_means and q_episodes:
            ax3.plot(q_episodes, q_means, color='purple', linewidth=2, label='Q值均值')
            if q_mins and q_maxs:
                ax3.fill_between(q_episodes, q_mins, q_maxs, alpha=0.2, color='purple', label='Q值范围')
            ax3.set_title('Q值数据', fontweight='bold', fontsize=14)
            ax3.set_xlabel('轮次')
            ax3.set_ylabel('Q值')
            ax3.grid(True, alpha=0.3)
            ax3.legend()
        else:
            ax3.text(0.5, 0.5, 'Q值数据格式错误', ha='center', va='center', transform=ax3.transAxes)
            ax3.set_title('Q Values Statistics', fontweight='bold', fontsize=14)
    else:
        ax3.text(0.5, 0.5, 'Q值数据不可用', ha='center', va='center', transform=ax3.transAxes)
        ax3.set_title('Q Values Statistics', fontweight='bold', fontsize=14)
    
    # 右下：学习率或其他指标
    ax4 = axes[1, 1]
    if learning_rates_history and len(learning_rates_history) > 1:
        ax4.plot(episodes, learning_rates_history, color='orange', linewidth=2, marker='o', markersize=3)
        ax4.set_title('学习率调度', fontweight='bold', fontsize=14)
        ax4.set_xlabel('轮次')
        ax4.set_ylabel('学习率')
        ax4.set_yscale('log')
        ax4.grid(True, alpha=0.3)
    elif episode_lengths:
        ax4.plot(episodes, episode_lengths, color='brown', linewidth=2, alpha=0.7)
        ax4.set_title('每轮长度', fontweight='bold', fontsize=14)
        ax4.set_xlabel('轮次')
        ax4.set_ylabel('步数')
        ax4.grid(True, alpha=0.3)
    else:
        # 显示训练统计信息
        ax4.axis('off')
        if episode_rewards:
            stats_text = f"""强化学习训练统计:

    总Episodes: {len(episodes)}
    最终总奖励: {episode_rewards[-1]:.2f}
    最高总奖励: {max(episode_rewards):.2f}
    平均总奖励: {np.mean(episode_rewards):.2f}

    最近{window_size}期平均: {reward_ma[-1]:.2f}

    奖励改善: {((reward_ma[-1] - reward_ma[0]) / abs(reward_ma[0]) * 100) if reward_ma[0] != 0 else 0:.1f}%
            """
            ax4.text(0.1, 0.5, stats_text, fontsize=11, verticalalignment='center',
                    bbox=dict(boxstyle="round,pad=0.3", facecolor="lightgray", alpha=0.5))
    
    plt.suptitle('强化学习训练监控面板', fontsize=16, fontweight='bold')
    plt.tight_layout()
    
    if save_dir:
        dashboard_path = os.path.join(save_dir, 'rl_training_dashboard.png')
        plt.savefig(dashboard_path, dpi=300, bbox_inches='tight')
        plt.close()
        print(f"强化学习训练面板已保存: {dashboard_path}")
        return dashboard_path
    else:
        plt.show()
        return None


def plot_individual_agent_rewards(individual_rewards, save_dir=None, window_size=10):
    """
    绘制各智能体单独的奖励曲线
    
    Args:
        individual_rewards: 各智能体奖励数据，形状为(episodes, num_agents)
        save_dir: 图表保存目录
        window_size: 滑动窗口大小
    """
    if not individual_rewards:
        return None
        
    # 解决OpenMP运行时冲突问题
    import os
    os.environ['KMP_DUPLICATE_LIB_OK'] = 'TRUE'
    
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    
    individual_rewards = np.array(individual_rewards)
    if len(individual_rewards.shape) != 2:
        return None
        
    num_episodes, num_agents = individual_rewards.shape
    episodes = range(1, num_episodes + 1)
    
    colors = ['blue', 'red', 'green', 'orange', 'purple', 'brown', 'pink', 'gray']
    
    fig, axes = plt.subplots(2, 1, figsize=(14, 10))
    plt.rcParams['font.sans-serif']=['Microsoft YaHei']
    plt.rcParams['axes.unicode_minus']=False  # 解决负号显示问题
    # 上图：原始奖励曲线
    ax1 = axes[0]
    for agent_id in range(num_agents):
        color = colors[agent_id % len(colors)]
        agent_rewards = individual_rewards[:, agent_id]
        ax1.plot(episodes, agent_rewards, color=color, alpha=0.7, linewidth=1.5, 
                label=f'智能体{agent_id+1}')
    
    ax1.set_title('各智能体奖励曲线', fontweight='bold', fontsize=14)
    ax1.set_xlabel('轮次')
    ax1.set_ylabel('奖励')
    ax1.grid(True, alpha=0.3)
    ax1.legend()
    
    # 下图：移动平均奖励曲线
    ax2 = axes[1]
    def moving_average(data, window):
        if len(data) < window:
            return data
        return [np.mean(data[max(0, i-window+1):i+1]) for i in range(len(data))]
    
    for agent_id in range(num_agents):
        color = colors[agent_id % len(colors)]
        agent_rewards = individual_rewards[:, agent_id]
        agent_ma = moving_average(agent_rewards, window_size)
        ax2.plot(episodes, agent_ma, color=color, linewidth=2, 
                label=f'智能体{agent_id+1} ({window_size}期均值)')
    
    ax2.set_title(f'各智能体奖励曲线 - {window_size}期移动平均', fontweight='bold', fontsize=14)
    ax2.set_xlabel('轮次')
    ax2.set_ylabel('移动平均奖励')
    ax2.grid(True, alpha=0.3)
    ax2.legend()
    
    plt.tight_layout()
    
    if save_dir:
        os.makedirs(save_dir, exist_ok=True)
        agent_rewards_path = os.path.join(save_dir, 'individual_agent_rewards.png')
        plt.savefig(agent_rewards_path, dpi=300, bbox_inches='tight')
        plt.close()
        print(f"各智能体奖励曲线已保存: {agent_rewards_path}")
        return agent_rewards_path
    else:
        plt.show()
        return None


def plot_q_value_analysis(q_values_stats, save_dir=None):
    """
    绘制详细的Q值分析图表
    
    Args:
        q_values_stats: Q值统计信息列表
        save_dir: 图表保存目录
    """
    if not q_values_stats or not any(q_values_stats):
        return None
    
    # 解决OpenMP运行时冲突问题
    import os
    os.environ['KMP_DUPLICATE_LIB_OK'] = 'TRUE'
    
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    
    episodes = range(1, len(q_values_stats) + 1)
    
    # 提取各项统计数据
    q1_means = [stat.get('q1_mean', 0) if stat else 0 for stat in q_values_stats]
    q2_means = [stat.get('q2_mean', 0) if stat else 0 for stat in q_values_stats]
    q1_stds = [stat.get('q1_std', 0) if stat else 0 for stat in q_values_stats]
    q2_stds = [stat.get('q2_std', 0) if stat else 0 for stat in q_values_stats]
    q_mins = [stat.get('q_min', 0) if stat else 0 for stat in q_values_stats]
    q_maxs = [stat.get('q_max', 0) if stat else 0 for stat in q_values_stats]
    
    fig, axes = plt.subplots(2, 2, figsize=(16, 12))
    
    plt.rcParams['font.sans-serif']=['Microsoft YaHei']#字体切换微软雅黑
    plt.rcParams['axes.unicode_minus']=False  # 解决负号显示问题

    # 左上：Q1和Q2均值对比
    ax1 = axes[0, 0]
    ax1.plot(episodes, q1_means, color='red', linewidth=2, label='Q1 网络', alpha=0.8)
    ax1.plot(episodes, q2_means, color='blue', linewidth=2, label='Q2 网络', alpha=0.8)
    ax1.set_title('Q网络均值对比', fontweight='bold', fontsize=14)
    ax1.set_xlabel('轮次')
    ax1.set_ylabel('Q值平均值')
    ax1.grid(True, alpha=0.3)
    ax1.legend()
    
    # 右上：Q值标准差
    ax2 = axes[0, 1]
    ax2.plot(episodes, q1_stds, color='red', linewidth=2, label='Q1 标准差', alpha=0.8)
    ax2.plot(episodes, q2_stds, color='blue', linewidth=2, label='Q2 标准差', alpha=0.8)
    ax2.set_title('Q值标准差', fontweight='bold', fontsize=14)
    ax2.set_xlabel('轮次')
    ax2.set_ylabel('Q值标准差')
    ax2.grid(True, alpha=0.3)
    ax2.legend()
    
    # 左下：Q值范围
    ax3 = axes[1, 0]
    q_means = [(q1 + q2) / 2 for q1, q2 in zip(q1_means, q2_means)]
    ax3.plot(episodes, q_means, color='purple', linewidth=2, label='Q均值')
    ax3.fill_between(episodes, q_mins, q_maxs, alpha=0.3, color='purple', label='Q值范围')
    ax3.set_title('Q值范围分析', fontweight='bold', fontsize=14)
    ax3.set_xlabel('轮次')
    ax3.set_ylabel('Q值')
    ax3.grid(True, alpha=0.3)
    ax3.legend()
    
    # 右下：Q值收敛分析
    ax4 = axes[1, 1]
    q_diff = [abs(q1 - q2) for q1, q2 in zip(q1_means, q2_means)]
    ax4.plot(episodes, q_diff, color='orange', linewidth=2, label='|Q1 - Q2|')
    ax4.set_title('双Q网络差异（收敛性指标）', fontweight='bold', fontsize=14)
    ax4.set_xlabel('轮次')
    ax4.set_ylabel('|Q1 - Q2|')
    ax4.grid(True, alpha=0.3)
    ax4.legend()
    
    plt.suptitle('Q值详细分析', fontsize=16, fontweight='bold')
    plt.tight_layout()
    
    if save_dir:
        os.makedirs(save_dir, exist_ok=True)
        q_analysis_path = os.path.join(save_dir, 'q_value_analysis.png')
        plt.savefig(q_analysis_path, dpi=300, bbox_inches='tight')
        plt.close()
        print(f"Q值分析图表已保存: {q_analysis_path}")
        return q_analysis_path
    else:
        plt.show()
        return None
import socket
import json
from typing import Dict, Any, List
from datetime import datetime
class RemoteDataSender:
    """主项目端的数据发送客户端
    
    用于连接远程板卡的TCP服务器并发送战术数据
    """
    
    def __init__(self, remote_host: str = "192.168.1.100", remote_port: int = 9001):
        """初始化发送客户端
        
        Args:
            remote_host: 远程板卡的IP地址
            remote_port: 远程板卡的TCP服务器端口（默认9001）
        """
        self.host = remote_host
        self.port = remote_port
        self.socket = None
        self.connected = False
        
    def connect(self) -> bool:
        """连接到远程板卡
        
        Returns:
            bool: 连接是否成功
        """
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.settimeout(10.0)
            self.socket.connect((self.host, self.port))
            self.connected = True
            print(f"✓ 已连接到远程ui {self.host}:{self.port}")
            return True
        except Exception as e:
            print(f"✗ 连接远程ui失败: {e}")
            self.connected = False
            return False
    
    def disconnect(self):
        """断开与远程板卡的连接"""
        if self.socket:
            try:
                self.socket.close()
                print("✓ 已断开与远程板卡的连接")
            except:
                pass
            self.socket = None
        self.connected = False
    
    def send_data(self, data: Dict[str, Any]) -> bool:
        """发送数据到远程板卡
        
        Args:
            data: 要发送的数据字典
            
        Returns:
            bool: 发送是否成功
        """
        if not self.connected or not self.socket:
            print("✗ 未连接到远程板卡")
            return False
        
        try:
            # 将数据转换为JSON格式，以换行符结尾
            json_data = json.dumps(data, ensure_ascii=False)
            json_bytes = (json_data + '\n').encode('utf-8')
            
            # 发送数据
            self.socket.sendall(json_bytes)
            return True
        except Exception as e:
            print(f"✗ 发送数据失败: {e}")
            self.connected = False
            return False
    
    def send_tactical_data(self, 
                          enemy_info: List[Dict] = None,
                          ally_info: List[Dict] = None,
                          self_info: Dict = None,
                          status_message: str = "",
                          action_message: str = "") -> bool:
        """发送战术数据（便捷方法）
        
        Args:
            enemy_info: 敌方信息列表
            ally_info: 友方信息列表
            self_info: 自身信息
            status_message: 状态消息（string_1）
            action_message: 动作消息（string_2）
            
        Returns:
            bool: 发送是否成功
        """
        data = {
            "enemy_info": enemy_info or [],
            "ally_info": ally_info or [],
            "self_info": self_info or {},
            "string_1": status_message,
            "string_2": action_message,
            "timestamp": datetime.now().isoformat()
        }
        
        return self.send_data(data)
from pathlib import Path
def log_data_to_jsonl(data: dict, filepath: str = "data_log.jsonl"):
    """
    将数据追加到JSONL文件中（每行一个JSON，更高效）
    
    Args:
        data: 要记录的数据字典
        filepath: JSONL文件路径
    """
    # 添加时间戳
    data_with_time = data.copy()
    data_with_time['timestamp'] = datetime.now().isoformat()
    
    filepath = Path(filepath)
    filepath.parent.mkdir(parents=True, exist_ok=True)
    
    # 追加模式写入（不需要读取整个文件）
    with open(filepath, 'a', encoding='utf-8') as f:
        f.write(json.dumps(data_with_time, ensure_ascii=False) + '\n')

import socket
import struct
import numpy as np
import json
import time
from typing import List, Union
from dataclasses import dataclass

@dataclass
class OutputLayer:
    """
    表示 NPU 推理的单层输出的数据实体。
    在简化协议中，这代表了后处理后的结果。
    """
    layer_id: int
    data: np.ndarray  # 重塑后的 numpy 数组，方便使用
    original_1d_data: np.ndarray  # 原始一维 numpy 数组，方便保存到文件
    width: int
    height: int
    channel: int
    shape_str: str  # 形状字符串，例如 "CxHxW"

class FloatArrayTCPClient:
    """
    一个用于向服务器发送 float32 数组并接收 NPU 推理结果的 TCP 客户端。
    已适配简化的服务器端协议，仅接收后处理后的结果数据。
    """

    def __init__(self, host, port):
        self.host = host
        self.port = port
        self.socket = None
        # 定义预期的四个输入维度，用于数据验证。
        self.expected_input_dims = [
            (1, 128),  # Input 1: 128 元素
            (1, 128),  # Input 2: 128 元素
            (1, 12),  # Input 3: 12 元素
            (1, 3),  # Input 4: 3 元素
        ]

    def connect(self):
        """
        建立与指定主机和端口的 TCP 连接。
        成功连接返回 True，否则返回 False。
        """
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            # 设置一个合理的超时时间，防止长时间阻塞
            self.socket.settimeout(5)
            self.socket.connect((self.host, self.port))
            print(f"成功连接到 {self.host}:{self.port}")
            # 连接成功后取消超时设置，让 _recv_all 处理超时/断开
            self.socket.settimeout(None)
            return True
        except ConnectionRefusedError:
            print(f"连接失败：请确保服务器在 {self.host}:{self.port} 运行。")
            self.socket = None
            return False
        except socket.timeout:
            print(f"连接超时：无法在规定时间内连接到 {self.host}:{self.port}。")
            self.socket = None
            return False
        except Exception as e:
            print(f"连接时发生错误: {e}")
            self.socket = None
            return False

    def send_float_array_and_receive_results(self, input_arrays: List[np.ndarray]) -> Union[
        tuple[List[OutputLayer], float], tuple[None, None]]:
        """
        向服务器发送浮点数数组列表并接收后处理结果。

        服务器简化协议接收步骤：
        1. 接收 4 字节：后处理结果的元素总数 (N, 期望值 12)。
        2. 接收 N * 4 字节：N 个 float32 数据。

        参数:
            input_arrays (list[np.ndarray]): 要发送的输入浮点数数组列表。
        返回:
            tuple[list[OutputLayer], float]: 包含单个后处理结果的 OutputLayer 实体列表和**核心处理时间（毫秒）**。
                                            如果发生错误，返回 (None, None)。
        """
        if not self.socket:
            print("未连接到服务器。")
            return None, None

        # 1. 输入数据数量验证 (保持不变)
        expected_input_count = len(self.expected_input_dims)
        if len(input_arrays) != expected_input_count:
            print(f"错误：输入数组数量不匹配（期望 {expected_input_count}，实际 {len(input_arrays)}）。")
            return None, None

        # 2. 详细验证每个数组的类型和大小 (保持不变)
        for i, (arr, expected_shape) in enumerate(zip(input_arrays, self.expected_input_dims)):
            expected_total_elements = np.prod(expected_shape)
            if arr.dtype != np.float32:
                print(f"错误：输入数组 {i + 1} 必须是 float32 类型（实际 {arr.dtype}）。")
                return None, None
            if arr.size != expected_total_elements:
                print(f"错误：输入数组 {i + 1} 大小不匹配（期望 {expected_total_elements}，实际 {arr.size}）。")
                return None, None

        output_layers = []

        # 核心处理计时: 从发送数据开始到接收结果完成
        core_start_time = time.time()

        try:
            # --- 步骤 1: 发送总输入数量 (4 字节, 大端) ---
            total_inputs = len(input_arrays)
            self.socket.sendall(struct.pack('!I', total_inputs))
            #print(f"发送总输入数量: {total_inputs}")

            # --- 步骤 2: 循环发送每个输入：[长度 I_n] [数据 D_n] ---
            for i, float_array in enumerate(input_arrays):
                flat_array = float_array.flatten()
                array_len = flat_array.size

                len_bytes = struct.pack('!I', array_len)
                # 确保转换为 big-endian float32 字节
                float_bytes = flat_array.astype('>f4').tobytes()

                full_data = len_bytes + float_bytes
                self.socket.sendall(full_data)
                #print(f"  发送了输入 {i + 1} 的 {array_len} 个 FLOAT 数据 ({len(full_data)} 字节)。")

            # --- 步骤 3: 接收后处理结果的元素总数 (4 字节, 大端) ---
            received_len_bytes = self._recv_all(4)
            if not received_len_bytes:
                print("未接收到结果元素总数，服务器可能已断开连接。")
                return None, None

            post_processed_len = struct.unpack('!I', received_len_bytes)[0]
            #print(f"接收到后处理结果元素总数: {post_processed_len}")

            if post_processed_len == 0:
                print("服务器返回了空的后处理结果 (元素总数为0)。")
                return [], 0.0

            # 期望值是 12。如果不是 12，可能是协议错误
            if post_processed_len != 12:
                print(f"警告: 接收到的元素总数是 {post_processed_len}，但期望是 12。")

            # --- 步骤 4: 接收数据 ---
            expected_layer_bytes = post_processed_len * 4
            received_data_bytes = self._recv_all(expected_layer_bytes)

            if not received_data_bytes:
                print(f"未接收到 {post_processed_len} 个元素的完整数据。")
                return None, None

            # --- 核心处理计时结束 ---
            core_end_time = time.time()
            core_elapsed_time_ms = (core_end_time - core_start_time) * 1000  # 转换为毫秒
            #print(f"核心处理时间（发送数据、推理和接收结果）: {core_elapsed_time_ms:.4f} 毫秒 (ms)")

            # 将接收到的字节转换为 numpy 数组（大端 float32），无需进一步重塑
            original_1d_data = np.frombuffer(received_data_bytes, dtype='>f4')

            # 创建 OutputLayer 实体，以匹配主工作流的返回类型
            output_width = post_processed_len
            output_height = 1
            output_channel = 1

            reshaped_data = original_1d_data.reshape((post_processed_len,))
            original_shape_str = f"{output_channel}x{output_height}x{output_width} (Post-Processed)"

            output_layers.append(OutputLayer(
                layer_id=0,  # 只有一个输出结果，ID 设为 0
                data=reshaped_data,
                original_1d_data=original_1d_data,
                width=output_width,
                height=output_height,
                channel=output_channel,
                shape_str=original_shape_str
            ))

            #print("\n后处理结果已成功接收。")
            # 返回 OutputLayer 列表和核心处理时间（毫秒）
            return output_layers, core_elapsed_time_ms

        except Exception as e:
            print(f"通信时发生错误: {e}")
            return None, None  # 发生错误时返回 (None, None)

    def _recv_all(self, n_bytes):
        """
        辅助函数，确保从套接字接收到所有 n_bytes。
        """
        data = b''
        try:
            while len(data) < n_bytes:
                # 尝试接收剩余字节
                packet = self.socket.recv(n_bytes - len(data))
                if not packet:
                    # 服务器断开连接或没有更多数据
                    print(f"警告: 提前断开连接，预期 {n_bytes} 字节，仅接收到 {len(data)} 字节。")
                    return None
                data += packet
            return data
        except socket.timeout:
            print("接收数据时操作超时。")
            return None
        except Exception as e:
            print(f"接收数据时发生错误: {e}")
            return None

    def close(self):
        """
        关闭 TCP 连接。
        """
        if self.socket:
            self.socket.close()
            print("连接已关闭。")
            self.socket = None

# --- 用于主推理工作流的函数 (已修改以处理新的返回类型) ---
def main_inference_workflow(host: str, port: int, input_arrays: List[np.ndarray], extract_array: bool = False) -> Union[
    List[OutputLayer], List[np.ndarray], None]:
    """
    封装了整个 NPU 推理工作流：连接、发送数据、接收结果、关闭连接。
    计算并打印核心处理时间（发送数据、推理、接收结果）和总耗时（从连接开始到连接关闭），单位均为毫秒。
    """
    # 记录总开始时间（从连接开始）
    total_start_time = time.time()

    client = FloatArrayTCPClient(host, port)
    output_layers = None
    core_elapsed_time_ms = None

    if client.connect():
        try:
            # 发送浮点数数组列表并接收结果，返回 (OutputLayer 实体列表, 核心处理时间_ms)
            output_data_tuple = client.send_float_array_and_receive_results(input_arrays)

            if output_data_tuple is not None:
                output_layers, core_elapsed_time_ms = output_data_tuple

        finally:
            client.close()  # 无论成功失败，都关闭连接

        # 记录总结束时间
        total_end_time = time.time()
        # 转换为毫秒
        total_elapsed_time_ms = (total_end_time - total_start_time) * 1000
        #print(f"\n总耗时 (从连接开始到连接关闭): {total_elapsed_time_ms:.4f} 毫秒 (ms)")

        # 打印核心时间（已在 send_float_array_and_receive_results 中打印）
        if core_elapsed_time_ms is not None:
            pass

        if output_layers is not None and output_layers != []:
            # print("\n--- NPU 推理结果 (后处理结果) ---")
            # for layer_entity in output_layers:
            #     # 打印接收到的后处理结果（只有一个层，ID 为 0）
            #     print(
            #         f"--- 输出层 {layer_entity.layer_id} (形状: {layer_entity.data.shape}, "
            #         f"元素总数: {len(layer_entity.original_1d_data)}) ---"
            #     )

            #     # 限制打印长度以保持输出简洁
            #     if len(layer_entity.original_1d_data) > 200:
            #         print("前 10 个元素:", layer_entity.data.flatten()[:10])
            #         print("...", "后 10 个元素:", layer_entity.data.flatten()[-10:])
            #     else:
            #         print(layer_entity.data)

            #     print("-" * 30)

            # 根据extract_array参数决定返回什么
            if extract_array:
                return [layer.data for layer in output_layers]  # 返回所有输出层的数据数组列表

            return output_layers  # 返回 OutputLayer 实体列表
        elif output_layers == []:
            print("推理结果为空。")
            return None
        else:
            print("未能获取推理结果。")
            return None
    else:
        print("未能建立连接，请检查服务器状态和配置。")
        return None
from typing import Optional
import queue
    
class TcpReceiver:
    """TCP接收服务器，用于接收智能体操作命令"""
    
    def __init__(self, host: str = "127.0.0.1", port: int = 9002):
        """初始化TCP接收服务器
        
        参数:
            host: 监听地址
            port: 监听端口
        """
        self.host = host
        self.port = port
        self.server_socket: Optional[socket.socket] = None
        self.running = False
        # 添加线程安全的数据队列，用于传递接收到的数据给主线程
        self.data_queue = queue.Queue(maxsize=100)  # 限制队列大小避免内存溢出
        
    def start(self):
        """启动TCP服务器"""
        try:
            # 创建TCP socket
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind((self.host, self.port))
            self.server_socket.listen(5)
            self.running = True
            
            print("=" * 60)
            print(f"TCP接收服务器已启动")
            print(f"监听地址: {self.host}:{self.port}")
            print(f"启动时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print("=" * 60)
            print("等待客户端连接...")
            print("按 Ctrl+C 停止服务器\n")
            
            while self.running:
                try:
                    # 接受客户端连接
                    self.server_socket.settimeout(1.0)  # 设置超时以便检查 running 状态
                    client_socket, client_address = self.server_socket.accept()
                    print(f"✓ 新客户端已连接: {client_address[0]}:{client_address[1]}")
                    
                    # 处理客户端连接（在新线程中处理多个客户端）
                    import threading
                    client_thread = threading.Thread(
                        target=self._handle_client,
                        args=(client_socket, client_address),
                        daemon=True
                    )
                    client_thread.start()
                    
                except socket.timeout:
                    # 超时是正常的，继续循环检查 running 状态
                    continue
                except OSError as e:
                    if self.running:
                        print(f"⚠ 接受连接时出错: {e}")
                    break
                        
        except KeyboardInterrupt:
            print("\n\n正在停止服务器...")
            self.stop()
        except Exception as e:
            print(f"服务器启动失败: {e}")
            self.stop()
    
    def _handle_client(self, client_socket: socket.socket, client_address: tuple):
        """处理客户端连接
        
        参数:
            client_socket: 客户端socket
            client_address: 客户端地址
        """
        client_socket.settimeout(30.0)  # 设置超时，避免长时间阻塞
        
        try:
            buffer = b""
            while self.running:
                try:
                    # 接收数据
                    data = client_socket.recv(4096)
                    if not data:
                        print(f"客户端 {client_address[0]}:{client_address[1]} 断开连接")
                        break
                    
                    # 添加到缓冲区
                    buffer += data
                    
                    # 按行处理数据（JSON数据以\n结尾）
                    while b"\n" in buffer:
                        line, buffer = buffer.split(b"\n", 1)
                        line = line.strip().rstrip(b"\r")
                        
                        if not line:
                            continue
                        
                        try:
                            # 解析JSON
                            json_str = line.decode('utf-8', errors='ignore')
                            json_data = json.loads(json_str)
                            
                            # 将数据放入队列供主线程使用
                            try:
                                self.data_queue.put_nowait(json_data)
                            except queue.Full:
                                # 队列已满，移除最旧的数据
                                try:
                                    self.data_queue.get_nowait()
                                except queue.Empty:
                                    pass
                                self.data_queue.put_nowait(json_data)
                            
                            # 打印接收到的数据
                            self._print_received_data(json_data, client_address)
                            
                        except json.JSONDecodeError as e:
                            print(f"JSON解析失败: {e}")
                            print(f"   原始数据: {line.decode('utf-8', errors='ignore')}")
                        except Exception as e:
                            print(f"处理数据时出错: {e}")
                            
                except socket.timeout:
                    # 超时后检查连接是否还在
                    continue
                except OSError as e:
                    print(f"接收数据时出错: {e}")
                    break
                    
        except Exception as e:
            print(f"处理客户端 {client_address} 时出错: {e}")
        finally:
            try:
                client_socket.close()
            except:
                pass
    
    def _print_received_data(self, data: dict, client_address: tuple):
        """格式化打印接收到的数据
        
        参数:
            data: JSON数据字典
            client_address: 客户端地址
        """
        timestamp = datetime.now().strftime("%H:%M:%S")
        client_info = f"{client_address[0]}:{client_address[1]}"
        
        print(f"\n[{timestamp}] 收到来自 {client_info} 的数据:")
        print("-" * 60)
        
        # 格式化显示每个字段
        fields = {
            "radar_switch": "雷达开关",
            "launch_permission": "发射权限",
            "speed": "速度",
            "direction": "方向",
            "height": "高度"
        }
        
        # 显示所有字段
        for key, label in fields.items():
            value = data.get(key, "N/A")
            # 根据值设置显示格式
            if value == -1:
                value_str = "  -  (未操作)"
            elif value == 0:
                value_str = f"  {value} (关闭/禁止/减速/向右/下降)"
            elif value == 1:
                value_str = f"  {value} (开启/允许/加速/向左/上升)"
            else:
                value_str = f"  {value}"
            
            print(f"  {label:20s}: {value_str}")
        
        # 显示JSON原始数据
        json_str = json.dumps(data, ensure_ascii=False, indent=2)
        print(f"\n  原始JSON:")
        for line in json_str.split('\n'):
            print(f"    {line}")
        
        print("-" * 60)
    
    def stop(self):
        """停止TCP服务器"""
        self.running = False
        if self.server_socket:
            try:
                self.server_socket.close()
            except:
                pass
        print("服务器已停止")
