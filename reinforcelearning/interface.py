#!/usr/bin/env python3
"""
神经网络模型输入数据转换接口

功能：将环境原始obs转换为神经网络模型输入格式
- 坐标系转换：[纬度,经度] -> NED坐标[北向,东向]
- 增强信息计算：使用完整专家系统
- 数据完整性处理：补充坠毁飞机信息
- 输出格式：适合神经网络的一维数组

作者：Interface Module
版本：1.0
"""

import numpy as np
import os
import sys
import yaml
import logging
from typing import Dict, List, Any

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(project_root)

# 导入依赖模块
import sys
import os
# 添加项目根目录到path的开头，确保优先导入根目录的utils
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scripts.process_global_dataset import GlobalDatasetProcessor
from expert.expertsystem import create_expert_system_from_config

# 导入威胁评估便捷函数
from expert.evalthreat.Mutilair_to_Mutilair import (
    get_optimal_targets_from_state, 
    get_max_threats_from_state
)
from expert.evalthreat.SingleAir_to_MulitMissile import get_max_threat_missile

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ModelInputConverter:
    """模型输入转换器
    
    将环境原始obs转换为神经网络模型所需的输入格式
    """
    
    def __init__(self, expert_system=None, config_path: str = "configs/generators.yaml"):
        """
        初始化转换器
        
        Args:
            expert_system: 可选的专家系统实例，如果未提供则从配置文件创建
            config_path: 配置文件路径
        """
        self.config_path = config_path
        self.config = self._load_config(config_path)
        
        # 使用外置专家系统或创建新实例
        if expert_system is not None:
            self.expert = expert_system
        else:
            # 创建完整的专家系统实例
            try:
                self.expert = create_expert_system_from_config(config_path)
                logger.info("专家系统初始化成功")
            except Exception as e:
                logger.error(f"专家系统初始化失败: {e}")
                raise
        
        # 创建数据处理器实例
        try:
            # 确保传递绝对路径给GlobalDatasetProcessor
            abs_config_path = config_path if os.path.isabs(config_path) else os.path.join(project_root, config_path)
            self.processor = GlobalDatasetProcessor(abs_config_path)
            logger.info("数据处理器初始化成功")
        except Exception as e:
            logger.error(f"数据处理器初始化失败: {e}")
            raise
        
        # 获取飞机数量配置
        gen_cfg = self.config.get('generator', {})
        self.blue_count = gen_cfg['scenario_modifier']['blue_aircraft_nums']
        self.red_count = gen_cfg['scenario_modifier']['red_aircraft_nums']
        
    
    def _load_config(self, config_path: str) -> Dict:
        """加载配置文件"""
        try:
            # 处理相对路径
            if not os.path.isabs(config_path):
                config_path = os.path.join(project_root, config_path)
            
            with open(config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except Exception as e:
            logger.warning(f"无法加载配置文件 {config_path}: {e}")
            return {'generator': {'blue_agents_count': 2, 'red_agents_count': 2}}
    
    def convert_obs_to_model_input(self, obs: Dict, expert_system=None) -> np.ndarray:
        """
        将环境原始obs转换为模型输入
        
        Args:
            obs: 环境原始观察数据，格式为[纬度,经度]坐标系
            expert_system: 可选的专家系统实例，如果未提供则使用实例变量
            
        Returns:
            np.ndarray: 转换后的模型输入数组
        """
        # 使用传入的专家系统或实例变量
        if expert_system is None:
            expert_system = self.expert
        
        if expert_system is None:
            raise ValueError("必须提供expert_system实例")
        
        try:
            # 步骤1：转换obs格式：从[纬度,经度]转换为专家系统所需的NED坐标格式
            logger.debug("步骤1: 转换obs坐标格式")
            transformed_obs = transform_state(obs)
            
            # 步骤2：计算增强信息
            logger.debug("步骤2: 计算增强信息")
            enhanced_info = self.calculate_enhanced_info(transformed_obs, expert_system)
            
            # 步骤3：构建不含有actions和rewards字段的step_data
            logger.debug("步骤3: 构建step_data")
            step_data = {
                'state': {
                    'raw_state': transformed_obs,  # 原始战场状态（已转换坐标）
                    'enhanced_info': enhanced_info  # 增强信息
                }
            }
            
            # 步骤4：使用process_global_dataset.py中的complete_crashed_aircraft_info方法
            # 需要临时添加actions和rewards字段，因为complete_crashed_aircraft_info期望这些字段
            logger.debug("步骤4: 补充坠毁飞机信息")
            temp_step_data = step_data.copy()
            temp_step_data['actions'] = []  # 临时空actions列表
            temp_step_data['rewards'] = []  # 临时空rewards列表
            
            completed_step_data = self.processor.complete_crashed_aircraft_info(temp_step_data)
            
            # 移除临时添加的字段，只保留state信息
            completed_step_data = {
                'state': completed_step_data['state']
            }
            
            # 转换为模型输入数组格式
            logger.debug("步骤5: 转换为数组格式")
            model_input = self.processor._build_input_obs(completed_step_data)
            
            logger.debug(f"转换完成，输出数组维度: {model_input.shape}")
            return model_input
            
        except Exception as e:
            logger.error(f"obs转换失败: {e}")
            raise
    
    def calculate_enhanced_info(self, obs: Dict, expert_system=None) -> Dict:
        """
        计算增强信息
        
        Args:
            obs: 转换后的观察数据（NED坐标系）
            expert_system: 可选的专家系统实例，如果未提供则使用实例变量
            
        Returns:
            Dict: 增强信息字典
        """
        # 使用传入的专家系统或实例变量
        if expert_system is None:
            expert_system = self.expert
        
        if expert_system is None:
            raise ValueError("必须提供expert_system实例")
        
        enhanced_info = {}
        
        try:
            # 获取最优攻击目标
            enhanced_info['optimal_targets'] = get_optimal_targets_from_state(obs, expert_system.attack_system.threat_model)
            logger.debug(f"最优攻击目标: {enhanced_info['optimal_targets']}")
        except Exception as e:
            logger.warning(f"计算最优攻击目标失败: {e}")
            enhanced_info['optimal_targets'] = [-1] * len(obs['our_aircrafts'])
        
        try:
            # 获取最高威胁敌方
            enhanced_info['max_threat_enemies'] = get_max_threats_from_state(obs, expert_system.attack_system.threat_model)
            logger.debug(f"最高威胁敌方: {enhanced_info['max_threat_enemies']}")
        except Exception as e:
            logger.warning(f"计算最高威胁敌方失败: {e}")
            enhanced_info['max_threat_enemies'] = [-1] * len(obs['our_aircrafts'])
        
        # 计算态势评估值相关信息
        try:
            # 处理状态以获取态势矩阵
            expert_system.attack_system.threat_model.process_state(obs)
            situation_matrix = expert_system.attack_system.threat_model.situation_matrix
            
            if situation_matrix is not None:
                # 1. 获取最优攻击目标的态势评估值
                optimal_targets_evalThreatValue = []
                for i, target_idx in enumerate(enhanced_info['optimal_targets']):
                    if target_idx >= 0 and target_idx < situation_matrix.shape[1]:
                        eval_value = float(situation_matrix[i, target_idx])
                    else:
                        eval_value = 1.0
                    optimal_targets_evalThreatValue.append(eval_value)
                enhanced_info['optimal_targets_evalThreatValue'] = optimal_targets_evalThreatValue
                
                # 2. 获取最大威胁敌方的威胁值
                max_threat_enemies_evalThreatValue = []
                for i, threat_idx in enumerate(enhanced_info['max_threat_enemies']):
                    if threat_idx >= 0 and threat_idx < situation_matrix.shape[1]:
                        eval_value = float(1 - situation_matrix[i, threat_idx])
                    else:
                        eval_value = 0.0
                    max_threat_enemies_evalThreatValue.append(eval_value)
                enhanced_info['max_threat_enemies_evalThreatValue'] = max_threat_enemies_evalThreatValue
                
                # 3. 获取友方飞机的综合态势评估值
                friendly_situation_values = []
                for i in range(situation_matrix.shape[0]):
                    avg_situation = float(np.mean(situation_matrix[i, :]))
                    friendly_situation_values.append(avg_situation)
                enhanced_info['friendly_situation_values'] = friendly_situation_values
                
                # 4. 获取总体态势评估值
                overall_advantage, overall_risk = expert_system.attack_system.threat_model.get_overall_situation()
                enhanced_info['overall_situation_value'] = float(overall_advantage)
                
                logger.debug(f"最优攻击目标态势评估值: {optimal_targets_evalThreatValue}")
                logger.debug(f"最大威胁敌方态势评估值: {max_threat_enemies_evalThreatValue}")
                logger.debug(f"友方综合态势评估值: {friendly_situation_values}")
                logger.debug(f"总体态势评估值: {overall_advantage}")
                
            else:
                # 如果态势矩阵为空，设置默认值
                num_aircraft = len(obs['our_aircrafts'])
                enhanced_info['optimal_targets_evalThreatValue'] = [0.0] * num_aircraft
                enhanced_info['max_threat_enemies_evalThreatValue'] = [0.0] * num_aircraft
                enhanced_info['friendly_situation_values'] = [0.0] * num_aircraft
                enhanced_info['overall_situation_value'] = 0.0
                logger.warning("态势矩阵为空，使用默认值")
                
        except Exception as e:
            logger.warning(f"计算态势评估值失败: {e}")
            # 设置默认值
            num_aircraft = len(obs['our_aircrafts'])
            enhanced_info['optimal_targets_evalThreatValue'] = [0.0] * num_aircraft
            enhanced_info['max_threat_enemies_evalThreatValue'] = [0.0] * num_aircraft
            enhanced_info['friendly_situation_values'] = [0.0] * num_aircraft
            enhanced_info['overall_situation_value'] = 0.0
        
        # 计算每架友机的最高威胁导弹
        max_threat_missiles = []
        missiles = obs.get('missiles', [])
        
        for i, aircraft in enumerate(obs['our_aircrafts']):
            try:
                if missiles:
                    locked_missiles = []
                    for missile in missiles:
                        target_id = missile['target']
                        if target_id == i:
                            locked_missiles.append(missile)
                    
                    if locked_missiles:
                        # 进行单位转换以保持与expertsystem.py的一致性
                        # 将位置从千米转换为米，供威胁评估使用
                        converted_aircraft = self._convert_aircraft_units_to_meters(aircraft)
                        converted_missiles = self._convert_missiles_units_to_meters(locked_missiles)
                        threat_value, missile_id = get_max_threat_missile(converted_aircraft, converted_missiles)
                    else:
                        threat_value = 0.0
                        missile_id = -1
                    
                    # 如果没有威胁，置0和-1
                    if threat_value == 0 or threat_value is None:
                        missile_id = -1
                        threat_value = 0.0
                else:
                    # 没有导弹时，威胁值为0，id为-1
                    threat_value = 0.0
                    missile_id = -1
                
                max_threat_missiles.append((float(threat_value), int(missile_id)))
                logger.debug(f"友机{i}最高威胁导弹: 威胁值={threat_value}, 导弹ID={missile_id}")
                
            except Exception as e:
                logger.warning(f"计算友机{i}最高威胁导弹失败: {e}")
                max_threat_missiles.append((0.0, -1))
        
        enhanced_info['max_threat_missiles'] = max_threat_missiles
        
        return enhanced_info
    
    def _convert_aircraft_units_to_meters(self, aircraft: Dict) -> Dict:
        """
        将飞机状态的位置单位从千米转换为米
        
        Args:
            aircraft: 飞机状态字典，位置单位为千米
        
        Returns:
            转换后的飞机状态字典，位置单位为米
        """
        converted_aircraft = aircraft.copy()
        if 'position' in converted_aircraft:
            # 将位置从千米转换为米
            converted_aircraft['position'] = [coord * 1000 for coord in converted_aircraft['position']]
        return converted_aircraft
    
    def _convert_missiles_units_to_meters(self, missiles: List[Dict]) -> List[Dict]:
        """
        将导弹列表的位置单位从千米转换为米
        
        Args:
            missiles: 导弹列表，位置单位为千米
        
        Returns:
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


# 便捷函数
def convert_obs_to_model_input(obs: Dict, 
                              expert_system=None, 
                              config_path: str = "configs/generators.yaml") -> np.ndarray:
    """
    便捷函数：将环境原始obs转换为神经网络模型输入
    
    Args:
        obs: 环境原始观察数据，格式为[纬度,经度]坐标系
        expert_system: 可选的专家系统实例，如果未提供则从配置文件创建
        config_path: 配置文件路径
    
    Returns:
        np.ndarray: 转换后的模型输入数组
    """
    converter = ModelInputConverter(expert_system, config_path)
    return converter.convert_obs_to_model_input(obs, expert_system)


"""
神经网络动作转换器
基于神经网络模型输出的决策，智能选择调用相应的专家系统
"""

import numpy as np
from typing import Dict, List, Any, Optional
import copy

# 默认决策标志字典
DEFAULT_DECISION_FLAGS = {
    'use_defense_decision': 0,
    'use_attack_decision': 0,
    'use_support_decision': 0,
    'use_radar_decision': 1
}


class NeuralActionConverter:
    """
    神经网络动作转换器
    
    将神经网络输出的原始动作（包含attack_decision等决策字段）
    转换为专家系统格式的动作，通过智能决策选择调用防御或攻击专家系统
    """
    
    def __init__(self, expert_system=None):
        """
        初始化转换器
        
        参数:
            expert_system: 可选的ExpertSystem实例，如果未提供则需要在convert时传入
        """
        self.expert_system = expert_system
        self.last_explanations = []
        self.last_decision_summary = {}
    
    def _convert_neural_array_to_raw_actions(self, neural_array, action_nums: int, state: Dict) -> Dict[str, Dict]:
        """
        将神经网络数组转换为raw_actions字典格式
        
        参数:
            neural_array: 神经网络输出的一维数组，长度为action_nums * max_agent_nums
            action_nums: 每个agent的动作维度数量
            state: 战场状态，包含our_aircrafts信息
        
        返回:
            raw_actions: Dict[str, Dict] 格式的动作字典
        """
        try:
            # 转换为numpy数组以便处理
            neural_array = np.array(neural_array)
            
            # 验证数组长度
            max_agent_nums = len(neural_array) // action_nums
            if len(neural_array) % action_nums != 0:
                raise ValueError(f"神经网络数组长度 {len(neural_array)} 不能被 action_nums {action_nums} 整除")
            
            print(f"神经网络数组长度: {len(neural_array)}, action_nums: {action_nums}, 预设最大agent数: {max_agent_nums}")
            
            # 将一维数组重塑为二维数组 [agent_index, action_dims]
            actions_per_agent = neural_array.reshape(max_agent_nums, action_nums)
            print(f"重塑后的动作数组形状: {actions_per_agent.shape}")
            
            raw_actions = {}
            
            # 遍历state中存活的agent
            for state_index, aircraft in enumerate(state['our_aircrafts']):
                # 从aircraft的name字段提取agent索引 (blue_1 -> 0, blue_2 -> 1, ...)
                if 'name' not in aircraft:
                    print(f"警告: 飞机 {state_index} 缺少name字段，使用默认动作")
                    raw_actions[str(state_index)] = {'attack_decision': 1}  # 默认攻击
                    continue
                
                # 提取agent索引
                agent_name = aircraft['name']
                try:
                    # 从 'blue_1' 中提取数字部分，转为索引 (blue_1 -> 1 -> index 0)
                    agent_number = int(agent_name.split('_')[-1])
                    neural_array_index = agent_number - 1  # 转换为0-based索引
                    
                    if 0 <= neural_array_index < max_agent_nums:
                        # 使用对应的神经网络输出
                        agent_actions = actions_per_agent[neural_array_index]
                        
                        # 第0位作为attack_decision (0.5为阈值)
                        attack_decision = 1 if agent_actions[0] > 0.5 else 0
                        
                        # 构建动作字典
                        action_dict = {'attack_decision': attack_decision}
                        
                        # 可以添加其他动作维度（暂时跳过）
                        for i in range(1, action_nums):
                            action_dict[f'action_{i}'] = float(agent_actions[i])
                        
                        raw_actions[str(state_index)] = action_dict
                        print(f"Agent {agent_name} (state_index={state_index}) -> neural_index={neural_array_index}, attack_decision={attack_decision}")
                    else:
                        # 神经网络数组索引超出范围，使用默认动作
                        print(f"警告: Agent {agent_name} 的neural_index={neural_array_index} 超出范围 [0, {max_agent_nums-1}]，使用默认攻击动作")
                        raw_actions[str(state_index)] = {'attack_decision': 1}
                        
                except (ValueError, IndexError) as e:
                    print(f"警告: 无法解析agent名称 {agent_name}: {e}，使用默认动作")
                    raw_actions[str(state_index)] = {'attack_decision': 1}
            
            print(f"数组转换完成，生成了 {len(raw_actions)} 个agent的raw_actions")
            return raw_actions
            
        except Exception as e:
            print(f"神经网络数组转换失败: {e}")
            # 返回默认的raw_actions
            fallback_actions = {}
            for i in range(len(state['our_aircrafts'])):
                fallback_actions[str(i)] = {'attack_decision': 1}
            return fallback_actions

    def convert_neural_actions_to_expert_actions(self, 
                                               neural_array, 
                                               action_nums: int,
                                               state: Dict,
                                               expert_system=None) -> Dict:
        """
        将神经网络输出的原始数组转换为专家系统格式的动作
        
        参数:
            neural_array: 神经网络输出的一维数组，长度为action_nums * max_agent_nums
            action_nums: 每个agent的动作维度数量
            state: 战场状态，格式与expertsystem.py中相同
            expert_system: 可选的ExpertSystem实例
        
        返回:
            与expertsystem.py相同格式的结果字典：
            {
                'actions': [所有飞机的动作],
                'explanations': [对应的解释],
                'decision_summary': {决策总结}
            }·
        """
        # 使用传入的专家系统或实例变量
        if expert_system is None:
            expert_system = self.expert_system
        
        if expert_system is None:
            raise ValueError("必须提供expert_system实例")
        
        # 步骤0: 将神经网络数组转换为raw_actions格式
        raw_actions = self._convert_neural_array_to_raw_actions(neural_array, action_nums, state)
        
        # 验证输入
        if not self._validate_inputs(raw_actions, state):
            raise ValueError("输入参数格式不正确")
        
        print(f"开始神经网络动作转换，处理{len(raw_actions)}个飞机的决策")
        #0.5转换state格式：从[纬度,经度]转换为专家系统所需的NED坐标格式
        logger.debug("步骤1: 转换obs坐标格式")
        transformed_obs = transform_state(state)
        state = transformed_obs
        # 1. 识别采用防御决策的飞机
        defense_aircraft_ids = self._identify_defense_aircraft(raw_actions)
        print(f"步骤1: 识别到{len(defense_aircraft_ids)}个采用防御决策的飞机: {defense_aircraft_ids}")
        
        # 1.5. 获取敌机分配（为防御系统提供攻击目标信息）
        enemy_assignments = self._get_enemy_assignments(state, expert_system)
        print(f"步骤1.5: 获取敌机分配完成")
        
        # 2. 处理被锁定的飞机（评估威胁并决策）
        defend_results, corrected_to_attack = self._process_defense_aircraft(
            defense_aircraft_ids, state, expert_system, enemy_assignments
        )
        print(f"步骤2: 防御处理完成，{len(defend_results)}个飞机使用防御系统，"
              f"{len(corrected_to_attack)}个飞机修正为攻击")
        
        # 3. 收集所有采用攻击决策的飞机
        attack_aircraft_ids = self._collect_attack_aircraft(raw_actions, corrected_to_attack)
        print(f"步骤3: 收集到{len(attack_aircraft_ids)}个攻击决策飞机: {attack_aircraft_ids}")
        
        # 4. 处理未锁定飞机（使用攻击系统）
        attack_results = self._process_attack_aircraft(
            attack_aircraft_ids, state, expert_system
        )
        print(f"步骤4: 攻击系统处理完成")
        
        # 5. 整合所有结果
        all_results = self._integrate_results(defend_results, attack_results)
        print(f"步骤5: 结果整合完成，共{len(all_results)}个飞机有结果")
        
        # 6. 格式化输出
        formatted_result = self._format_output(all_results, state, raw_actions)
        print(f"步骤6: 输出格式化完成")
        
        return formatted_result
    
    def _validate_inputs(self, raw_actions: Dict, state: Dict) -> bool:
        """验证输入参数格式"""
        # 验证raw_actions格式
        if not isinstance(raw_actions, dict):
            return False
        
        for agent_id, action_dict in raw_actions.items():
            if not isinstance(action_dict, dict):
                return False
            if 'attack_decision' not in action_dict:
                return False
        
        # 验证state格式
        required_keys = ['our_aircrafts']
        if not all(key in state for key in required_keys):
            return False
        
        if not isinstance(state['our_aircrafts'], list) or len(state['our_aircrafts']) == 0:
            return False
        
        return True
    
    def _identify_defense_aircraft(self, raw_actions: Dict[str, Dict]) -> List[int]:
        """
        步骤1: 识别采用防御决策的飞机
        
        参数:
            raw_actions: 神经网络输出的原始动作
        
        返回:
            防御决策飞机的ID列表
        """
        defense_aircraft_ids = []
        
        for agent_id, action_dict in raw_actions.items():
            if action_dict.get('attack_decision', 1) == 0:  # 0表示防御决策
                try:
                    aircraft_id = int(agent_id) if isinstance(agent_id, str) else agent_id
                    defense_aircraft_ids.append(aircraft_id)
                except (ValueError, TypeError):
                    print(f"警告: 无法解析agent_id: {agent_id}")
                    continue
        
        return defense_aircraft_ids
    
    def _get_enemy_assignments(self, state: Dict, expert_system) -> List[int]:
        """
        步骤1.5: 获取敌机分配
        重用expert_system中的方法
        """
        try:
            if hasattr(expert_system, '_get_enemy_assignments'):
                return expert_system._get_enemy_assignments(state)
            else:
                print("警告: expert_system没有_get_enemy_assignments方法")
                # 提供默认分配
                num_aircrafts = len(state['our_aircrafts'])
                num_enemies = len(state.get('enemies', []))
                if num_enemies == 0:
                    return [None] * num_aircrafts
                return [i % num_enemies for i in range(num_aircrafts)]
        except Exception as e:
            print(f"获取敌机分配失败: {e}")
            return [None] * len(state['our_aircrafts'])
    
    def _identify_locked_aircrafts(self, state: Dict) -> Dict[int, List]:
        """
        识别被导弹锁定的飞机
        重用expert_system中的逻辑
        
        参数:
            state: 战场状态
        
        返回:
            字典，键为飞机ID，值为锁定该飞机的导弹列表
        """
        locked_aircrafts = {}
        
        for missile in state.get('missiles', []):
            if 'target' in missile:
                target_id = missile['target']
                if 0 <= target_id < len(state['our_aircrafts']):
                    if target_id not in locked_aircrafts:
                        locked_aircrafts[target_id] = []
                    locked_aircrafts[target_id].append(missile)
        
        return locked_aircrafts
    
    def _process_defense_aircraft(self, 
                                defense_aircraft_ids: List[int], 
                                state: Dict, 
                                expert_system,
                                enemy_assignments: List[int]) -> tuple:
        """
        步骤2: 处理使用防御的飞机
        
        参数:
            defense_aircraft_ids: 防御决策飞机ID列表
            state: 战场状态
            expert_system: 专家系统实例
            enemy_assignments: 敌机分配
        
        返回:
            (defend_results, corrected_to_attack): 防御结果字典, 修正为攻击的飞机ID列表
        """
        # 获取被导弹锁定的飞机
        locked_aircrafts = self._identify_locked_aircrafts(state)
        
        defend_results = {}
        corrected_to_attack = []
        
        for aircraft_id in defense_aircraft_ids:
            if aircraft_id >= len(state['our_aircrafts']):
                print(f"警告: 飞机ID {aircraft_id} 超出范围")
                continue
            
            aircraft = state['our_aircrafts'][aircraft_id].copy()
            
            # 为飞机添加分配的敌机位置信息
            if enemy_assignments and aircraft_id < len(enemy_assignments):
                enemy_idx = enemy_assignments[aircraft_id]
                if enemy_idx is not None and 0 <= enemy_idx < len(state.get('enemies', [])):
                    aircraft['assigned_enemy'] = state['enemies'][enemy_idx]['position']
                else:
                    aircraft['assigned_enemy'] = None
            else:
                aircraft['assigned_enemy'] = None
            
            if aircraft_id in locked_aircrafts:
                # 有导弹锁定：使用防御系统
                missiles = locked_aircrafts[aircraft_id]
                defend_state = {
                    'aircraft': aircraft,
                    'missiles': missiles
                }
                
                try:
                    if hasattr(expert_system, 'defend_system') and expert_system.defend_system:
                        result = expert_system.defend_system.process(defend_state)
                        print(f"飞机{aircraft_id}: 检测到{len(missiles)}个锁定导弹，使用防御系统")
                        
                        defend_results[aircraft_id] = {
                            'action': result['action'] if isinstance(result, dict) and 'action' in result else result,
                            'explanation': f"防御决策: 检测到{len(missiles)}个锁定导弹，执行防御机动",
                            'source': 'defend',
                            'missiles_count': len(missiles)
                        }
                    else:
                        print(f"警告: 专家系统没有防御系统，飞机{aircraft_id}改为攻击模式")
                        corrected_to_attack.append(aircraft_id)
                        
                except Exception as e:
                    print(f"飞机{aircraft_id}防御系统处理失败: {e}")
                    corrected_to_attack.append(aircraft_id)
            else:
                # 无导弹锁定：神经网络决策错误，修正为攻击
                print(f"飞机{aircraft_id}: 无导弹锁定，神经网络防御决策错误，修正为攻击")
                corrected_to_attack.append(aircraft_id)
        
        return defend_results, corrected_to_attack
    
    def _collect_attack_aircraft(self, 
                               raw_actions: Dict[str, Dict], 
                               corrected_to_attack: List[int]) -> List[int]:
        """
        步骤3: 收集所有采用攻击决策的飞机
        
        参数:
            raw_actions: 神经网络输出的原始动作
            corrected_to_attack: 从防御修正为攻击的飞机ID列表
        
        返回:
            攻击决策飞机ID列表
        """
        attack_aircraft_ids = []
        
        # 收集原本就是攻击决策的飞机
        for agent_id, action_dict in raw_actions.items():
            if action_dict.get('attack_decision', 1) == 1:  # 1表示攻击决策
                try:
                    aircraft_id = int(agent_id) if isinstance(agent_id, str) else agent_id
                    attack_aircraft_ids.append(aircraft_id)
                except (ValueError, TypeError):
                    print(f"警告: 无法解析agent_id: {agent_id}")
                    continue
        
        # 加上从防御修正过来的飞机
        attack_aircraft_ids.extend(corrected_to_attack)
        
        # 去重并排序
        attack_aircraft_ids = sorted(list(set(attack_aircraft_ids)))
        
        return attack_aircraft_ids
    
    def _process_attack_aircraft(self, 
                               attack_aircraft_ids: List[int], 
                               state: Dict, 
                               expert_system) -> Dict:
        """
        步骤4: 处理未锁定飞机（使用攻击系统）
        
        参数:
            attack_aircraft_ids: 攻击决策飞机ID列表
            state: 战场状态
            expert_system: 专家系统实例
        
        返回:
            攻击结果字典
        """
        attack_results = {}
        
        if not attack_aircraft_ids:
            print("没有需要攻击系统处理的飞机")
            return attack_results
        
        if not (hasattr(expert_system, 'attack_system') and expert_system.attack_system):
            print("警告: 专家系统没有攻击系统，使用默认处理")
            # 攻击系统失败时，飞机保持原状态
            for aircraft_id in attack_aircraft_ids:
                if aircraft_id < len(state['our_aircrafts']):
                    attack_results[aircraft_id] = {
                        'action': state['our_aircrafts'][aircraft_id].copy(),
                        'explanation': "无攻击系统，保持原状态",
                        'source': 'default'
                    }
            return attack_results
        
        try:
            # 构建攻击系统输入
            attack_state = {
                'our_aircrafts': [state['our_aircrafts'][i] for i in attack_aircraft_ids if i < len(state['our_aircrafts'])],
                'enemies': state.get('enemies', [])
            }
            
            print(f"攻击系统处理{len(attack_state['our_aircrafts'])}架飞机")
            
            # 调用攻击系统
            if hasattr(expert_system.attack_system, 'get_all_friendly_actions'):
                attack_response = expert_system.attack_system.get_all_friendly_actions(attack_state)
            elif hasattr(expert_system.attack_system, 'process'):
                attack_response = expert_system.attack_system.process(attack_state)
            else:
                # 尝试直接调用系统
                attack_response = expert_system.attack_system(attack_state)
            
            # 处理攻击系统输出
            if isinstance(attack_response, dict):
                actions = attack_response.get('actions', [])
                explanations = attack_response.get('explanations', [])
            elif isinstance(attack_response, list):
                actions = attack_response
                explanations = ['攻击决策'] * len(actions)
            else:
                # 单个动作
                actions = [attack_response] * len(attack_aircraft_ids)
                explanations = ['攻击决策'] * len(attack_aircraft_ids)
            
            # 映射回原始ID
            valid_aircraft_ids = [aid for aid in attack_aircraft_ids if aid < len(state['our_aircrafts'])]
            for idx, aircraft_id in enumerate(valid_aircraft_ids):
                if idx < len(actions):
                    attack_results[aircraft_id] = {
                        'action': actions[idx],
                        'explanation': f"攻击决策: {explanations[idx] if idx < len(explanations) else '协同攻击'}",
                        'source': 'attack'
                    }
                else:
                    attack_results[aircraft_id] = {
                        'action': state['our_aircrafts'][aircraft_id].copy(),
                        'explanation': "攻击系统输出不足，保持原状态",
                        'source': 'default'
                    }
                    
        except Exception as e:
            print(f"攻击系统调用失败: {e}")
            # 攻击系统失败时，飞机保持原状态
            for aircraft_id in attack_aircraft_ids:
                if aircraft_id < len(state['our_aircrafts']):
                    attack_results[aircraft_id] = {
                        'action': state['our_aircrafts'][aircraft_id].copy(),
                        'explanation': f"攻击系统异常，保持原状态: {str(e)[:100]}",
                        'source': 'error'
                    }
        
        return attack_results
    
    def _integrate_results(self, defend_results: Dict, attack_results: Dict) -> Dict:
        """
        步骤5: 整合所有结果
        
        参数:
            defend_results: 防御结果字典
            attack_results: 攻击结果字典
        
        返回:
            整合后的结果字典
        """
        all_results = {}
        all_results.update(defend_results)
        all_results.update(attack_results)
        return all_results
    
    def _format_output(self, all_results: Dict, state: Dict, raw_actions: Dict) -> Dict:
        """
        步骤6: 格式化输出
        
        参数:
            all_results: 整合后的结果字典
            state: 原始状态
            raw_actions: 神经网络原始动作
        
        返回:
            格式化的输出结果
        """
        actions = []
        explanations = []
        
        # 按飞机ID顺序整理结果
        for i in range(len(state['our_aircrafts'])):
            if i in all_results and 'action' in all_results[i]:
                action = all_results[i]['action']
                # 确保动作包含决策标志（如果子系统没有添加的话）
                if isinstance(action, dict) and not any(key in action for key in DEFAULT_DECISION_FLAGS.keys()):
                    action.update(DEFAULT_DECISION_FLAGS.copy())
                actions.append(action)
                explanations.append(all_results[i]['explanation'])
            else:
                # 未处理的飞机保持原状态并添加默认决策标志
                default_action = state['our_aircrafts'][i].copy()
                if isinstance(default_action, dict):
                    default_action.update(DEFAULT_DECISION_FLAGS.copy())
                actions.append(default_action)
                explanations.append("神经网络未决策，保持原状态")
        
        # 生成决策总结
        decision_summary = self._generate_decision_summary(all_results, state, raw_actions)
        
        # 保存历史
        self.last_explanations = explanations
        self.last_decision_summary = decision_summary
        
        return {
            'actions': actions,
            'explanations': explanations,
            'decision_summary': decision_summary
        }
    
    def _generate_decision_summary(self, all_results: Dict, state: Dict, raw_actions: Dict) -> Dict:
        """生成决策总结"""
        defend_count = sum(1 for r in all_results.values() if r.get('source') == 'defend')
        attack_count = sum(1 for r in all_results.values() if r.get('source') == 'attack')
        corrected_count = sum(1 for r in all_results.values() if r.get('source') == 'default')
        error_count = sum(1 for r in all_results.values() if r.get('source') == 'error')
        
        # 统计神经网络原始决策
        original_defense_count = sum(1 for action_dict in raw_actions.values() 
                                   if action_dict.get('attack_decision', 1) == 0)
        original_attack_count = len(raw_actions) - original_defense_count
        
        return {
            'total_aircrafts': len(state['our_aircrafts']),
            'neural_decisions': {
                'original_defense': original_defense_count,
                'original_attack': original_attack_count
            },
            'final_decisions': {
                'defend_aircrafts': defend_count,
                'attack_aircrafts': attack_count,
                'default_aircrafts': corrected_count,
                'error_aircrafts': error_count
            },
            'missile_threats': len(state.get('missiles', [])),
            'decision_corrections': original_defense_count - defend_count,  # 多少防御决策被修正
            'processing_mode': 'neural_network_guided',
            'systems_status': {
                'neural_network': 'active',
                'expert_system': 'active'
            }
        }


# 便捷函数
def convert_neural_actions_to_expert_actions(neural_array, 
                                           action_nums: int,
                                           state: Dict,
                                           expert_system=None) -> Dict:
    """
    便捷函数：将神经网络数组输出转换为专家系统动作
    
    参数:
        neural_array: 神经网络输出的一维数组，长度为action_nums * max_agent_nums
        action_nums: 每个agent的动作维度数量
        state: 战场状态
        expert_system: ExpertSystem实例
    
    返回:
        专家系统格式的结果
    """
    converter = NeuralActionConverter(expert_system)
    return converter.convert_neural_actions_to_expert_actions(neural_array, action_nums, state, expert_system)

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
