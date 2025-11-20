"""
修复监督学习数据 - 将动作值从 [-1, 1] 转换到 [0, 1]
"""
import numpy as np
import pickle

def normalize_action_data(input_path, output_path):
    """
    将动作数据从 [-1, 1] 范围转换到 [0, 1] 范围
    """
    print("加载原始数据...")
    with open(input_path, 'rb') as f:
        data = pickle.load(f)
    
    print(f"处理 {len(data)} 个样本...")
    
    for i, sample in enumerate(data):
        # 处理输出动作
        output_actions = np.array(sample['output_actions'], dtype=np.float32)
        # 从 [-1, 1] 转换到 [0, 1]: (x + 1) / 2
        normalized_actions = (output_actions + 1.0) / 2.0
        sample['output_actions'] = normalized_actions.tolist()
        
        # 处理输入的上一步动作
        input_last_action = np.array(sample['input_last_action'], dtype=np.float32)
        normalized_last_action = (input_last_action + 1.0) / 2.0
        sample['input_last_action'] = normalized_last_action.tolist()
    
    print(f"保存标准化数据到 {output_path}...")
    with open(output_path, 'wb') as f:
        pickle.dump(data, f)
    
    print("数据标准化完成！")
    
    # 验证结果
    print("\n验证标准化结果...")
    from utils import get_supervised_data
    obs_data, action_data, prev_action_data, reward_data = get_supervised_data(
        expert_data_path=output_path,
        obs_padding_dim=128,
        num_agents=2,
        action_dim_per_agent=3,
    )
    
    print(f"新的action_data范围: [{np.min(action_data):.4f}, {np.max(action_data):.4f}]")
    print(f"是否在[0,1]范围内: {np.all((action_data >= 0) & (action_data <= 1))}")

if __name__ == "__main__":
    normalize_action_data(
        "global_dataset/processed_global_dataset.pkl",
        "global_dataset/normalized_global_dataset.pkl"
    )
