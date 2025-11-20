"""
攻防结合专家系统完整测试代码
展示攻击系统（NSGA优化）和防御系统（DE优化）的协同工作
设计包含我方飞机、敌方飞机、敌方导弹的复杂战场场景
"""

import numpy as np
import yaml
import time
from typing import Dict, List, Any, Tuple
from common.registry import build
from expert.attack_expertsystem import ExpertSystem as AttackExpertSystem
from expert.defend_expertsystem import DefendExpertSystem
from expert.optimize.explanation_generator import create_explanation_generator


class ComprehensiveExpertSystemTest:
    """攻防结合专家系统测试类"""
    
    def __init__(self):
        """初始化测试系统"""
        self.attack_system = None
        self.defend_system = None
        self.scenario_data = None
        self.results = {}
        
    def initialize_systems(self):
        """初始化攻击和防御专家系统"""
        print("=" * 80)
        print("初始化攻防结合专家系统")
        print("=" * 80)
        
        # 初始化攻击专家系统（使用NSGA优化）
        print("\n1. 初始化攻击专家系统...")
        try:
            with open('configs/attack_expert.yaml', 'r', encoding='utf-8') as f:
                attack_config = yaml.safe_load(f)
            
            # 构建攻击系统
            self.attack_system = build(attack_config, 'attack_system')
            print(f"✓ 攻击系统初始化成功")
            print(f"  - 优化算法: NSGA-II")
            print(f"  - 运行模式: {self.attack_system.mode}")
            print(f"  - 威胁模型: {type(self.attack_system.threat_model).__name__}")
            
        except Exception as e:
            print(f"✗ 攻击系统初始化失败: {e}")
            return False
        
        # 初始化防御专家系统（使用DE优化）
        print("\n2. 初始化防御专家系统...")
        try:
            with open('configs/defend_expert.yaml', 'r', encoding='utf-8') as f:
                defend_config = yaml.safe_load(f)
            
            # 从配置构建防御系统
            self.defend_system = build(defend_config, 'defend_system')
            print(f"✓ 防御系统初始化成功")
            print(f"  - 优化算法: DE (差分进化)")
            print(f"  - 运行模式: {self.defend_system.mode}")
            print(f"  - 威胁模型: {type(self.defend_system.threat_model).__name__}")
            
        except Exception as e:
            print(f"✗ 防御系统初始化失败: {e}")
            # 使用默认配置创建防御系统
            self.defend_system = DefendExpertSystem(mode="de", verbose=True)
            print("✓ 使用默认配置创建防御系统")
        
        return True
    
    def create_battle_scenario(self) -> Dict[str, Any]:
        """创建攻防结合的复杂战场场景"""
        print("\n" + "=" * 60)
        print("创建复杂战场场景")
        print("=" * 60)
        
        # 我方飞机编队（5架）
        our_aircrafts = [
            {
                'speed': 280, 
                'height': 8000, 
                'heading': 45, 
                'position': np.array([10.0, 15.0])
            },
            {
                'speed': 275, 
                'height': 8200, 
                'heading': 90, 
                'position': np.array([12.0, 18.0])
            },
            {
                'speed': 285, 
                'height': 7800, 
                'heading': 30, 
                'position': np.array([8.0, 12.0])
            },
            {
                'speed': 290, 
                'height': 8100, 
                'heading': 60, 
                'position': np.array([15.0, 20.0])
            },
            {
                'speed': 295, 
                'height': 8300, 
                'heading': 75, 
                'position': np.array([18.0, 22.0])
            }
        ]
        
        # 敌方飞机编队（3架）
        enemies = [
            {
                'speed': 260, 
                'height': 7500, 
                'heading': 225, 
                'position': np.array([50.0, 45.0])
            },
            {
                'speed': 255, 
                'height': 7600, 
                'heading': 210, 
                'position': np.array([55.0, 50.0])
            },
            {
                'speed': 265, 
                'height': 7400, 
                'heading': 200, 
                'position': np.array([48.0, 42.0])
            }
        ]
        
        # 敌方导弹（针对我方飞机的威胁）
        missiles = [
            {
                "position": [25, 20],  # 接近我方飞机0
                "height": 7900, 
                "speed": 300, 
                "target": 0  # 锁定我方飞机0
            },
            {
                "position": [30, 25],  # 接近我方飞机0
                "height": 8000, 
                "speed": 320, 
                "target": 0  # 锁定我方飞机0
            },
            {
                "position": [35, 30],  # 接近我方飞机1
                "height": 8100, 
                "speed": 280, 
                "target": 1  # 锁定我方飞机1
            },
            {
                "position": [20, 25],  # 接近我方飞机2
                "height": 7800, 
                "speed": 290, 
                "target": 2  # 锁定我方飞机2
            }
        ]
        
        # 构建完整场景
        scenario = {
            'our_aircrafts': our_aircrafts,
            'enemies': enemies,
            'missiles': missiles,
            # 锁定状态：表示哪些我方飞机被导弹锁定
            'locked_status': [True, True, True, False, False],  # 前3架被锁定，后2架未被锁定
            # 威胁分析
            'threat_analysis': {
                'high_threat_aircrafts': [0, 1],  # 飞机0和1面临高威胁（多导弹锁定）
                'medium_threat_aircrafts': [2],   # 飞机2面临中等威胁（单导弹锁定）
                'low_threat_aircrafts': [3, 4]    # 飞机3和4威胁较低（未被锁定）
            }
        }
        
        # 打印场景信息
        print(f"✓ 战场场景创建完成")
        print(f"  我方飞机: {len(our_aircrafts)} 架")
        print(f"  敌方飞机: {len(enemies)} 架")
        print(f"  敌方导弹: {len(missiles)} 枚")
        print(f"  锁定状态: {sum(scenario['locked_status'])} 架被锁定")
        
        print(f"\n威胁分布详情:")
        print(f"  高威胁飞机: {scenario['threat_analysis']['high_threat_aircrafts']} (多导弹锁定)")
        print(f"  中威胁飞机: {scenario['threat_analysis']['medium_threat_aircrafts']} (单导弹锁定)")
        print(f"  低威胁飞机: {scenario['threat_analysis']['low_threat_aircrafts']} (未被锁定)")
        
        self.scenario_data = scenario
        return scenario
    
    def execute_defense_optimization(self, scenario: Dict[str, Any]) -> Dict[str, Any]:
        """执行防御优化（处理被锁定的飞机）"""
        print("\n" + "=" * 60)
        print("执行防御优化（DE算法）")
        print("=" * 60)
        
        defense_results = {}
        
        # 获取被锁定的飞机
        locked_aircrafts = []
        for i, is_locked in enumerate(scenario['locked_status']):
            if is_locked:
                locked_aircrafts.append(i)
        
        print(f"需要防御优化的飞机: {locked_aircrafts}")
        
        # 对每架被锁定的飞机执行防御优化
        for aircraft_id in locked_aircrafts:
            print(f"\n--- 优化飞机 {aircraft_id} 的防御策略 ---")
            
            # 构建单机防御状态
            aircraft = scenario['our_aircrafts'][aircraft_id]
            # 筛选威胁该飞机的导弹
            relevant_missiles = [m for m in scenario['missiles'] if m.get('target') == aircraft_id]
            
            defense_state = {
                'aircraft': aircraft,
                'missiles': relevant_missiles
            }
            
            print(f"飞机{aircraft_id}面临{len(relevant_missiles)}枚导弹威胁")
            
            # 执行防御优化
            start_time = time.time()
            defense_result = self.defend_system.process(defense_state)
            optimization_time = time.time() - start_time
            
            # 获取威胁分析
            threat_analysis = self.defend_system.get_threat_analysis(aircraft, relevant_missiles)
            
            # 获取优化解释
            comprehensive_explanation = self.defend_system.get_comprehensive_explanation(defense_state)
            
            # 计算防御效果
            original_threat = self.defend_system.evaluate_current_threat(aircraft, relevant_missiles)
            
            # 提取实际的飞机状态（处理行为树模式返回的字典结构）
            if isinstance(defense_result, dict) and "action" in defense_result:
                # 行为树模式返回的结构
                actual_aircraft_state = defense_result["action"]
            else:
                # DE优化模式直接返回飞机状态
                actual_aircraft_state = defense_result
            
            optimized_threat = self.defend_system.evaluate_current_threat(actual_aircraft_state, relevant_missiles)
            threat_reduction = ((original_threat - optimized_threat) / original_threat * 100) if original_threat > 0 else 0
            
            defense_results[aircraft_id] = {
                'original_state': aircraft,
                'optimized_state': defense_result,
                'threat_analysis': threat_analysis,
                'optimization_time': optimization_time,
                'threat_reduction': threat_reduction,
                'explanation': comprehensive_explanation,
                'missiles_count': len(relevant_missiles)
            }
            
            print(f"  原始威胁度: {original_threat:.4f}")
            print(f"  优化后威胁度: {optimized_threat:.4f}")
            print(f"  威胁降低: {threat_reduction:.1f}%")
            print(f"  优化耗时: {optimization_time:.3f}秒")
            
            # 详细动作输出
            self._print_defense_action_details(aircraft_id, aircraft, actual_aircraft_state, relevant_missiles)
        
        return defense_results
    
    def execute_attack_optimization(self, scenario: Dict[str, Any], defense_results: Dict[str, Any]) -> Dict[str, Any]:
        """执行攻击优化（处理未被锁定的飞机和整体战术）"""
        print("\n" + "=" * 60)
        print("执行攻击优化（NSGA-II算法）")
        print("=" * 60)
        
        # 更新场景：将防御优化后的飞机状态合并
        updated_scenario = scenario.copy()
        updated_aircrafts = scenario['our_aircrafts'].copy()
        
        for aircraft_id, defense_result in defense_results.items():
            # 提取实际的飞机状态（处理行为树模式返回的字典结构）
            if isinstance(defense_result['optimized_state'], dict) and "action" in defense_result['optimized_state']:
                # 行为树模式返回的结构
                actual_aircraft_state = defense_result['optimized_state']["action"]
            else:
                # DE优化模式直接返回飞机状态
                actual_aircraft_state = defense_result['optimized_state']
            
            updated_aircrafts[aircraft_id] = actual_aircraft_state
        
        updated_scenario['our_aircrafts'] = updated_aircrafts
        
        # 执行攻击优化
        print(f"对{len(updated_scenario['our_aircrafts'])}架飞机执行攻击优化...")
        
        start_time = time.time()
        
        # 使用攻击系统进行优化（确保使用优化模式）
        if self.attack_system.mode == 'optimization':
            # 优化模式 - 使用NSGA-II算法
            pareto_solutions = self.attack_system.optimization_module.process_state(updated_scenario)
            
            # 选择最优解
            if pareto_solutions:
                selected_solution = self.attack_system._select_by_utopia(pareto_solutions)
                attack_result = {
                    'actions': selected_solution,
                    'pareto_solutions': pareto_solutions,
                    'mode': 'optimization'
                }
            else:
                attack_result = {
                    'actions': updated_scenario['our_aircrafts'],
                    'pareto_solutions': [],
                    'mode': 'optimization'
                }
        else:
            # 备用：行为树模式（不应该执行到这里）
            print("⚠️ 警告：攻击系统处于行为树模式，但配置要求使用优化模式")
            attack_result = self.attack_system.get_all_friendly_actions(updated_scenario)
            attack_result = {
                'actions': attack_result,
                'mode': 'behavior_tree'
            }
        
        optimization_time = time.time() - start_time
        
        # 生成攻击优化解释
        if hasattr(self.attack_system.optimization_module, 'generate_explanation') and 'pareto_solutions' in attack_result:
            attack_explanation = self.attack_system.optimization_module.generate_explanation(
                attack_result['pareto_solutions'], updated_scenario
            )
        else:
            attack_explanation = {
                'text_explanation': '攻击系统使用多目标优化生成最优战术方案',
                'optimization_type': 'NSGA-II'
            }
        
        # 获取战术评估
        if hasattr(self.attack_system, 'get_comprehensive_explanation'):
            comprehensive_explanation = self.attack_system.get_comprehensive_explanation(updated_scenario)
        else:
            comprehensive_explanation = attack_explanation
        
        attack_results = {
            'optimized_actions': attack_result['actions'],
            'optimization_time': optimization_time,
            'explanation': attack_explanation,
            'comprehensive_explanation': comprehensive_explanation,
            'mode': attack_result['mode'],
            'updated_scenario': updated_scenario
        }
        
        print(f"✓ 攻击优化完成")
        print(f"  优化算法: NSGA-II多目标优化")
        print(f"  优化耗时: {optimization_time:.3f}秒")
        print(f"  运行模式: {attack_result['mode']}")
        
        if 'pareto_solutions' in attack_result:
            print(f"  Pareto解数量: {len(attack_result['pareto_solutions'])}")
        
        # 详细攻击动作输出
        self._print_attack_action_details(updated_scenario, attack_result)
        
        return attack_results
    
    def _print_defense_action_details(self, aircraft_id: int, original_aircraft: Dict, 
                                    optimized_aircraft: Dict, missiles: List[Dict]):
        """打印防御动作详细信息"""
        print(f"\n  📊 飞机{aircraft_id}防御动作详情:")
        
        # 原始状态
        orig_pos = original_aircraft['position']
        orig_height = original_aircraft['height']
        orig_speed = original_aircraft['speed']
        orig_heading = original_aircraft.get('heading', 0)
        
        # 优化后状态
        opt_pos = optimized_aircraft['position']
        opt_height = optimized_aircraft['height']
        opt_speed = optimized_aircraft['speed']
        opt_heading = optimized_aircraft.get('heading', 0)
        
        # 计算变化量
        pos_change = np.array(opt_pos) - np.array(orig_pos)
        height_change = opt_height - orig_height
        speed_change = opt_speed - orig_speed
        heading_change = opt_heading - orig_heading
        
        # 计算移动距离和方向
        horizontal_distance = np.linalg.norm(pos_change)
        if horizontal_distance > 0.1:
            direction = np.arctan2(pos_change[1], pos_change[0]) * 180 / np.pi
            direction = (direction + 360) % 360
            direction_desc = self._get_direction_description(direction)
        else:
            direction_desc = "无明显水平移动"
        
        print(f"    🛫 原始状态: 位置{orig_pos}, 高度{orig_height}米, 速度{orig_speed}节, 航向{orig_heading}°")
        print(f"    🎯 优化状态: 位置{opt_pos}, 高度{opt_height}米, 速度{opt_speed}节, 航向{opt_heading}°")
        print(f"    📍 位置变化: {direction_desc}, 距离{horizontal_distance:.1f}单位")
        print(f"    ⬆️  高度变化: {height_change:+.0f}米 ({'爬升' if height_change > 0 else '下降' if height_change < 0 else '保持'})")
        print(f"    💨 速度变化: {speed_change:+.0f}节 ({'加速' if speed_change > 0 else '减速' if speed_change < 0 else '保持'})")
        print(f"    🧭 航向变化: {heading_change:+.0f}° ({'右转' if heading_change > 0 else '左转' if heading_change < 0 else '保持'})")
        
        # 规避策略分析
        strategy_type = self._analyze_evasion_strategy(pos_change, height_change, speed_change)
        print(f"    🛡️  规避策略: {strategy_type}")
        
        # 威胁源分析
        if missiles:
            closest_missile = min(missiles, key=lambda m: np.linalg.norm(np.array(m['position']) - np.array(orig_pos)))
            missile_pos = closest_missile['position']
            missile_direction = np.arctan2(missile_pos[1] - orig_pos[1], missile_pos[0] - orig_pos[0]) * 180 / np.pi
            missile_direction = (missile_direction + 360) % 360
            
            print(f"    🚀 主要威胁: 导弹位置{missile_pos}, 方向{self._get_direction_description(missile_direction)}")
    
    def _print_attack_action_details(self, scenario: Dict, attack_result: Dict):
        """打印攻击动作详细信息"""
        print(f"\n  📊 攻击动作详情:")
        
        our_aircrafts = scenario['our_aircrafts']
        enemies = scenario['enemies']
        
        # 获取动作数据
        if 'actions' in attack_result:
            actions = attack_result['actions']
        else:
            actions = attack_result.get('optimized_actions', our_aircrafts)
        
        # 确保actions是列表格式
        if not isinstance(actions, list):
            actions = [actions] * len(our_aircrafts)
        
        # 为每架飞机输出攻击动作
        for i, aircraft in enumerate(our_aircrafts):
            print(f"\n    ✈️  飞机{i}攻击指令:")
            
            if i < len(actions):
                action = actions[i]
                
                # 分析动作变化
                if isinstance(action, dict):
                    orig_pos = aircraft['position']
                    action_pos = action.get('position', orig_pos)
                    
                    if hasattr(action_pos, '__iter__') and len(action_pos) >= 2:
                        pos_change = np.array(action_pos) - np.array(orig_pos)
                        movement_distance = np.linalg.norm(pos_change)
                        
                        if movement_distance > 0.1:
                            direction = np.arctan2(pos_change[1], pos_change[0]) * 180 / np.pi
                            direction = (direction + 360) % 360
                            movement_desc = f"{self._get_direction_description(direction)}方向移动{movement_distance:.1f}单位"
                        else:
                            movement_desc = "保持当前位置"
                        
                        print(f"      📍 战术移动: {movement_desc}")
                        print(f"      🎯 优化位置: {action_pos}")
                    else:
                        print(f"      📍 战术移动: 保持原有态势")
                else:
                    print(f"      📍 战术移动: 保持原有态势")
            
            # 目标分配分析
            target_assignment = self._analyze_target_assignment(i, aircraft, enemies)
            print(f"      🎯 推荐目标: {target_assignment}")
            
            # 战术建议
            tactical_advice = self._generate_tactical_advice(i, aircraft, enemies, scenario)
            print(f"      ⚔️  战术建议: {tactical_advice}")
    
    def _get_direction_description(self, angle_degrees: float) -> str:
        """将角度转换为方向描述"""
        angle = angle_degrees % 360
        
        if 337.5 <= angle or angle < 22.5:
            return "正东"
        elif 22.5 <= angle < 67.5:
            return "东北"
        elif 67.5 <= angle < 112.5:
            return "正北"
        elif 112.5 <= angle < 157.5:
            return "西北"
        elif 157.5 <= angle < 202.5:
            return "正西"
        elif 202.5 <= angle < 247.5:
            return "西南"
        elif 247.5 <= angle < 292.5:
            return "正南"
        elif 292.5 <= angle < 337.5:
            return "东南"
        else:
            return f"{angle:.0f}°方向"
    
    def _analyze_evasion_strategy(self, pos_change: np.ndarray, height_change: float, speed_change: float) -> str:
        """分析规避策略类型"""
        horizontal_movement = np.linalg.norm(pos_change)
        
        strategies = []
        
        if horizontal_movement > 5.0:
            strategies.append("水平机动")
        
        if abs(height_change) > 300:
            if height_change > 0:
                strategies.append("爬升机动")
            else:
                strategies.append("俯冲机动")
        
        if abs(speed_change) > 15:
            if speed_change > 0:
                strategies.append("加速脱离")
            else:
                strategies.append("减速规避")
        
        if not strategies:
            return "微调优化"
        
        return " + ".join(strategies)
    
    def _analyze_target_assignment(self, aircraft_idx: int, aircraft: Dict, enemies: List[Dict]) -> str:
        """分析目标分配"""
        if not enemies:
            return "无可攻击目标"
        
        aircraft_pos = np.array(aircraft['position'])
        
        # 计算到各敌机的距离
        distances = []
        for i, enemy in enumerate(enemies):
            enemy_pos = np.array(enemy['position'])
            distance = np.linalg.norm(aircraft_pos - enemy_pos)
            distances.append((i, distance))
        
        # 按距离排序
        distances.sort(key=lambda x: x[1])
        
        closest_enemy_idx, closest_distance = distances[0]
        
        # 根据距离和态势给出建议
        if closest_distance < 30:
            priority = "高优先级"
        elif closest_distance < 60:
            priority = "中优先级"
        else:
            priority = "低优先级"
        
        return f"敌机{closest_enemy_idx} (距离{closest_distance:.1f}单位, {priority})"
    
    def _generate_tactical_advice(self, aircraft_idx: int, aircraft: Dict, enemies: List[Dict], scenario: Dict) -> str:
        """生成战术建议"""
        locked_status = scenario.get('locked_status', [])
        
        if aircraft_idx < len(locked_status) and locked_status[aircraft_idx]:
            return "优先执行防御规避，规避完成后寻机攻击"
        
        aircraft_pos = np.array(aircraft['position'])
        
        if not enemies:
            return "无敌机威胁，保持警戒态势"
        
        # 计算与敌机的态势
        enemy_distances = [np.linalg.norm(aircraft_pos - np.array(enemy['position'])) for enemy in enemies]
        min_distance = min(enemy_distances)
        
        if min_distance < 25:
            return "近距离接触，建议立即攻击"
        elif min_distance < 50:
            return "中距离接触，建议占据有利位置后攻击"
        else:
            return "远距离接触，建议快速接近并寻找攻击机会"

    def generate_comprehensive_explanation(self, scenario: Dict[str, Any],
                                         defense_results: Dict[str, Any], 
                                         attack_results: Dict[str, Any]) -> str:
        """生成综合决策解释"""
        explanation_parts = []
        
        # 场景分析
        explanation_parts.append("=== 战场态势分析 ===")
        locked_count = sum(scenario['locked_status'])
        total_aircraft = len(scenario['our_aircrafts'])
        
        explanation_parts.append(
            f"检测到复杂战场环境：我方{total_aircraft}架飞机对阵敌方{len(scenario['enemies'])}架飞机，"
            f"同时面临{len(scenario['missiles'])}枚敌方导弹威胁。"
            f"其中{locked_count}架我方飞机被导弹锁定，需要紧急防御。"
        )
        
        # 防御决策解释
        explanation_parts.append("\n=== 防御优化决策 ===")
        total_threat_reduction = 0
        defense_count = 0
        
        for aircraft_id, defense_result in defense_results.items():
            threat_reduction = defense_result['threat_reduction']
            missiles_count = defense_result['missiles_count']
            total_threat_reduction += threat_reduction
            defense_count += 1
            
            explanation_parts.append(
                f"飞机{aircraft_id}: 面临{missiles_count}枚导弹威胁，"
                f"采用DE优化算法生成逃逸策略，威胁度降低{threat_reduction:.1f}%。"
            )
        
        avg_threat_reduction = total_threat_reduction / defense_count if defense_count > 0 else 0
        explanation_parts.append(f"防御优化平均威胁降低幅度: {avg_threat_reduction:.1f}%")
        
        # 攻击决策解释
        explanation_parts.append("\n=== 攻击优化决策 ===")
        attack_explanation = attack_results['explanation']
        explanation_parts.append(
            f"基于防御优化后的新态势，使用NSGA-II多目标优化算法制定攻击策略。"
            f"{attack_explanation.get('text_explanation', '')}"
        )
        
        # 总体效果评估
        explanation_parts.append("\n=== 决策效果评估 ===")
        unlocked_aircraft = [i for i, locked in enumerate(scenario['locked_status']) if not locked]
        
        explanation_parts.append(
            f"攻防结合决策完成。{len(defense_results)}架飞机完成威胁规避，"
            f"威胁度平均降低{avg_threat_reduction:.1f}%；"
            f"包括{len(unlocked_aircraft)}架未受威胁飞机在内的全部兵力"
            f"获得优化的攻击战术方案，实现了生存性和攻击效能的双重提升。"
        )
        
        # 战术建议
        explanation_parts.append("\n=== 战术建议 ===")
        if avg_threat_reduction > 50:
            explanation_parts.append("防御效果优秀，建议继续执行当前规避策略。")
        elif avg_threat_reduction > 20:
            explanation_parts.append("防御效果良好，建议保持警戒并准备二次机动。")
        else:
            explanation_parts.append("防御效果有限，建议考虑更激进的规避措施或寻求支援。")
        
        if len(unlocked_aircraft) > 0:
            explanation_parts.append(
                f"建议充分利用{len(unlocked_aircraft)}架未受威胁飞机的攻击优势，"
                f"在确保安全的前提下主动出击。"
            )
        
        return '\n'.join(explanation_parts)
    
    def run_comprehensive_test(self):
        """运行完整的攻防结合测试"""
        print("攻防结合专家系统综合测试")
        print("=" * 80)
        print("本测试展示了NSGA-II攻击优化和DE防御优化的协同工作")
        print("=" * 80)
        
        # 1. 初始化系统
        if not self.initialize_systems():
            print("系统初始化失败，测试终止")
            return
        
        # 2. 创建战场场景
        scenario = self.create_battle_scenario()
        
        # 3. 执行防御优化
        defense_results = self.execute_defense_optimization(scenario)
        
        # 4. 执行攻击优化
        attack_results = self.execute_attack_optimization(scenario, defense_results)
        
        # 5. 生成综合解释
        print("\n" + "=" * 80)
        print("综合决策解释与效果分析")
        print("=" * 80)
        
        comprehensive_explanation = self.generate_comprehensive_explanation(
            scenario, defense_results, attack_results
        )
        print(comprehensive_explanation)
        
        # 6. 性能统计
        self.print_performance_statistics(defense_results, attack_results)
        
        # 7. 保存结果
        self.results = {
            'scenario': scenario,
            'defense_results': defense_results,
            'attack_results': attack_results,
            'comprehensive_explanation': comprehensive_explanation
        }
        
        print(f"\n" + "=" * 80)
        print("测试完成")
        print("=" * 80)
        
        return self.results
    
    def print_performance_statistics(self, defense_results: Dict, attack_results: Dict):
        """打印性能统计信息"""
        print("\n" + "=" * 60)
        print("性能统计")
        print("=" * 60)
        
        # 防御性能统计
        total_defense_time = sum(result['optimization_time'] for result in defense_results.values())
        avg_defense_time = total_defense_time / len(defense_results) if defense_results else 0
        
        print(f"防御优化性能:")
        print(f"  处理飞机数量: {len(defense_results)}")
        print(f"  总优化时间: {total_defense_time:.3f}秒")
        print(f"  平均优化时间: {avg_defense_time:.3f}秒/架")
        
        # 攻击性能统计
        attack_time = attack_results['optimization_time']
        aircraft_count = len(attack_results['updated_scenario']['our_aircrafts'])
        
        print(f"\n攻击优化性能:")
        print(f"  处理飞机数量: {aircraft_count}")
        print(f"  优化时间: {attack_time:.3f}秒")
        print(f"  平均时间: {attack_time/aircraft_count:.3f}秒/架")
        
        # 整体性能
        total_time = total_defense_time + attack_time
        print(f"\n整体性能:")
        print(f"  总处理时间: {total_time:.3f}秒")
        print(f"  平均处理时间: {total_time/aircraft_count:.3f}秒/架")
        
        # 威胁降低效果统计
        threat_reductions = [result['threat_reduction'] for result in defense_results.values()]
        if threat_reductions:
            avg_reduction = sum(threat_reductions) / len(threat_reductions)
            max_reduction = max(threat_reductions)
            min_reduction = min(threat_reductions)
            
            print(f"\n威胁降低效果:")
            print(f"  平均威胁降低: {avg_reduction:.1f}%")
            print(f"  最大威胁降低: {max_reduction:.1f}%")
            print(f"  最小威胁降低: {min_reduction:.1f}%")
    
    def demonstrate_individual_explanations(self):
        """演示各系统的详细解释功能"""
        if not self.results:
            print("请先运行综合测试")
            return
        
        print("\n" + "=" * 80)
        print("详细解释演示")
        print("=" * 80)
        
        # 防御系统解释演示
        print("\n" + "=" * 60)
        print("防御系统详细解释")
        print("=" * 60)
        
        for aircraft_id, defense_result in self.results['defense_results'].items():
            print(f"\n--- 飞机{aircraft_id}防御决策解释 ---")
            explanation = defense_result['explanation']
            print(explanation.get('comprehensive_text', '无详细解释'))
        
        # 攻击系统解释演示
        print("\n" + "=" * 60)
        print("攻击系统详细解释")
        print("=" * 60)
        
        attack_explanation = self.results['attack_results']['comprehensive_explanation']
        print(attack_explanation.get('comprehensive_text', '无详细解释'))


