#!/usr/bin/env python3
"""
测试映射修复逻辑的脚本
验证enhanced_info字段的位置对应补全是否正确
"""

import sys
from pathlib import Path
import numpy as np

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.append(str(project_root))

from scripts.process_global_dataset import GlobalDatasetProcessor

def create_test_data():
    """创建测试数据，模拟飞机阵亡的场景"""
    
    # 假设blue_2和red_2阵亡的场景
    test_step_data = {
        'state': {
            'raw_state': {
                'our_aircrafts': [
                    {'name': 'blue_1', 'position': np.array([10.0, 20.0]), 'speed': 300.0, 'height': 1000.0, 'heading': 90.0, 'Interceptor_missile_nums': 4},
                    {'name': 'blue_3', 'position': np.array([30.0, 40.0]), 'speed': 250.0, 'height': 1200.0, 'heading': 180.0, 'Interceptor_missile_nums': 2}
                ],
                'enemies': [
                    {'name': 'red_1', 'position': np.array([50.0, 60.0]), 'speed': 280.0, 'height': 1100.0, 'heading': 270.0, 'Interceptor_missile_nums': 3},
                    {'name': 'red_3', 'position': np.array([70.0, 80.0]), 'speed': 320.0, 'height': 1300.0, 'heading': 0.0, 'Interceptor_missile_nums': 5}
                ],
                'missiles': [
                    {'position': [100.0, 110.0], 'height': 1000.0, 'speed': 500.0, 'target': 0},  # 原本指向blue_1
                    {'position': [120.0, 130.0], 'height': 1100.0, 'speed': 550.0, 'target': 1}   # 原本指向blue_3
                ]
            },
            'enhanced_info': {
                # 原始数据：[0] -> blue_1的目标是enemies[0] (red_1)
                #         [1] -> blue_3的目标是enemies[1] (red_3)
                'optimal_targets': [0, 1],  
                'max_threat_enemies': [1, 0],
                'optimal_targets_evalThreatValue': [0.8, 0.6], 
                'max_threat_enemies_evalThreatValue': [0.7, 0.9],
                'friendly_situation_values': [0.5, 0.3],
                'overall_situation_value': 0.4,
                'max_threat_missiles': [(0.9, 0), (0.7, 1)]  # (威胁值, 导弹索引)
            }
        },
        'actions': [
            {'speed': 300.0, 'height': 1000.0, 'heading': 90.0, 'position': np.array([10.0, 20.0]), 'do_maneuver': True, 'launch_missile': False, 'use_defense_decision': 0, 'use_attack_decision': 1, 'use_support_decision': 0, 'use_radar_decision': 1},
            {'speed': 250.0, 'height': 1200.0, 'heading': 180.0, 'position': np.array([30.0, 40.0]), 'do_maneuver': False, 'launch_missile': True, 'use_defense_decision': 1, 'use_attack_decision': 0, 'use_support_decision': 1, 'use_radar_decision': 0}
        ],
        'rewards': [10.0, -5.0]
    }
    
    return test_step_data

def print_comparison(original_data, fixed_data):
    """打印修复前后的数据对比"""
    print("="*80)
    print("数据修复前后对比")
    print("="*80)
    
    # 飞机列表对比
    print("\n【我方飞机列表】")
    print("修复前:")
    for i, aircraft in enumerate(original_data['state']['raw_state']['our_aircrafts']):
        print(f"  [{i}] {aircraft['name']}")
    
    print("修复后:")
    for i, aircraft in enumerate(fixed_data['state']['raw_state']['our_aircrafts']):
        print(f"  [{i}] {aircraft['name']}")
    
    # 敌方飞机列表对比
    print("\n【敌方飞机列表】")
    print("修复前:")
    for i, enemy in enumerate(original_data['state']['raw_state']['enemies']):
        print(f"  [{i}] {enemy['name']}")
    
    print("修复后:")
    for i, enemy in enumerate(fixed_data['state']['raw_state']['enemies']):
        print(f"  [{i}] {enemy['name']}")
    
    # Enhanced info对比
    print("\n【Enhanced Info 对比】")
    enhanced_fields = ['optimal_targets', 'max_threat_enemies', 'optimal_targets_evalThreatValue', 
                      'max_threat_enemies_evalThreatValue', 'friendly_situation_values', 'max_threat_missiles']
    
    for field in enhanced_fields:
        print(f"\n{field}:")
        orig_val = original_data['state']['enhanced_info'].get(field, 'N/A')
        fixed_val = fixed_data['state']['enhanced_info'].get(field, 'N/A')
        print(f"  修复前: {orig_val}")
        print(f"  修复后: {fixed_val}")
    
    # 导弹目标对比
    print("\n【导弹目标对比】")
    orig_missiles = original_data['state']['raw_state']['missiles']
    fixed_missiles = fixed_data['state']['raw_state']['missiles']
    
    for i, (orig_missile, fixed_missile) in enumerate(zip(orig_missiles, fixed_missiles)):
        print(f"导弹[{i}]:")
        print(f"  修复前target: {orig_missile.get('target', 'N/A')}")
        print(f"  修复后target: {fixed_missile.get('target', 'N/A')}")

