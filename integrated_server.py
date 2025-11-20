import socket
import json
import time
import yaml
import logging
import threading
from typing import Dict, List, Optional
import sys
import os
import matplotlib.pyplot as plt
import matplotlib.animation as animation
import numpy as np
from collections import defaultdict
import csv
from datetime import datetime

# 添加项目根目录到 Python 路径
root_path = os.path.abspath(os.path.dirname(__file__))
if root_path not in sys.path:
    sys.path.append(root_path)

from env.pyarkservice.arksim_env import arksim_env
from utils import transform_state, inverse_transform_actions


class IntegratedCentralServer:
    def __init__(self, config_path: str = "configs/server_config.yaml"):
        # 加载配置
        self.config = self._load_config(config_path)
        self._setup_logging()
        
        # 网络配置
        self.host = self.config['network']['host']
        self.port = self.config['network']['port']
        
        # 运行模式配置
        self.run_mode = self.config['run_mode']['mode']
        self.max_steps = self.config['run_mode']['simulation']['max_steps']
        self.step_interval = self.config['run_mode']['simulation']['step_interval']
        
        # ArkSim环境配置（不立即初始化）
        self.env = None
        self.blue_agents_count = self._get_blue_agents_count()
        self.aircraft_ids = [f'blue_{i + 1}' for i in range(self.blue_agents_count)]
        
        # 客户端连接管理
        self.connections: Dict[str, socket.socket] = {}
        
        # 仿真状态
        self.current_step = 0
        self.simulation_active = False
        
        # 时间统计相关
        self.timing_data = defaultdict(list)  # 存储每个步骤的处理时间数据
        self.step_avg_times = []  # 每个步骤的平均时间
        self.steps = []  # 步骤编号
        self.enable_realtime_visualization = False  # 是否启用实时可视化
        self.save_timing_data = True  # 是否保存时间数据到文件
        self.generate_final_plot = True  # 是否在仿真结束后生成图表
        
        # 态势值统计相关
        self.globalization_values = []  # 存储每个步骤的全局态势值
        self.globalization_data = defaultdict(list)  # 存储每个客户端的态势值数据
        
        # 战损比统计相关
        self.initial_blue_count = self.blue_agents_count  # 初始友军数量
        self.initial_enemy_count = self.blue_agents_count  # 初始敌军数量（默认相同）
        self.final_blue_count = 0  # 最终友军数量
        self.final_enemy_count = 0  # 最终敌军数量
        
        self.logger.info(f"集成服务器初始化完成，模式：{self.run_mode}，友方飞机数量：{self.blue_agents_count}")
    
    def _init_visualization(self):
        """初始化matplotlib可视化"""
        try:
            plt.ion()  # 开启交互模式
            # 设置中文字体
            plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS', 'Arial']
            plt.rcParams['axes.unicode_minus'] = False
            
            self.fig, self.ax = plt.subplots(figsize=(12, 8))
            self.ax.set_title('Decision Processing Time Statistics - Average Delay per Step', fontsize=14, fontweight='bold')
            self.ax.set_xlabel('Simulation Step', fontsize=12)
            self.ax.set_ylabel('Average Processing Time (seconds)', fontsize=12)
            self.ax.grid(True, alpha=0.3)
            
            # 初始化空的折线图
            self.line, = self.ax.plot([], [], 'b-', linewidth=2, marker='o', markersize=4)
            self.ax.set_xlim(0, 10)
            self.ax.set_ylim(0, 0.1)
            
            # 添加统计信息文本
            self.stats_text = self.ax.text(0.02, 0.98, '', transform=self.ax.transAxes, 
                                         verticalalignment='top', fontsize=10,
                                         bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8))
            
            plt.tight_layout()
            plt.show(block=False)
            
            self.logger.info("实时可视化初始化完成")
            
        except Exception as e:
            self.logger.warning(f"可视化初始化失败: {e}")
            self.enable_visualization = False
    
    def _update_timing_statistics(self, step_times: Dict[str, float]):
        """更新时间统计数据"""
        if not step_times:
            return
            
        # 计算本步骤的平均时间
        avg_time = np.mean(list(step_times.values()))
        
        # 存储数据
        self.steps.append(self.current_step)
        self.step_avg_times.append(avg_time)
        
        # 记录每个客户端的时间
        for client_id, proc_time in step_times.items():
            self.timing_data[client_id].append({
                'step': self.current_step,
                'time': proc_time,
                'timestamp': datetime.now().isoformat()
            })
        
        # 计算总体统计
        overall_avg = np.mean(self.step_avg_times)
        overall_std = np.std(self.step_avg_times)
        
        self.logger.info(
            f"步骤 {self.current_step+1} 处理时间统计 - "
            f"平均: {avg_time:.4f}s, 总体平均: {overall_avg:.4f}s, "
            f"标准差: {overall_std:.4f}s"
        )
    
    def _update_globalization_statistics(self, step_globalizations: Dict[str, float]):
        """更新态势值统计数据"""
        if not step_globalizations:
            return
            
        # 计算本步骤的平均态势值
        avg_globalization = np.mean(list(step_globalizations.values()))
        
        # 存储数据
        self.globalization_values.append(avg_globalization)
        
        # 记录每个客户端的态势值
        for client_id, glob_value in step_globalizations.items():
            self.globalization_data[client_id].append({
                'step': self.current_step,
                'globalization': glob_value,
                'timestamp': datetime.now().isoformat()
            })
        
        self.logger.info(f"步骤 {self.current_step+1} 态势值统计 - 平均: {avg_globalization:.4f}")
    
    def _update_casualty_statistics(self, state: dict):
        """更新战损统计数据"""
        try:
            # 记录当前存活数量
            current_blue_count = len(state.get('our_aircrafts', []))
            current_enemy_count = len(state.get('enemies', []))
            
            # 更新最终数量（持续更新，最后一次更新就是最终数量）
            self.final_blue_count = current_blue_count
            self.final_enemy_count = current_enemy_count
            
        except Exception as e:
            self.logger.error(f"更新战损统计失败: {e}")
    
    def _update_visualization(self):
        """更新实时折线图"""
        try:
            if not self.steps or not self.step_avg_times:
                return
                
            # 更新数据
            self.line.set_data(self.steps, self.step_avg_times)
            
            # 动态调整坐标轴范围
            if len(self.steps) > 1:
                self.ax.set_xlim(0, max(self.steps) + 1)
                max_time = max(self.step_avg_times)
                self.ax.set_ylim(0, max_time * 1.1)
            
            # 更新统计信息
            if len(self.step_avg_times) > 0:
                current_avg = self.step_avg_times[-1]
                overall_avg = np.mean(self.step_avg_times)
                overall_std = np.std(self.step_avg_times)
                min_time = np.min(self.step_avg_times)
                max_time = np.max(self.step_avg_times)
                
                stats_text = f"""Current Step: {self.current_step}
Current Avg: {current_avg:.4f}s
Overall Avg: {overall_avg:.4f}s
Std Dev: {overall_std:.4f}s
Min Time: {min_time:.4f}s
Max Time: {max_time:.4f}s"""
                
                self.stats_text.set_text(stats_text)
            
            # 刷新图表
            self.fig.canvas.draw()
            self.fig.canvas.flush_events()
            
        except Exception as e:
            self.logger.warning(f"更新可视化失败: {e}")
        
    def _load_config(self, config_path: str) -> dict:
        """加载配置文件"""
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            return config
        except Exception as e:
            print(f"加载配置文件失败: {e}")
            # 返回默认配置
            return {
                'network': {'host': '127.0.0.1', 'port': 65432},
                'arksim_env': {
                    'service_address': "tcp://127.0.0.1:60004",
                    'scenario_paths': ["scenarios/2v2_six_dof.txt"]
                },
                'run_mode': {
                    'mode': 'distributed',
                    'simulation': {'max_steps': 1000, 'step_interval': 0.1, 'auto_speed': 10.0}
                },
                'logging': {'level': 'INFO'},
                'fault_tolerance': {'client_timeout': 30.0, 'reconnection_attempts': 3}
            }
    
    def _setup_logging(self):
        """设置日志"""
        log_level = getattr(logging, self.config.get('logging', {}).get('level', 'INFO'))
        logging.basicConfig(
            level=log_level,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.StreamHandler(),
                logging.FileHandler(self.config.get('logging', {}).get('save_path', 'logs/server.log'))
            ]
        )
        self.logger = logging.getLogger(__name__)
    
    def _get_blue_agents_count(self) -> int:
        """从配置文件获取友方飞机数量"""
        try:
            # 优先从配置文件获取
            arksim_config = self.config.get('arksim_env', {})
            if 'blue_agents_count' in arksim_config:
                return arksim_config['blue_agents_count']
            
            # 如果配置文件中没有，返回默认值
            self.logger.warning("配置文件中未找到blue_agents_count，使用默认值2")
            return 2
            
        except Exception as e:
            self.logger.error(f"获取飞机数量失败: {e}")
            return 2
        
    def _init_arksim_env(self):
        """初始化ArkSim环境"""
        try:
            arksim_config = self.config['arksim_env']
            self.env = arksim_env(
                service_address=arksim_config['service_address'],
                scenario_paths=arksim_config['scenario_paths']
            )
            
            # 获取友方飞机数量
            self.blue_agents_count = self.env.blue_agents_count
            self.aircraft_ids = [f'blue_{i + 1}' for i in range(self.blue_agents_count)]
            
            self.logger.info(f"ArkSim环境初始化成功，友方飞机数量：{self.blue_agents_count}")
            
            # # 设置仿真倍速（如果配置了）
            # auto_speed = self.config['run_mode']['simulation'].get('auto_speed')
            # if auto_speed and hasattr(self.env, 'env') and hasattr(self.env.env, 'set_simulation_rate'):
            #     if self.env.env.set_simulation_rate(auto_speed):
            #         self.logger.info(f"仿真速率已设置为 {auto_speed}")
                    
        except Exception as e:
            self.logger.error(f"ArkSim环境初始化失败: {e}")
            raise
    
    def wait_for_connections(self):
        """等待所有飞机连接"""
        if self.run_mode == "demo":
            self.logger.info("演示模式，跳过客户端连接")
            return
            
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind((self.host, self.port))
        server_socket.listen(self.blue_agents_count)
        
        self.logger.info(f"服务器监听 {self.host}:{self.port}，等待 {self.blue_agents_count} 个客户端连接")

        while len(self.connections) < self.blue_agents_count:
            try:
                conn, addr = server_socket.accept()
                # 设置超时
                conn.settimeout(self.config['fault_tolerance']['client_timeout'])
                
                aircraft_id = conn.recv(1024).decode()
                if aircraft_id in self.aircraft_ids and aircraft_id not in self.connections:
                    self.connections[aircraft_id] = conn
                    self.logger.info(f"客户端 {aircraft_id} 从 {addr} 连接成功")
                    conn.sendall(b"ACK")
                else:
                    self.logger.warning(f"无效的客户端ID {aircraft_id} 或重复连接")
                    conn.close()
            except Exception as e:
                self.logger.error(f"接受客户端连接失败: {e}")

        server_socket.close()
        self.logger.info("所有客户端连接完成，开始仿真循环")

    def get_state_from_env(self) -> Optional[dict]:
        """从环境获取当前状态"""
        try:
            raw_state = self.env.get_obs()
            if not raw_state:
                return None
                
            # 转换状态格式
            state = self._convert_state_format(raw_state)
            return state
            
        except Exception as e:
            self.logger.error(f"获取环境状态失败: {e}")
            return None
    
    def _convert_state_format(self, raw_state: dict) -> dict:
        """转换状态格式为客户端所需格式"""
        try:
            # 确保状态包含必要的字段
            converted_state = {
                'our_aircrafts': raw_state.get('our_aircrafts', []),
                'enemies': raw_state.get('enemies', []),
                'missiles': raw_state.get('missiles', [])
            }
            # 为每个友方飞机添加ID信息
            for i, aircraft in enumerate(converted_state['our_aircrafts']):
                if 'id' not in aircraft:
                    aircraft['id'] = self.aircraft_ids[i] if i < len(self.aircraft_ids) else f'blue{i+1}'
            
            return converted_state
            
        except Exception as e:
            self.logger.error(f"状态格式转换失败: {e}")
            return raw_state

    def send_state_to_clients(self, state: dict):
        """发送战场状态给所有客户端"""
        if self.run_mode == "demo":
            return
            
        state_data = json.dumps(state, cls=self._NumpyEncoder).encode()
        
        failed_clients = []
        for aircraft_id, conn in list(self.connections.items()):
            try:
                conn.sendall(len(state_data).to_bytes(4, 'big'))
                conn.sendall(state_data)
                self.logger.debug(f"状态已发送给客户端 {aircraft_id}")
            except Exception as e:
                self.logger.error(f"发送状态给客户端 {aircraft_id} 失败: {e}")
                failed_clients.append(aircraft_id)
        
        # 清理失败的连接
        for client_id in failed_clients:
            self._cleanup_client(client_id)

    def receive_actions_from_clients(self, state: dict) -> tuple[Dict[str, dict], Dict[str, float], Dict[str, float]]:
        """接收所有客户端的动作和时间数据并整合"""
        if self.run_mode == "demo":
            # 演示模式：返回默认动作和模拟时间
            return self._generate_demo_actions(state), {}, {}
            
        all_actions = {}
        all_times = {}
        all_globalizations = {}
        expected_num = len(state.get('our_aircrafts', []))
        
        failed_clients = []
        for aircraft_id, conn in list(self.connections.items()):
            try:
                # 接收数据长度
                data_size_bytes = conn.recv(4)
                if not data_size_bytes:
                    raise ConnectionError("客户端连接断开")
                    
                data_size = int.from_bytes(data_size_bytes, 'big')
                
                # 接收完整数据
                data_bytes = b''
                while len(data_bytes) < data_size:
                    chunk = conn.recv(data_size - len(data_bytes))
                    if not chunk:
                        raise ConnectionError("接收数据不完整")
                    data_bytes += chunk

                # 解析新的数据格式：{"actions": [...], "processing_time": float, "globalization": float, "aircraft_id": str}
                response_data = json.loads(data_bytes.decode())
                
                if isinstance(response_data, dict) and "actions" in response_data:
                    # 新格式：包含时间数据和态势值
                    actions_list = response_data["actions"]
                    processing_time = response_data.get("processing_time", 0.0)
                    globalization = response_data.get("globalization", 0.5)  # 默认中性态势值
                    sender_id = response_data.get("aircraft_id", aircraft_id)
                    
                    # 记录时间数据和态势值
                    all_times[aircraft_id] = processing_time
                    all_globalizations[aircraft_id] = globalization
                    self.logger.debug(f"收到客户端 {aircraft_id} 的处理时间: {processing_time:.4f}s, 态势值: {globalization:.4f}")
                else:
                    # 兼容旧格式：只有动作列表
                    actions_list = response_data
                    all_times[aircraft_id] = 0.0
                    all_globalizations[aircraft_id] = 0.5
                
                if len(actions_list) != expected_num:
                    self.logger.warning(
                        f"客户端 {aircraft_id} 返回的动作数量不匹配: 期望{expected_num}, 实际{len(actions_list)}"
                    )
                
                # 从客户端返回的完整动作列表中提取对应飞机的动作
                aircraft_index = self._get_aircraft_index_in_actions(aircraft_id, state)
                if aircraft_index is not None and aircraft_index < len(actions_list):
                    all_actions[aircraft_id] = actions_list[aircraft_index]
                    self.logger.debug(f"收到客户端 {aircraft_id} 的动作 (索引: {aircraft_index})")
                else:
                    self.logger.warning(f"无法为客户端 {aircraft_id} 找到对应的动作 (索引: {aircraft_index})")
                    # 使用旧方法获取索引用于生成默认动作
                    fallback_index = self._get_aircraft_index(aircraft_id)
                    all_actions[aircraft_id] = self._generate_default_action(state, fallback_index)

            except Exception as e:
                self.logger.error(f"接收客户端 {aircraft_id} 数据失败: {e}")
                failed_clients.append(aircraft_id)
                # 生成默认动作和时间
                aircraft_index = self._get_aircraft_index(aircraft_id)
                all_actions[aircraft_id] = self._generate_default_action(state, aircraft_index)
                all_times[aircraft_id] = 0.0

        # 清理失败的连接
        for client_id in failed_clients:
            self._cleanup_client(client_id)
            
        return all_actions, all_times, all_globalizations
    
    def _get_aircraft_index(self, aircraft_id: str) -> Optional[int]:
        """获取飞机在初始列表中的索引（已弃用，保留向后兼容）"""
        try:
            return self.aircraft_ids.index(aircraft_id)
        except ValueError:
            return None
    
    def _get_aircraft_index_in_actions(self, aircraft_id: str, state: dict) -> Optional[int]:
        """根据当前存活飞机状态获取在动作列表中的正确索引"""
        try:
            # 获取当前存活的飞机ID列表（按顺序）
            alive_aircraft_ids = []
            for aircraft in state.get('our_aircrafts', []):
                if 'id' in aircraft:
                    alive_aircraft_ids.append(aircraft['id'])
                    
            # 返回该飞机在存活飞机列表中的索引
            return alive_aircraft_ids.index(aircraft_id)
            
        except ValueError:
            # 飞机不在存活列表中
            return None
        except Exception as e:
            self.logger.error(f"获取飞机索引失败: {e}")
            return None
    
    def _generate_default_action(self, state: dict, aircraft_index: Optional[int]) -> dict:
        """生成默认动作"""
        if aircraft_index is not None and aircraft_index < len(state.get('our_aircrafts', [])):
            aircraft = state['our_aircrafts'][aircraft_index]
            return {
                'speed': aircraft.get('speed', 250),
                'height': aircraft.get('height', 8000),
                'heading': aircraft.get('heading', 0),
                'position': aircraft.get('position', [0, 0])
            }
        else:
            return {
                'speed': 250,
                'height': 8000,
                'heading': 0,
                'position': [0, 0]
            }
    
    def _generate_demo_actions(self, state: dict) -> Dict[str, dict]:
        """演示模式生成动作"""
        demo_actions = {}
        for i, aircraft_id in enumerate(self.aircraft_ids):
            demo_actions[aircraft_id] = self._generate_default_action(state, i)
        return demo_actions
    
    def _cleanup_client(self, client_id: str):
        """清理客户端连接"""
        if client_id in self.connections:
            try:
                self.connections[client_id].close()
            except:
                pass
            del self.connections[client_id]
            self.logger.info(f"客户端 {client_id} 连接已清理")

    def remove_dead_clients(self, state: dict):
        """移除死亡客户端"""
        if self.run_mode == "demo":
            return
            
        alive_ids = {f['id'] for f in state.get('our_aircrafts', []) if 'id' in f}
        dead_clients = []
        
        for aircraft_id in list(self.connections.keys()):
            if aircraft_id not in alive_ids:
                dead_clients.append(aircraft_id)
        
        for client_id in dead_clients:
            self.logger.info(f"飞机 {client_id} 已死亡，断开连接")
            self._cleanup_client(client_id)

    def take_action_in_env(self, actions: Dict[str, dict]) -> Optional[dict]:
        """将动作应用到环境中"""
        try:
            # 将字典格式的动作转换为列表格式
            action_list = []
            for aircraft_id in self.aircraft_ids:
                if aircraft_id in actions:
                    action_list.append(actions[aircraft_id])
                else:
                    # 如果某个飞机没有动作，使用默认动作
                    action_list.append(self._generate_default_action({}, len(action_list)))
            
            # 坐标转换：将可能的NED坐标转换回经纬度格式
            converted_actions = inverse_transform_actions(action_list)
            
            # 调用环境的step方法
            next_obs, rewards, done, info = self.env.step(converted_actions)
            time.sleep(3)
            self.logger.debug(f"环境step完成，获得新状态")
            return next_obs
            
        except Exception as e:
            self.logger.error(f"环境交互失败: {e}")
            return None

    def run_simulation(self):
        """运行主仿真循环"""
        self.logger.info("开始仿真循环")
        self.simulation_active = True
        
        try:
            # 现在所有客户端都已连接，可以安全地初始化ArkSim环境
            self.logger.info("所有客户端已连接，正在初始化ArkSim环境...")
            self._init_arksim_env()
            
            # 重置环境获取初始状态
            initial_obs = self.env.reset()
            while not initial_obs:
                self.logger.debug("等待环境初始状态...")
                initial_obs = self.env.get_obs()
                time.sleep(0.1)
            
            state = self._convert_state_format(initial_obs)
            if not state:
                self.logger.error("无法获取初始状态")
                return
                
            self.logger.info("环境初始化完成，开始仿真循环")
                
            while self.current_step < self.max_steps and self.simulation_active:
                self.logger.info(f"仿真步骤 {self.current_step + 1}/{self.max_steps}")
                
                # 发送状态给客户端
                self.send_state_to_clients(state)
                
                # 清理死亡客户端
                self.remove_dead_clients(state)
                
                # 接收客户端动作、时间数据和态势值
                actions, step_times, step_globalizations = self.receive_actions_from_clients(state)
                
                # 更新时间统计
                self._update_timing_statistics(step_times)
                
                # 更新态势值统计
                self._update_globalization_statistics(step_globalizations)
                
                # 更新战损统计（记录当前状态）
                self._update_casualty_statistics(state)
                
                # 应用动作到环境
                new_state = self.take_action_in_env(actions)
                if new_state is None:
                    self.logger.error("环境交互失败，仿真终止")
                    break
                
                state = self._convert_state_format(new_state)
                self.current_step += 1
                
                # 步间隔
                time.sleep(self.step_interval)
                
                # 检查仿真结束条件
                if self._check_simulation_end(state):
                    self.logger.info("仿真达到结束条件")
                    break
                    
        except KeyboardInterrupt:
            self.logger.info("收到中断信号，停止仿真")
        except Exception as e:
            self.logger.error(f"仿真循环异常: {e}")
        finally:
            self.simulation_active = False
            self._cleanup_all_connections()
            self.env.close()
            
            # 在仿真结束后输出最终统计结果和生成图表
            self._output_final_results()
            
            if self.generate_final_plot and self.steps and self.step_avg_times:
                self._generate_final_plot()
            
            self.logger.info("仿真结束")
    
    def _check_simulation_end(self, state: dict) -> bool:
        """检查仿真结束条件"""
        # 检查是否所有友方飞机都死亡
        if not state.get('our_aircrafts'):
            return True            
        return False
    
    def _calculate_casualty_ratio(self):
        """计算战损比：击落敌机数/我方损失数"""
        try:
            # 计算击落的敌机数量
            enemies_killed = self.initial_enemy_count - self.final_enemy_count
            
            # 计算我方损失数量
            our_losses = self.initial_blue_count - self.final_blue_count
            
            # 如果没有击落敌机且我方没有损失，默认战损比为1
            if enemies_killed == 0 and our_losses == 0:
                casualty_ratio = 1.0
            elif our_losses == 0:
                # 我方无损失，战损比为无穷大，用一个大数表示
                casualty_ratio = float('inf')
            else:
                # 正常计算战损比
                casualty_ratio = enemies_killed / our_losses           
            
            return casualty_ratio
            
        except Exception as e:
            self.logger.error(f"计算战损比失败: {e}")
            return 1.0
    
    def _calculate_situation_improvement(self):
        """计算态势提升：(最高态势值 - 最低态势值) / 最低态势值 * 100%"""
        try:
            if not self.globalization_values:
                self.logger.warning("没有态势值数据")
                return 0.0
            
            min_situation = min(self.globalization_values)
            max_situation = max(self.globalization_values)
            
            # 计算态势提升百分比
            if min_situation == 0:
                # 避免除零错误，如果最低态势为0，直接用差值表示提升
                situation_improvement = (max_situation - min_situation) * 100
            else:
                situation_improvement = ((max_situation - min_situation) / min_situation) * 100
            
            self.logger.info(f"态势提升计算 - 最低态势: {min_situation:.4f}, 最高态势: {max_situation:.4f}, 提升: {situation_improvement:.2f}%")
            return situation_improvement
            
        except Exception as e:
            self.logger.error(f"计算态势提升失败: {e}")
            return 0.0

    def _output_final_results(self):
        """输出最终统计结果到控制台和日志"""
        try:
            
            # 计算战损比和态势提升
            casualty_ratio = self._calculate_casualty_ratio()
            situation_improvement = self._calculate_situation_improvement()
            
            # 战损比分析
            enemies_killed = self.initial_enemy_count - self.final_enemy_count
            our_losses = self.initial_blue_count - self.final_blue_count         

           # 同时输出到控制台
            print("\n" + "=" * 80)
            print("仿真最终统计结果")
            print("=" * 80)
            print("【战损比分析】")
            print(f"  初始友军数量: {self.initial_blue_count}")
            print(f"  最终友军数量: {self.final_blue_count}")
            print(f"  初始敌军数量: {self.initial_enemy_count}")
            print(f"  最终敌军数量: {self.final_enemy_count}")
            print(f"  击落敌机数量: {enemies_killed}")
            print(f"  我方损失数量: {our_losses}")
            
            if casualty_ratio == float('inf'):
                print("  战损比: ∞ (我方无损失)")
            else:
                print(f"  战损比: {casualty_ratio:.2f}")
            
            if self.globalization_values:
                min_situation = min(self.globalization_values)
                max_situation = max(self.globalization_values)
                avg_situation = np.mean(self.globalization_values)
                
                print("【态势提升分析】")
                print(f"  最低态势值: {min_situation:.4f}")
                print(f"  最高态势值: {max_situation:.4f}")
                print(f"  平均态势值: {avg_situation:.4f}")
                print(f"  态势提升: {situation_improvement:.2f}%")
            
            if self.step_avg_times:
                overall_avg = np.mean(self.step_avg_times)
                overall_std = np.std(self.step_avg_times)
                
                print("【决策时间统计】")
                print(f"  总仿真步数: {len(self.steps)}")
                print(f"  平均处理时间: {overall_avg:.4f}s")
                print(f"  处理时间标准差: {overall_std:.4f}s")
            
            print("=" * 80)
            
        except Exception as e:
            self.logger.error(f"输出最终结果失败: {e}")

    def _generate_final_plot(self):
        """在仿真结束后生成两张独立的统计图表"""
        try:
            self.logger.info("正在生成统计图表...")
            
            # 设置matplotlib参数
            plt.rcParams['font.sans-serif'] = ['Microsoft YaHei']
            plt.rcParams['axes.unicode_minus'] = False
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # 生成第一张图：态势变化图
            self._generate_situation_plot(timestamp)
            
            # 生成第二张图：决策延时分析图
            self._generate_timing_plot(timestamp)
            
        except Exception as e:
            self.logger.error(f"生成统计图表失败: {e}")
    
    def _generate_situation_plot(self, timestamp: str):
        """生成态势变化图"""
        try:
            fig, ax = plt.subplots(figsize=(12, 8))
            
            if self.globalization_values:
                situation_steps = list(range(len(self.globalization_values)))
                
                # 数据平滑处理 - 5步移动平均
                window_size = 5
                if len(self.globalization_values) >= window_size:
                    # 使用卷积实现移动平均
                    weights = np.ones(window_size) / window_size
                    smoothed_globalization = np.convolve(self.globalization_values, weights, mode='same')
                    
                    # 处理边界效应 - 对前几步和后几步使用可用数据计算平均
                    for i in range(min(window_size//2, len(self.globalization_values))):
                        # 前边界
                        smoothed_globalization[i] = np.mean(self.globalization_values[:i*2+1])
                        # 后边界
                        if i > 0:
                            smoothed_globalization[-(i)] = np.mean(self.globalization_values[-(i*2+1):])
                else:
                    # 数据不足时直接使用原数据
                    smoothed_globalization = np.array(self.globalization_values)
                
                # 计算数据范围 - 5步滑动窗口的最大值和最小值
                if len(self.globalization_values) >= window_size:
                    range_max = []
                    range_min = []
                    for i in range(len(self.globalization_values)):
                        start_idx = max(0, i - window_size//2)
                        end_idx = min(len(self.globalization_values), i + window_size//2 + 1)
                        window_data = self.globalization_values[start_idx:end_idx]
                        range_max.append(np.max(window_data))
                        range_min.append(np.min(window_data))
                    range_max = np.array(range_max)
                    range_min = np.array(range_min)
                else:
                    range_max = np.array(self.globalization_values)
                    range_min = np.array(self.globalization_values)
                
                # 1. 绘制数据范围背景
                ax.fill_between(situation_steps, range_min, range_max, 
                               alpha=0.3, color='lightgreen', 
                               label='数据范围 (5步窗口)')
                
                # 2. 绘制原始数据（细线，半透明）
                ax.plot(situation_steps, self.globalization_values, 'gray', linewidth=1, 
                        alpha=0.6, marker='.', markersize=2, label='原始态势值')
                
                # 3. 绘制平滑后的数据（粗线，高亮）
                ax.plot(situation_steps, smoothed_globalization, 'g-', linewidth=3, 
                        marker='o', markersize=4, alpha=0.9, label='平滑态势值 (5步移动平均)')
                
                # 标记平滑数据的最高点和最低点
                min_idx = np.argmin(smoothed_globalization)
                max_idx = np.argmax(smoothed_globalization)
                min_val = smoothed_globalization[min_idx]
                max_val = smoothed_globalization[max_idx]
                
                ax.plot(min_idx, min_val, 'ro', markersize=8, label=f'最低态势: {min_val:.4f}')
                ax.plot(max_idx, max_val, 'bo', markersize=8, label=f'最高态势: {max_val:.4f}')
                
                # 添加水平线标记
                ax.axhline(y=min_val, color='r', linestyle='--', alpha=0.5)
                ax.axhline(y=max_val, color='b', linestyle='--', alpha=0.5)
                
                # 添加平均线
                smoothed_avg = np.mean(smoothed_globalization)
                ax.axhline(y=smoothed_avg, color='darkgreen', linestyle=':', alpha=0.7, 
                           label=f'平均态势: {smoothed_avg:.4f}')
                
                ax.set_title('全局态势变化图', fontsize=16, fontweight='bold')
                ax.set_xlabel('仿真步数', fontsize=12)
                ax.set_ylabel('态势值', fontsize=12)
                ax.grid(True, alpha=0.3)
                ax.legend()
            else:
                ax.text(0.5, 0.5, '无态势数据', ha='center', va='center', 
                        transform=ax.transAxes, fontsize=16)
                ax.set_title('全局态势变化图', fontsize=16, fontweight='bold')
            
            plt.tight_layout()
            
            # 保存图表
            situation_filename = f'logs/situation_analysis_{timestamp}.png'
            plt.savefig(situation_filename, dpi=300, bbox_inches='tight')
            
            self.logger.info(f"态势变化图表已保存到: {situation_filename}")
            
        except Exception as e:
            self.logger.error(f"生成态势变化图失败: {e}")
    
    def _generate_timing_plot(self, timestamp: str):
        """生成决策延时分析图"""
        try:
            fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 12))
            
            if self.step_avg_times:
                # 数据平滑处理 - 5步移动平均
                window_size = 5
                if len(self.step_avg_times) >= window_size:
                    # 使用卷积实现移动平均
                    weights = np.ones(window_size) / window_size
                    smoothed_times = np.convolve(self.step_avg_times, weights, mode='same')
                    
                    # 处理边界效应 - 对前几步和后几步使用可用数据计算平均
                    for i in range(min(window_size//2, len(self.step_avg_times))):
                        # 前边界
                        smoothed_times[i] = np.mean(self.step_avg_times[:i*2+1])
                        # 后边界
                        if i > 0:
                            smoothed_times[-(i)] = np.mean(self.step_avg_times[-(i*2+1):])
                else:
                    # 数据不足时直接使用原数据
                    smoothed_times = np.array(self.step_avg_times)
                
                # 计算数据范围 - 5步滑动窗口的最大值和最小值
                if len(self.step_avg_times) >= window_size:
                    range_max = []
                    range_min = []
                    for i in range(len(self.step_avg_times)):
                        start_idx = max(0, i - window_size//2)
                        end_idx = min(len(self.step_avg_times), i + window_size//2 + 1)
                        window_data = self.step_avg_times[start_idx:end_idx]
                        range_max.append(np.max(window_data))
                        range_min.append(np.min(window_data))
                    range_max = np.array(range_max)
                    range_min = np.array(range_min)
                else:
                    range_max = np.array(self.step_avg_times)
                    range_min = np.array(self.step_avg_times)
                
                # 第一个子图：整体决策时间分析
                # 1. 绘制数据范围背景
                ax1.fill_between(self.steps, range_min, range_max, 
                               alpha=0.3, color='lightblue', 
                               label=f'数据范围 (5步窗口)')
                
                # 2. 绘制原始数据（细线，半透明）
                ax1.plot(self.steps, self.step_avg_times, 'gray', linewidth=1, 
                        alpha=0.6, marker='.', markersize=2, label='原始数据')
                
                # 3. 绘制平滑后的数据（粗线，高亮）
                ax1.plot(self.steps, smoothed_times, 'b-', linewidth=3, 
                        marker='o', markersize=4, alpha=0.9, label='平滑数据 (5步移动平均)')
                
                # 计算统计信息
                overall_avg = np.mean(self.step_avg_times)
                smoothed_avg = np.mean(smoothed_times)
                
                # 添加平均线
                ax1.axhline(y=overall_avg, color='r', linestyle='--', alpha=0.7, 
                           label=f'原始数据平均: {overall_avg:.4f}s')
                ax1.axhline(y=smoothed_avg, color='darkblue', linestyle=':', alpha=0.7, 
                           label=f'平滑数据平均: {smoothed_avg:.4f}s')
                
                ax1.set_title('决策处理时间分析', fontsize=16, fontweight='bold')
                ax1.set_xlabel('仿真步数', fontsize=12)
                ax1.set_ylabel('平均处理时间(s)', fontsize=12)
                ax1.grid(True, alpha=0.3)
                ax1.legend()
            else:
                ax1.text(0.5, 0.5, '无决策时间数据', ha='center', va='center', 
                        transform=ax1.transAxes, fontsize=16)
                ax1.set_title('决策处理时间分析', fontsize=16, fontweight='bold')
            
            # 第二个子图：各智能体处理时间对比
            if self.timing_data:
                for client_id, records in self.timing_data.items():
                    times = [record['time'] for record in records]
                    steps = [record['step'] for record in records]
                    ax2.plot(steps, times, marker='s', markersize=3, alpha=0.7, 
                            label=client_id, linewidth=1.5)
                
                ax2.set_title('各智能体处理时间对比', fontsize=16, fontweight='bold')
                ax2.set_xlabel('仿真步数', fontsize=12)
                ax2.set_ylabel('处理时间(s)', fontsize=12)
                ax2.grid(True, alpha=0.3)
                ax2.legend()
            else:
                ax2.text(0.5, 0.5, '无智能体时间数据', ha='center', va='center', 
                        transform=ax2.transAxes, fontsize=16)
                ax2.set_title('各智能体处理时间对比', fontsize=16, fontweight='bold')
            
            plt.tight_layout()
            
            # 保存图表
            timing_filename = f'logs/timing_analysis_{timestamp}.png'
            plt.savefig(timing_filename, dpi=300, bbox_inches='tight')
            
            self.logger.info(f"决策延时分析图表已保存到: {timing_filename}")
            
        except Exception as e:
            self.logger.error(f"生成决策延时分析图失败: {e}")
    
    def _cleanup_all_connections(self):
        """清理所有连接"""
        for client_id in list(self.connections.keys()):
            self._cleanup_client(client_id)
    
    def run(self):
        """主运行方法"""
        try:
            # 等待客户端连接
            self.wait_for_connections()
            
            # 演示模式也需要初始化环境
            if self.run_mode == "demo":
                self.logger.info("演示模式，直接初始化ArkSim环境...")
                self._init_arksim_env()
                while(not self.env.is_done):
                    time.sleep(1)
            
            # 运行仿真
            if self.run_mode == "distributed":
                self.run_simulation()
            
        except Exception as e:
            self.logger.error(f"服务器运行异常: {e}")
        finally:
            if self.env:
                self.env.close()
            self.logger.info("服务器关闭")
    
    class _NumpyEncoder(json.JSONEncoder):
        """处理numpy数组的JSON编码器"""
        def default(self, obj):
            import numpy as np
            if isinstance(obj, np.ndarray):
                return obj.tolist()
            if isinstance(obj, (np.integer, np.floating)):
                return obj.item()
            return super().default(obj)


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='集成中央服务器')
    parser.add_argument('--config', type=str, default='configs/server_config.yaml',
                        help='服务器配置文件路径')
    args = parser.parse_args()
    
    try:
        server = IntegratedCentralServer(args.config)
        server.run()
    except KeyboardInterrupt:
        print("\n收到中断信号，正在关闭服务器...")
    except Exception as e:
        print(f"服务器启动失败: {e}")


if __name__ == "__main__":
    main()