def create_scenario_variants():
    """创建多种场景变体用于测试"""
    scenarios = {}
    
    # 场景1：轻微威胁场景
    scenarios['light_threat'] = {
        'our_aircrafts': [
            {'speed': 270, 'height': 8000, 'heading': 0, 'position': np.array([10.0, 10.0])},
            {'speed': 275, 'height': 8100, 'heading': 45, 'position': np.array([15.0, 15.0])}
        ],
        'enemies': [
            {'speed': 250, 'height': 7500, 'heading': 180, 'position': np.array([60.0, 60.0])}
        ],
        'missiles': [
            {"position": [40, 35], "height": 7800, "speed": 280, "target": 0}
        ],
        'locked_status': [True, False]
    }
    
    # 场景2：高威胁场景
    scenarios['high_threat'] = {
        'our_aircrafts': [
            {'speed': 260, 'height': 7500, 'heading': 90, 'position': np.array([5.0, 5.0])},
            {'speed': 265, 'height': 7600, 'heading': 45, 'position': np.array([8.0, 8.0])},
            {'speed': 270, 'height': 7700, 'heading': 0, 'position': np.array([10.0, 10.0])}
        ],
        'enemies': [
            {'speed': 280, 'height': 8000, 'heading': 225, 'position': np.array([25.0, 25.0])},
            {'speed': 285, 'height': 7900, 'heading': 210, 'position': np.array([30.0, 30.0])}
        ],
        'missiles': [
            {"position": np.array([15, 12]), "height": 7600, "speed": 320, "target": 0},
            {"position": np.array([18, 15]), "height": 7650, "speed": 310, "target": 0},
            {"position": np.array([20, 18]), "height": 7700, "speed": 300, "target": 1},
            {"position": np.array([22, 20]), "height": 7750, "speed": 295, "target": 2}
        ],
        'locked_status': [True, True, True]
    }
    
    # 场景3：无威胁攻击场景
    scenarios['attack_only'] = {
        'our_aircrafts': [
            {'speed': 280, 'height': 8000, 'heading': 30, 'position': np.array([0.0, 0.0])},
            {'speed': 285, 'height': 8100, 'heading': 60, 'position': np.array([5.0, 5.0])},
            {'speed': 275, 'height': 7900, 'heading': 0, 'position': np.array([10.0, 0.0])}
        ],
        'enemies': [
            {'speed': 260, 'height': 7500, 'heading': 180, 'position': np.array([50.0, 40.0])},
            {'speed': 255, 'height': 7600, 'heading': 200, 'position': np.array([55.0, 45.0])}
        ],
        'missiles': [],  # 无导弹威胁
        'locked_status': [False, False, False]
    }
    
    return scenarios