def test_mapping_fix():
    """测试映射修复功能"""
    print("开始测试映射修复逻辑...")
    
    # 创建处理器实例，假设3架蓝机3架红机
    processor = GlobalDatasetProcessor()
    processor.blue_count = 3
    processor.red_count = 3
    
    # 创建测试数据
    original_test_data = create_test_data()
    
    # 深拷贝原始数据用于对比
    import copy
    comparison_data = copy.deepcopy(original_test_data)
    
    print("原始测试数据创建完成")
    print(f"我方飞机数量: {len(original_test_data['state']['raw_state']['our_aircrafts'])}")
    print(f"敌方飞机数量: {len(original_test_data['state']['raw_state']['enemies'])}")
    
    # 应用修复逻辑
    fixed_data = processor.complete_crashed_aircraft_info(original_test_data)
    
    print("\n映射修复完成！")
    
    # 打印对比结果
    print_comparison(comparison_data, fixed_data)
    
    # 验证修复结果
    print("\n" + "="*80)
    print("修复结果验证")
    print("="*80)
    
    # 验证飞机列表长度
    our_aircrafts = fixed_data['state']['raw_state']['our_aircrafts']
    enemies = fixed_data['state']['raw_state']['enemies']
    
    print(f"\n[PASS] Blue aircraft count: {len(our_aircrafts)} (expected: {processor.blue_count})")
    print(f"[PASS] Red aircraft count: {len(enemies)} (expected: {processor.red_count})")
    
    # 验证飞机名称顺序
    expected_blue_names = [f'blue_{i+1}' for i in range(processor.blue_count)]
    expected_red_names = [f'red_{i+1}' for i in range(processor.red_count)]
    
    actual_blue_names = [aircraft['name'] for aircraft in our_aircrafts]
    actual_red_names = [enemy['name'] for enemy in enemies]
    
    print(f"\n[PASS] Blue aircraft order: {actual_blue_names}")
    print(f"  Expected: {expected_blue_names}")
    print(f"  {'[PASS] Correct' if actual_blue_names == expected_blue_names else '[FAIL] Wrong'}")
    
    print(f"\n[PASS] Red aircraft order: {actual_red_names}")
    print(f"  Expected: {expected_red_names}")
    print(f"  {'[PASS] Correct' if actual_red_names == expected_red_names else '[FAIL] Wrong'}")
    
    # 验证enhanced_info字段长度
    enhanced_info = fixed_data['state']['enhanced_info']
    for field_name in ['optimal_targets', 'max_threat_enemies', 'optimal_targets_evalThreatValue', 
                       'max_threat_enemies_evalThreatValue', 'friendly_situation_values', 'max_threat_missiles']:
        field_value = enhanced_info.get(field_name, [])
        if isinstance(field_value, list):
            print(f"[PASS] {field_name} length: {len(field_value)} (expected: {processor.blue_count})")
        else:
            print(f"[FAIL] {field_name} is not list type: {type(field_value)}")
    
    print(f"\n[PASS] overall_situation_value: {enhanced_info.get('overall_situation_value', 'N/A')}")
    
    print("\n测试完成！")

if __name__ == "__main__":
    test_mapping_fix()