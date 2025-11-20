#!/usr/bin/env python3
"""
全局状态数据集处理脚本
处理 global_state_dataset.pkl 文件，补充坠毁飞机信息并转换为训练格式

功能：
1. 补充坠毁飞机的状态信息，保持数据完整性
2. 转换为神经网络训练所需格式
3. 生成输入-输出对的训练数据

作者：Data Processing Script
版本：1.0
"""

import pickle
import numpy as np
import yaml
import os
import sys
from typing import List, Dict, Any, Tuple, Optional
import logging
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.append(str(project_root))

# 配置日志
log_dir = Path(__file__).parent
log_file = log_dir / 'dataset_processing.log'
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class GlobalDatasetProcessor:
    """全局数据集处理器"""
    
    def __init__(self, config_path: str = "../configs/generators.yaml"):
        """
        初始化处理器
        
        Args:
            config_path: 配置文件路径，用于获取红蓝飞机数量
        """
        self.config = self._load_config(config_path)
        self.blue_count = self.config['generator']['scenario_modifier']['blue_aircraft_nums']
        self.red_count = self.config['generator']['scenario_modifier']['red_aircraft_nums']
        
        logger.info(f"初始化数据处理器 - 蓝方飞机: {self.blue_count}, 红方飞机: {self.red_count}")
        
        # 默认补充值
        self.default_aircraft_values = {
            'position': np.array([-1.0, -1.0]),
            'speed': -1.0,
            'height': -1.0,
            'heading': -1.0,
            'Interceptor_missile_nums': -1,
            'name': ''  # 默认空名称
        }
        
        self.default_enhanced_info = {
            'optimal_targets': -1,
            'max_threat_enemies': -1,
            'optimal_targets_evalThreatValue': 0.0,
            'max_threat_enemies_evalThreatValue': 0.0,
            'friendly_situation_values': 0.0,
            'overall_situation_value': 0.0,
            'max_threat_missiles': (0.0, -1)
        }
        
        self.default_action_values = {
            'speed': -1.0,
            'height': -1.0,
            'heading': -1.0,
            'position': np.array([-1.0, -1.0]),
            'do_maneuver': False,
            'launch_missile': False,
            'use_defense_decision': 0,
            'use_attack_decision': 0,
            'use_support_decision': 0,
            'use_radar_decision': 0
        }
    
    def _load_config(self, config_path: str) -> Dict:
        """加载配置文件"""
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except Exception as e:
            logger.warning(f"无法加载配置文件 {config_path}: {e}")
            return {'blue_agents_count': 2, 'red_agents_count': 2}
    
    def load_raw_data(self, pkl_path: str) -> List[List[Dict]]:
        """
        加载原始pkl数据（支持追加写入的pkl文件）
        
        Args:
            pkl_path: pkl文件路径
            
        Returns:
            原始数据列表，每个元素是一场对局的步骤列表
        """
        try:
            all_episodes = []
            
            with open(pkl_path, 'rb') as f:
                while True:
                    try:
                        # 循环读取直到文件结束
                        episode_data = pickle.load(f)
                        all_episodes.append(episode_data)
                    except EOFError:
                        # 文件读取完毕
                        break
                    except Exception as e:
                        logger.warning(f"读取pkl对象时出错: {e}")
                        break
            
            logger.info(f"成功加载数据文件: {pkl_path}")
            logger.info(f"数据包含 {len(all_episodes)} 场对局")
            
            # 统计总步数
            total_steps = 0
            for episode in all_episodes:
                if isinstance(episode, list):
                    total_steps += len(episode)
                else:
                    total_steps += 1
            
            logger.info(f"总步数: {total_steps}")
            
            return all_episodes
            
        except Exception as e:
            logger.error(f"加载数据文件失败: {e}")
            raise
    
    def complete_crashed_aircraft_info(self, step_data: Dict) -> Dict:
        """
        补充坠毁飞机的信息，保持数据完整性
        
        Args:
            step_data: 单个步骤的数据
            
        Returns:
            补充完整的步骤数据
        """
        completed_data = step_data.copy()
        
        # 获取原始飞机列表（用于建立索引映射）
        original_our_aircrafts = completed_data['state']['raw_state']['our_aircrafts']
        original_enemies = completed_data['state']['raw_state']['enemies']
        
        # 建立原始索引到飞机名称的映射
        original_blue_index_to_name = {}
        for idx, aircraft in enumerate(original_our_aircrafts):
            name = aircraft.get('name', '')
            if name:
                original_blue_index_to_name[idx] = name
        
        original_red_index_to_name = {}
        for idx, enemy in enumerate(original_enemies):
            name = enemy.get('name', '')
            if name:
                original_red_index_to_name[idx] = name
        
        # 补充我方飞机信息
        # 创建按名称索引的飞机字典
        aircraft_dict = {aircraft.get('name', ''): aircraft for aircraft in original_our_aircrafts}
        
        # 重新构建按顺序排列的飞机列表
        ordered_aircrafts = []
        blue_name_to_new_index = {}  # 建立飞机名称到新位置的映射
        for i in range(self.blue_count):
            expected_name = f'blue_{i+1}'
            blue_name_to_new_index[expected_name] = i
            if expected_name in aircraft_dict:
                # 飞机存在，直接添加
                ordered_aircrafts.append(aircraft_dict[expected_name])
            else:
                # 飞机缺失，补充默认值
                missing_aircraft = self.default_aircraft_values.copy()
                missing_aircraft['name'] = expected_name
                ordered_aircrafts.append(missing_aircraft)
        
        # 替换原列表
        completed_data['state']['raw_state']['our_aircrafts'] = ordered_aircrafts
        
        # 补充敌方飞机信息
        # 创建按名称索引的敌方飞机字典
        enemy_dict = {enemy.get('name', ''): enemy for enemy in original_enemies}
        
        # 重新构建按顺序排列的敌方飞机列表
        ordered_enemies = []
        red_name_to_new_index = {}  # 建立敌方飞机名称到新位置的映射
        for i in range(self.red_count):
            expected_name = f'red_{i+1}'
            red_name_to_new_index[expected_name] = i
            if expected_name in enemy_dict:
                # 敌方飞机存在，直接添加
                ordered_enemies.append(enemy_dict[expected_name])
            else:
                # 敌方飞机缺失，补充默认值
                missing_enemy = self.default_aircraft_values.copy()
                missing_enemy['name'] = expected_name
                ordered_enemies.append(missing_enemy)
        
        # 替换原列表
        completed_data['state']['raw_state']['enemies'] = ordered_enemies
        
        # 补充enhanced_info信息（使用位置对应映射）
        enhanced_info = completed_data['state']['enhanced_info']
        
        # 修复optimal_targets的索引映射和位置对应
        self._fix_enhanced_info_mapping(
            enhanced_info, 'optimal_targets', 
            original_red_index_to_name, red_name_to_new_index,
            original_blue_index_to_name, blue_name_to_new_index,
            self.default_enhanced_info['optimal_targets']
        )
        
        # 修复max_threat_enemies的索引映射和位置对应
        self._fix_enhanced_info_mapping(
            enhanced_info, 'max_threat_enemies',
            original_red_index_to_name, red_name_to_new_index, 
            original_blue_index_to_name, blue_name_to_new_index,
            self.default_enhanced_info['max_threat_enemies']
        )
        
        # 修复评估值字段（保持与目标字段的对应关系）
        self._fix_eval_values_mapping(
            enhanced_info, 'optimal_targets', 'optimal_targets_evalThreatValue',
            original_blue_index_to_name, blue_name_to_new_index,
            self.default_enhanced_info['optimal_targets_evalThreatValue']
        )
        
        self._fix_eval_values_mapping(
            enhanced_info, 'max_threat_enemies', 'max_threat_enemies_evalThreatValue', 
            original_blue_index_to_name, blue_name_to_new_index,
            self.default_enhanced_info['max_threat_enemies_evalThreatValue']
        )
        
        # 修复friendly_situation_values的位置对应
        self._fix_simple_list_mapping(
            enhanced_info, 'friendly_situation_values',
            original_blue_index_to_name, blue_name_to_new_index,
            self.default_enhanced_info['friendly_situation_values']
        )
        
        # 修复max_threat_missiles的位置对应
        self._fix_simple_list_mapping(
            enhanced_info, 'max_threat_missiles',
            original_blue_index_to_name, blue_name_to_new_index,
            self.default_enhanced_info['max_threat_missiles']
        )
        
        # overall_situation_value是全局值，无需修复
        if 'overall_situation_value' not in enhanced_info:
            enhanced_info['overall_situation_value'] = self.default_enhanced_info['overall_situation_value']
        
        # 修复导弹信息中的target索引映射
        self._fix_missile_targets(
            completed_data['state']['raw_state'], 
            original_blue_index_to_name, blue_name_to_new_index
        )
        
        # 补充actions信息（按位置对应）
        actions = completed_data['actions']
        target_actions = [self.default_action_values.copy() for _ in range(self.blue_count)]

        # 根据原始映射关系将数据放到正确位置
        for original_idx, aircraft_name in original_blue_index_to_name.items():
            if original_idx < len(actions):
                # 在目标our_aircrafts中找到对应飞机的位置
                for target_idx, aircraft in enumerate(completed_data['state']['raw_state']['our_aircrafts']):
                    if aircraft.get('name', '') == aircraft_name:
                        target_actions[target_idx] = actions[original_idx]
                        break

        completed_data['actions'] = target_actions
        
        # 补充rewards信息（按位置对应）
        rewards = completed_data['rewards']
        target_rewards = [0.0] * self.blue_count

        # 根据原始映射关系将数据放到正确位置
        for original_idx, aircraft_name in original_blue_index_to_name.items():
            if original_idx < len(rewards):
                # 在目标our_aircrafts中找到对应飞机的位置
                for target_idx, aircraft in enumerate(completed_data['state']['raw_state']['our_aircrafts']):
                    if aircraft.get('name', '') == aircraft_name:
                        target_rewards[target_idx] = rewards[original_idx]
                        break

        completed_data['rewards'] = target_rewards
        
        return completed_data
    
    def _fix_enhanced_info_mapping(self, enhanced_info: Dict, field_name: str, 
                                  original_target_index_to_name: Dict, target_name_to_new_index: Dict,
                                  original_source_index_to_name: Dict, source_name_to_new_index: Dict,
                                  default_value: Any) -> None:
        """
        修复enhanced_info中指向目标的字段映射关系
        
        Args:
            enhanced_info: enhanced_info字典
            field_name: 要修复的字段名
            original_target_index_to_name: 原始目标索引到名称的映射（敌方飞机）
            target_name_to_new_index: 目标名称到新索引的映射（敌方飞机）
            original_source_index_to_name: 原始源索引到名称的映射（我方飞机） 
            source_name_to_new_index: 源名称到新索引的映射（我方飞机）
            default_value: 默认值
        """
        if field_name not in enhanced_info:
            enhanced_info[field_name] = [default_value] * self.blue_count
            return
            
        original_list = enhanced_info[field_name]
        if not isinstance(original_list, list):
            enhanced_info[field_name] = [default_value] * self.blue_count
            return
        
        # 构建新的列表，按blue_1, blue_2, ..., blue_N顺序
        new_list = [default_value] * self.blue_count
        
        # 遍历原始列表，建立对应关系
        for original_blue_idx, target_value in enumerate(original_list):
            # 获取原始我方飞机名称
            blue_name = original_source_index_to_name.get(original_blue_idx)
            if not blue_name:
                continue  # 跳过无效的索引
                
            # 获取新的我方飞机位置
            new_blue_idx = source_name_to_new_index.get(blue_name)
            if new_blue_idx is None:
                continue  # 飞机不在新列表中
                
            # 转换目标索引
            if isinstance(target_value, (int, float)) and target_value >= 0:
                # 获取目标飞机名称
                target_name = original_target_index_to_name.get(int(target_value))
                if target_name:
                    # 获取新的目标索引
                    new_target_idx = target_name_to_new_index.get(target_name)
                    if new_target_idx is not None:
                        new_list[new_blue_idx] = new_target_idx
                    else:
                        new_list[new_blue_idx] = default_value  # 目标不存在
                else:
                    new_list[new_blue_idx] = default_value  # 目标索引无效
            else:
                new_list[new_blue_idx] = default_value  # 无效值
        
        enhanced_info[field_name] = new_list
    
    def _fix_eval_values_mapping(self, enhanced_info: Dict, target_field: str, eval_field: str,
                                original_source_index_to_name: Dict, source_name_to_new_index: Dict,
                                default_value: Any) -> None:
        """
        修复评估值字段的映射关系，使其与对应的目标字段保持一致
        
        Args:
            enhanced_info: enhanced_info字典
            target_field: 目标字段名（如optimal_targets）
            eval_field: 评估值字段名（如optimal_targets_evalThreatValue）
            original_source_index_to_name: 原始源索引到名称的映射（我方飞机）
            source_name_to_new_index: 源名称到新索引的映射（我方飞机）
            default_value: 默认值
        """
        if eval_field not in enhanced_info:
            enhanced_info[eval_field] = [default_value] * self.blue_count
            return
            
        original_eval_list = enhanced_info[eval_field]
        if not isinstance(original_eval_list, list):
            enhanced_info[eval_field] = [default_value] * self.blue_count
            return
        
        # 构建新的评估值列表
        new_eval_list = [default_value] * self.blue_count
        
        # 遍历原始评估值列表
        for original_blue_idx, eval_value in enumerate(original_eval_list):
            # 获取原始我方飞机名称
            blue_name = original_source_index_to_name.get(original_blue_idx)
            if not blue_name:
                continue
                
            # 获取新的我方飞机位置
            new_blue_idx = source_name_to_new_index.get(blue_name)
            if new_blue_idx is None:
                continue
                
            # 保持评估值
            new_eval_list[new_blue_idx] = eval_value
        
        enhanced_info[eval_field] = new_eval_list
    
    def _fix_simple_list_mapping(self, enhanced_info: Dict, field_name: str,
                                original_source_index_to_name: Dict, source_name_to_new_index: Dict,
                                default_value: Any) -> None:
        """
        修复简单列表字段的映射关系（如friendly_situation_values, max_threat_missiles）
        
        Args:
            enhanced_info: enhanced_info字典
            field_name: 字段名
            original_source_index_to_name: 原始源索引到名称的映射（我方飞机）
            source_name_to_new_index: 源名称到新索引的映射（我方飞机）
            default_value: 默认值
        """
        if field_name not in enhanced_info:
            enhanced_info[field_name] = [default_value] * self.blue_count
            return
            
        original_list = enhanced_info[field_name]
        if not isinstance(original_list, list):
            enhanced_info[field_name] = [default_value] * self.blue_count
            return
        
        # 构建新的列表
        new_list = [default_value] * self.blue_count
        
        # 遍历原始列表
        for original_blue_idx, value in enumerate(original_list):
            # 获取原始我方飞机名称
            blue_name = original_source_index_to_name.get(original_blue_idx)
            if not blue_name:
                continue
                
            # 获取新的我方飞机位置
            new_blue_idx = source_name_to_new_index.get(blue_name)
            if new_blue_idx is None:
                continue
                
            # 保持原值
            new_list[new_blue_idx] = value
        
        enhanced_info[field_name] = new_list
    
    def _fix_missile_targets(self, raw_state: Dict, 
                            original_blue_index_to_name: Dict, blue_name_to_new_index: Dict) -> None:
        """
        修复导弹信息中target键值的索引映射
        
        Args:
            raw_state: 原始状态数据
            original_blue_index_to_name: 原始我方飞机索引到名称的映射
            blue_name_to_new_index: 我方飞机名称到新索引的映射
        """
        missiles = raw_state.get('missiles', [])
        
        for missile in missiles:
            if isinstance(missile, dict) and 'target' in missile:
                original_target_idx = missile['target']
                if isinstance(original_target_idx, (int, float)) and original_target_idx >= 0:
                    # 获取目标飞机名称
                    target_name = original_blue_index_to_name.get(int(original_target_idx))
                    if target_name:
                        # 获取新的目标索引
                        new_target_idx = blue_name_to_new_index.get(target_name)
                        if new_target_idx is not None:
                            missile['target'] = new_target_idx
                        else:
                            missile['target'] = -1  # 目标不存在
                    else:
                        missile['target'] = -1  # 目标索引无效
                else:
                    missile['target'] = -1  # 无效值
    
    def convert_to_training_format(self, episode_data: List[Dict]) -> List[Dict]:
        """
        将一场对局的数据转换为训练格式
        
        Args:
            episode_data: 一场对局的步骤数据列表
            
        Returns:
            训练格式的数据列表
        """
        training_samples = []
        
        for step_idx, step_data in enumerate(episode_data):
            # 构建输入观察
            input_obs = self._build_input_obs(step_data)
            
            # 构建上一步动作（第一步全为0）
            if step_idx == 0:
                input_last_action = np.zeros(self.blue_count * 4)  # 4种决策（增加存活标志位）
            else:
                prev_step = episode_data[step_idx - 1]
                input_last_action = self._extract_decision_actions(prev_step['actions'])
            
            # 计算总奖励
            input_reward = np.array(step_data['rewards'])
            
            # 构建输出动作
            output_actions = self._extract_decision_actions(step_data['actions'])
            
            training_sample = {
                'input_obs': input_obs,
                'input_last_action': input_last_action,
                'input_reward': input_reward,
                'output_actions': output_actions
            }
            
            training_samples.append(training_sample)
        
        return training_samples
    
    def _build_input_obs(self, step_data: Dict) -> np.ndarray:
        """
        构建输入观察向量
        格式：our_aircrafts + enemies + enhanced_info + missiles
        """
        obs_components = []
        
        # 1. 我方飞机信息
        for aircraft in step_data['state']['raw_state']['our_aircrafts']:
            obs_components.extend([
                aircraft['position'][0], aircraft['position'][1],
                aircraft['speed'], aircraft['height'], aircraft['heading'],
                aircraft.get('Interceptor_missile_nums', -1),  # 使用get方法避免KeyError
                self._extract_aircraft_id(aircraft.get('name', ''))  # 提取飞机ID数字
            ])
        
        # 2. 敌方飞机信息
        for enemy in step_data['state']['raw_state']['enemies']:
            obs_components.extend([
                enemy['position'][0], enemy['position'][1],
                enemy['speed'], enemy['height'], enemy['heading'],
                enemy.get('Interceptor_missile_nums', -1),  # 使用get方法避免KeyError
                self._extract_aircraft_id(enemy.get('name', ''))  # 提取飞机ID数字
            ])
        
        # 3. 增强信息
        enhanced_info = step_data['state']['enhanced_info']
        
        # optimal_targets (每架我方飞机一个值)
        optimal_targets = enhanced_info.get('optimal_targets', [])
        if isinstance(optimal_targets, list):
            # 补足到blue_count长度
            for i in range(self.blue_count):
                if i < len(optimal_targets):
                    obs_components.append(float(optimal_targets[i]))
                else:
                    obs_components.append(-1.0)
        else:
            obs_components.extend([-1.0] * self.blue_count)
        
        # max_threat_enemies (每架我方飞机一个值)
        max_threat_enemies = enhanced_info.get('max_threat_enemies', [])
        if isinstance(max_threat_enemies, list):
            # 补足到blue_count长度
            for i in range(self.blue_count):
                if i < len(max_threat_enemies):
                    obs_components.append(float(max_threat_enemies[i]))
                else:
                    obs_components.append(-1.0)
        else:
            obs_components.extend([-1.0] * self.blue_count)
        
        # optimal_targets_evalThreatValue (每架我方飞机一个值)
        optimal_targets_eval = enhanced_info.get('optimal_targets_evalThreatValue', [])
        if isinstance(optimal_targets_eval, list):
            # 补足到blue_count长度
            for i in range(self.blue_count):
                if i < len(optimal_targets_eval):
                    obs_components.append(float(optimal_targets_eval[i]))
                else:
                    obs_components.append(0.0)
        else:
            obs_components.extend([0.0] * self.blue_count)
        
        # max_threat_enemies_evalThreatValue (每架我方飞机一个值)
        max_threat_enemies_eval = enhanced_info.get('max_threat_enemies_evalThreatValue', [])
        if isinstance(max_threat_enemies_eval, list):
            # 补足到blue_count长度
            for i in range(self.blue_count):
                if i < len(max_threat_enemies_eval):
                    obs_components.append(float(max_threat_enemies_eval[i]))
                else:
                    obs_components.append(0.0)
        else:
            obs_components.extend([0.0] * self.blue_count)
        
        # friendly_situation_values (每架我方飞机一个值)
        friendly_situation_values = enhanced_info.get('friendly_situation_values', [])
        if isinstance(friendly_situation_values, list):
            # 补足到blue_count长度
            for i in range(self.blue_count):
                if i < len(friendly_situation_values):
                    obs_components.append(float(friendly_situation_values[i]))
                else:
                    obs_components.append(0.0)
        else:
            obs_components.extend([0.0] * self.blue_count)
        
        # overall_situation_value (全局值)
        overall_situation_value = enhanced_info.get('overall_situation_value', 0.0)
        obs_components.append(float(overall_situation_value))
        
        # max_threat_missiles (每架我方飞机一对值)
        max_threat_missiles = enhanced_info.get('max_threat_missiles', [])
        if isinstance(max_threat_missiles, list):
            for i in range(self.blue_count):
                if i < len(max_threat_missiles) and isinstance(max_threat_missiles[i], tuple):
                    # 添加威胁值和导弹ID
                    obs_components.append(float(max_threat_missiles[i][0]))  # 威胁值
                    obs_components.append(float(max_threat_missiles[i][1]))  # 导弹ID
                else:
                    obs_components.extend([0.0, -1.0])  # 默认值：威胁值0，导弹ID-1
        else:
            obs_components.extend([0.0, -1.0] * self.blue_count)
        
        # 4. 导弹信息 (变长，放在最后)
        missiles = step_data['state']['raw_state'].get('missiles', [])
        for missile in missiles:
            if isinstance(missile, dict):
                position = missile.get('position', [-1, -1])
                if isinstance(position, (list, np.ndarray)) and len(position) >= 2:
                    obs_components.extend([position[0], position[1]])
                else:
                    obs_components.extend([-1, -1])
                
                obs_components.extend([
                    missile.get('height', -1),
                    missile.get('speed', -1),
                    missile.get('target', -1)
                ])
        
        return np.array(obs_components, dtype=np.float32)
    
    def _extract_aircraft_id(self, aircraft_name: str) -> float:
        """
        从飞机名称中提取ID数字
        例：blue_1 -> 1.0, red_2 -> 2.0
        """
        try:
            if isinstance(aircraft_name, str) and '_' in aircraft_name:
                # 分割名称并提取数字部分
                parts = aircraft_name.split('_')
                if len(parts) >= 2:
                    return float(parts[-1])  # 取最后一部分作为ID
            return -1.0  # 无效名称返回-1
        except:
            return -1.0
    
    def _extract_decision_actions(self, actions: List[Dict]) -> np.ndarray:
        """
        提取决策动作
        返回格式：每架飞机4个决策 [合并的攻防决策, support决策, radar决策, 存活标志位]
        """
        decision_actions = []
        
        for i in range(self.blue_count):  # 处理所有我方飞机位置
            if i < len(actions):
                action = actions[i]
                # 检查飞机是否存活（通过检查关键字段是否为默认值）
                is_alive = not (
                    action.get('speed', 0) == -1.0 and
                    action.get('height', 0) == -1.0 and
                    action.get('heading', 0) == -1.0
                )
                
                if is_alive:
                    # 存活飞机：正常提取决策
                    defense_decision = action.get('use_defense_decision', 0)
                    attack_decision = action.get('use_attack_decision', 0)
                    
                    # 如果防御决策为1，合并决策为0；如果攻击决策为1，合并决策为1
                    if defense_decision == 1:
                        merged_decision = 0
                    elif attack_decision == 1:
                        merged_decision = 1
                    else:
                        merged_decision = 0  # 都为0或其他情况
                    
                    support_decision = action.get('use_support_decision', 0)
                    radar_decision = action.get('use_radar_decision', 0)
                    alive_flag = 1  # 存活标志位
                else:
                    # 阵亡飞机：所有决策置0
                    merged_decision = 0
                    support_decision = 0
                    radar_decision = 0
                    alive_flag = 0  # 存活标志位
            else:
                # 缺失飞机：视为阵亡
                merged_decision = 0
                support_decision = 0
                radar_decision = 0
                alive_flag = 0  # 存活标志位
            
            decision_actions.extend([merged_decision, support_decision, radar_decision, alive_flag])
        
        return np.array(decision_actions, dtype=np.int32)
    
    def convert_step_to_training_format(self, step_data: Dict, step_idx: int) -> Dict:
        """
        将单个步骤转换为训练格式
        
        Args:
            step_data: 单个步骤的数据
            step_idx: 步骤索引
            
        Returns:
            训练格式的数据
        """
        # 构建输入观察
        input_obs = self._build_input_obs(step_data)
        
        # 上一步动作（由于没有连续的步骤信息，统一设为0）
        input_last_action = np.zeros(self.blue_count * 4)  # 4种决策（增加存活标志位）
        
        # 计算总奖励
        input_reward = np.array(step_data['rewards'])
        
        # 构建输出动作
        output_actions = self._extract_decision_actions(step_data['actions'])
        
        training_sample = {
            'input_obs': input_obs,
            'input_last_action': input_last_action,
            'input_reward': input_reward,
            'output_actions': output_actions
        }
        
        return training_sample
    
    def process_dataset(self, input_pkl: str, output_pkl: str) -> Dict[str, int]:
        """
        处理完整数据集
        
        Args:
            input_pkl: 输入pkl文件路径
            output_pkl: 输出pkl文件路径
            
        Returns:
            处理统计信息
        """
        logger.info("开始处理数据集...")
        
        # 加载原始数据
        raw_episodes = self.load_raw_data(input_pkl)
        
        processed_data = []
        total_episodes = len(raw_episodes)
        total_steps = 0
        completed_steps = 0
        
        for episode_idx, episode_data in enumerate(raw_episodes):
            logger.info(f"处理第 {episode_idx + 1}/{total_episodes} 个对局/步骤...")
            
            if isinstance(episode_data, list):
                # 这是一个包含多个步骤的对局
                # 首先补充所有步骤的坠毁飞机信息
                completed_episode = []
                for step_data in episode_data:
                    completed_step = self.complete_crashed_aircraft_info(step_data)
                    completed_episode.append(completed_step)
                
                # 使用 convert_to_training_format 处理整个对局，确保 input_last_action 正确
                training_samples = self.convert_to_training_format(completed_episode)
                processed_data.extend(training_samples)
                completed_steps += len(training_samples)
                total_steps += len(training_samples)
            else:
                # 这是一个单独的步骤
                completed_step = self.complete_crashed_aircraft_info(episode_data)
                training_sample = self.convert_step_to_training_format(completed_step, episode_idx)
                processed_data.append(training_sample)
                completed_steps += 1
                total_steps += 1
        
        # 保存处理后的数据
        with open(output_pkl, 'wb') as f:
            pickle.dump(processed_data, f)
        
        # 计算统计信息 - 找到最长的input_obs维度
        max_input_obs_dim = 0
        min_input_obs_dim = float('inf')
        for sample in processed_data:
            obs_dim = len(sample['input_obs'])
            max_input_obs_dim = max(max_input_obs_dim, obs_dim)
            min_input_obs_dim = min(min_input_obs_dim, obs_dim)
        
        if min_input_obs_dim == float('inf'):
            min_input_obs_dim = 0
        
        stats = {
            'total_episodes': total_episodes,
            'total_steps': total_steps,
            'completed_steps': completed_steps,
            'training_samples': len(processed_data),
            'max_input_obs_dim': max_input_obs_dim,
            'min_input_obs_dim': min_input_obs_dim,
            'output_actions_dim': len(processed_data[0]['output_actions']) if processed_data else 0
        }
        
        logger.info("数据集处理完成！")
        logger.info(f"处理统计: {stats}")
        
        return stats
    
    def validate_processed_data(self, processed_pkl: str, sample_count: int = 5) -> None:
        """
        验证处理后的数据格式
        
        Args:
            processed_pkl: 处理后的pkl文件路径
            sample_count: 验证样本数量
        """
        logger.info("验证处理后的数据格式...")
        
        try:
            with open(processed_pkl, 'rb') as f:
                processed_data = pickle.load(f)
            
            if not processed_data:
                logger.warning("处理后的数据为空！")
                return
            
            logger.info(f"数据样本总数: {len(processed_data)}")
            
            # 检查前几个样本
            for i in range(min(sample_count, len(processed_data))):
                sample = processed_data[i]
                logger.info(f"\n样本 {i+1}:")
                logger.info(f"  input_obs 形状: {sample['input_obs'].shape}")
                logger.info(f"  input_last_action 形状: {sample['input_last_action'].shape}")
                logger.info(f"  input_reward: {sample['input_reward']}")
                logger.info(f"  output_actions 形状: {sample['output_actions'].shape}")
                
                # 检查数据类型
                logger.info(f"  input_obs 类型: {sample['input_obs'].dtype}")
                logger.info(f"  input_last_action 类型: {sample['input_last_action'].dtype}")
                logger.info(f"  output_actions 类型: {sample['output_actions'].dtype}")
                
                # 检查合理性
                if len(sample['output_actions']) != self.blue_count * 4:
                    logger.warning(f"  ⚠️ 输出动作维度不正确: 期望 {self.blue_count * 4}, 实际 {len(sample['output_actions'])}")
                
                if len(sample['input_last_action']) != self.blue_count * 4:
                    logger.warning(f"  ⚠️ 上一步动作维度不正确: 期望 {self.blue_count * 4}, 实际 {len(sample['input_last_action'])}")
            
            logger.info("数据格式验证完成！")
            
        except Exception as e:
            logger.error(f"验证数据格式失败: {e}")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='处理全局状态数据集')
    parser.add_argument('--input', '-i', type=str, default='../data/global_state_dataset.pkl',
                        help='输入pkl文件路径')
    parser.add_argument('--output', '-o', type=str, default='../data/processed_global_dataset.pkl',
                        help='输出pkl文件路径')
    parser.add_argument('--config', '-c', type=str, default='../configs/generators.yaml',
                        help='配置文件路径')
    parser.add_argument('--validate', action='store_true',
                        help='处理完成后验证数据格式')
    
    args = parser.parse_args()
    
    # 创建处理器
    processor = GlobalDatasetProcessor(args.config)
    
    try:
        # 处理数据集
        stats = processor.process_dataset(args.input, args.output)
        
        print("\n" + "="*60)
        print("数据处理完成！")
        print("="*60)
        print(f"输入文件: {args.input}")
        print(f"输出文件: {args.output}")
        print(f"总对局数: {stats['total_episodes']}")
        print(f"总步数: {stats['total_steps']}")
        print(f"训练样本数: {stats['training_samples']}")
        print(f"输入观察维度: {stats['min_input_obs_dim']}-{stats['max_input_obs_dim']} (最小-最大)")
        print(f"输出动作维度: {stats['output_actions_dim']}")
        print("="*60)
        
        # 验证数据
        if args.validate:
            processor.validate_processed_data(args.output)
            
    except Exception as e:
        logger.error(f"数据处理失败: {e}")
        raise


if __name__ == "__main__":
    main()