def run_multiple_scenario_tests():
    """运行多场景测试"""
    print("=" * 100)
    print("多场景攻防结合专家系统测试")
    print("=" * 100)
    
    scenarios = create_scenario_variants()
    
    for scenario_name, scenario_data in scenarios.items():
        print(f"\n{'=' * 50}")
        print(f"测试场景: {scenario_name}")
        print(f"{'=' * 50}")
        
        # 创建测试实例
        test_system = ComprehensiveExpertSystemTest()
        
        # 初始化系统
        if not test_system.initialize_systems():
            continue
        
        # 设置场景数据
        test_system.scenario_data = scenario_data
        
        # 执行测试
        if sum(scenario_data['locked_status']) > 0:
            # 有威胁，执行防御+攻击
            defense_results = test_system.execute_defense_optimization(scenario_data)
            attack_results = test_system.execute_attack_optimization(scenario_data, defense_results)
        else:
            # 无威胁，仅执行攻击
            print("\n无导弹威胁，仅执行攻击优化...")
            defense_results = {}
            attack_results = test_system.execute_attack_optimization(scenario_data, {})
        
        # 生成解释
        comprehensive_explanation = test_system.generate_comprehensive_explanation(
            scenario_data, defense_results, attack_results
        )
        print(f"\n{comprehensive_explanation}")


def main():
    """主函数"""
    print("选择测试模式:")
    print("1. 综合测试 (推荐)")
    print("2. 多场景测试")
    print("3. 详细解释演示")
    
    choice = input("请输入选择 (1-3): ").strip()
    
    if choice == '1':
        # 综合测试
        test_system = ComprehensiveExpertSystemTest()
        results = test_system.run_comprehensive_test()
        
        # 演示详细解释
        test_system.demonstrate_individual_explanations()
        
    elif choice == '2':
        # 多场景测试
        run_multiple_scenario_tests()
        
    elif choice == '3':
        # 详细解释演示
        test_system = ComprehensiveExpertSystemTest()
        results = test_system.run_comprehensive_test()
        test_system.demonstrate_individual_explanations()
        
    else:
        print("无效选择，运行默认综合测试...")
        test_system = ComprehensiveExpertSystemTest()
        test_system.run_comprehensive_test()


if __name__ == "__main__":
    main()
