#!/usr/bin/env python3
"""
分布式仿真启动脚本
支持同时启动服务器和多个客户端
"""

import subprocess
import time
import sys
import os
import yaml
import argparse
from typing import List, Dict


class SimulationLauncher:
    def __init__(self, server_config: str = "configs/server_config.yaml", 
                 client_config: str = "configs/client_config.yaml"):
        self.server_config = server_config
        self.client_config = client_config
        self.processes: List[subprocess.Popen] = []
        
        # 加载服务器配置获取飞机数量
        self.blue_agents_count = self._get_blue_agents_count()
        
    def _get_blue_agents_count(self) -> int:
        """从服务器配置获取友方飞机数量"""
        try:
            # 尝试从服务器配置文件获取（如果有相关配置）
            with open(self.server_config, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            
            # 默认2架飞机，可以通过配置文件覆盖
            return config.get('blue_agents_count', 2)
        except:
            # 默认值
            return 2
    
    def start_server(self):
        """启动服务器"""
        print(f"启动服务器...")
        try:
            server_process = subprocess.Popen([
                sys.executable, 'integrated_server.py',
                '--config', self.server_config
            ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            
            self.processes.append(server_process)
            print(f"服务器启动成功，PID: {server_process.pid}")
            
            # 等待服务器启动
            time.sleep(3)
            return server_process
            
        except Exception as e:
            print(f"启动服务器失败: {e}")
            return None
    
    def start_clients(self, decision_modes: List[str] = None):
        """启动客户端"""
        if decision_modes is None:
            decision_modes = ['expert_system'] * self.blue_agents_count
        
        client_processes = []
        
        for i in range(self.blue_agents_count):
            aircraft_id = f'blue{i + 1}'
            decision_mode = decision_modes[i] if i < len(decision_modes) else 'expert_system'
            
            print(f"启动客户端 {aircraft_id}，决策模式: {decision_mode}")
            
            try:
                # 为每个客户端创建专用配置文件
                client_config_path = self._create_client_config(aircraft_id, decision_mode)
                
                client_process = subprocess.Popen([
                    sys.executable, 'integrated_client.py',
                    '--aircraft_id', aircraft_id,
                    '--config', client_config_path
                ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                
                self.processes.append(client_process)
                client_processes.append(client_process)
                
                print(f"客户端 {aircraft_id} 启动成功，PID: {client_process.pid}")
                
                # 间隔启动避免连接冲突
                time.sleep(1)
                
            except Exception as e:
                print(f"启动客户端 {aircraft_id} 失败: {e}")
        
        return client_processes
    
    def _create_client_config(self, aircraft_id: str, decision_mode: str) -> str:
        """为客户端创建专用配置文件"""
        try:
            # 加载基础配置
            with open(self.client_config, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            
            # 修改配置
            config['client_identity']['aircraft_id'] = aircraft_id
            config['decision_system']['mode'] = decision_mode
            config['logging']['save_path'] = f"logs/client_{aircraft_id}.log"
            
            # 保存专用配置文件
            config_path = f"configs/client_{aircraft_id}_config.yaml"
            with open(config_path, 'w', encoding='utf-8') as f:
                yaml.dump(config, f, default_flow_style=False, allow_unicode=True)
            
            return config_path
            
        except Exception as e:
            print(f"创建客户端配置文件失败: {e}")
            return self.client_config
    
    def wait_for_completion(self):
        """等待所有进程完成"""
        try:
            print("仿真运行中，按 Ctrl+C 停止...")
            for process in self.processes:
                process.wait()
        except KeyboardInterrupt:
            print("\n收到中断信号，正在停止所有进程...")
            self.cleanup()
    
    def cleanup(self):
        """清理所有进程"""
        for process in self.processes:
            try:
                if process.poll() is None:
                    process.terminate()
                    time.sleep(1)
                    if process.poll() is None:
                        process.kill()
            except Exception as e:
                print(f"清理进程失败: {e}")
        
        print("所有进程已清理完成")
    
    def run_simulation(self, decision_modes: List[str] = None):
        """运行完整仿真"""
        try:
            # 确保日志目录存在
            os.makedirs("logs", exist_ok=True)
            
            # 启动服务器
            server_process = self.start_server()
            if not server_process:
                print("服务器启动失败，退出")
                return
            
            # 启动客户端
            client_processes = self.start_clients(decision_modes)
            if not client_processes:
                print("没有客户端启动成功，退出")
                self.cleanup()
                return
            
            print(f"所有进程启动完成，共 {len(self.processes)} 个进程")
            print(f"服务器: 1 个")
            print(f"客户端: {len(client_processes)} 个")
            
            # 等待完成
            self.wait_for_completion()
            
        except Exception as e:
            print(f"仿真启动失败: {e}")
            self.cleanup()


def main():
    parser = argparse.ArgumentParser(description='分布式仿真启动脚本')
    parser.add_argument('--server_config', type=str, default='configs/server_config.yaml',
                        help='服务器配置文件路径')
    parser.add_argument('--client_config', type=str, default='configs/client_config.yaml',
                        help='客户端配置文件路径')
    parser.add_argument('--decision_modes', type=str, nargs='+', 
                        choices=['expert_system', 'neural_network'],
                        help='各客户端决策模式，例如: --decision_modes expert_system neural_network')
    
    args = parser.parse_args()
    
    launcher = SimulationLauncher(args.server_config, args.client_config)
    
    print("=" * 60)
    print("分布式空战仿真启动器")
    print("=" * 60)
    print(f"友方飞机数量: {launcher.blue_agents_count}")
    print(f"服务器配置: {args.server_config}")
    print(f"客户端配置: {args.client_config}")
    
    if args.decision_modes:
        print(f"决策模式: {args.decision_modes}")
        launcher.run_simulation(args.decision_modes)
    else:
        print("决策模式: 默认使用专家系统")
        launcher.run_simulation()


if __name__ == "__main__":
    main()
