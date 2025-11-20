"""
调试监督学习数据的脚本
检查数据范围和分布
"""
import numpy as np
import pickle
from utils import get_supervised_data

def debug_supervised_data():
    """调试监督学习数据"""
    print("=== 调试监督学习数据 ===")
    
    try:
        # 加载数据
        obs_data, action_data, prev_action_data, reward_data = get_supervised_data(
            expert_data_path="global_dataset/processed_global_dataset.pkl",
            obs_padding_dim=128,
            num_agents=2,
            action_dim_per_agent=3,
        )
        
        print("\n数据基本信息:")
        print(f"obs_data 形状: {obs_data.shape}")
        print(f"action_data 形状: {action_data.shape}")
        print(f"prev_action_data 形状: {prev_action_data.shape}")
        print(f"reward_data 形状: {reward_data.shape}")
        
        print("\naction_data 分析:")
        print(f"最小值: {np.min(action_data)}")
        print(f"最大值: {np.max(action_data)}")
        print(f"平均值: {np.mean(action_data)}")
        print(f"标准差: {np.std(action_data)}")
        print(f"是否在[0,1]范围内: {np.all((action_data >= 0) & (action_data <= 1))}")
        
        print("\naction_data 每个维度的统计:")
        for i in range(action_data.shape[1]):
            print(f"维度 {i}: min={np.min(action_data[:, i]):.4f}, max={np.max(action_data[:, i]):.4f}, mean={np.mean(action_data[:, i]):.4f}")
        
        print("\nprev_action_data 分析:")
        print(f"最小值: {np.min(prev_action_data)}")
        print(f"最大值: {np.max(prev_action_data)}")
        print(f"是否在[0,1]范围内: {np.all((prev_action_data >= 0) & (prev_action_data <= 1))}")
        
        print("\nreward_data 分析:")
        print(f"最小值: {np.min(reward_data)}")
        print(f"最大值: {np.max(reward_data)}")
        print(f"平均值: {np.mean(reward_data)}")
        
        # 检查是否有二进制特征
        unique_values = np.unique(action_data)
        print(f"\naction_data 唯一值数量: {len(unique_values)}")
        print(f"前10个唯一值: {unique_values[:10]}")
        
        # 检查是否主要是0和1
        binary_mask = (action_data == 0) | (action_data == 1)
        binary_ratio = np.mean(binary_mask)
        print(f"二进制值(0或1)的比例: {binary_ratio:.4f}")
        
        return obs_data, action_data, prev_action_data, reward_data
        
    except Exception as e:
        print(f"加载数据时出错: {e}")
        return None, None, None, None

if __name__ == "__main__":
    debug_supervised_data()
