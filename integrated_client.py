import socket
import json
import yaml
import logging
import time,threading
import numpy as np
from typing import List
import sys
import os
from utils import RemoteDataSender,FloatArrayTCPClient,main_inference_workflow,TcpReceiver

# 添加项目根目录到 Python 路径
root_path = os.path.abspath(os.path.dirname(__file__))
if root_path not in sys.path:
    sys.path.append(root_path)

from expert.expertsystem import create_expert_system_from_config
from common.registry import build
from utils import transform_state


class IntegratedAircraftClient:
    def __init__(self, aircraft_id: str, config_path: str = "configs/client_config.yaml"):
        self.aircraft_id = aircraft_id
        self.config = self._load_config(config_path)
        self._setup_logging()
        
        # 网络配置
        self.server_host = self.config['network']['server_host']
        self.server_port = self.config['network']['server_port']
        self.reconnect_attempts = self.config['network']['reconnect_attempts']
        self.reconnect_interval = self.config['network']['reconnect_interval']
        
        # 决策系统配置
        self.decision_mode = self.config['decision_system']['mode']
        self.expert_system = None
        self.neural_model = None
        
        # 网络连接
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

        # 初始化决策系统
        self._init_decision_system()
        
        self.logger.info(f"客户端 {self.aircraft_id} 初始化完成，决策模式：{self.decision_mode}")
    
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
                'network': {'server_host': '127.0.0.1', 'server_port': 65432, 'reconnect_attempts': 5, 'reconnect_interval': 2.0},
                'decision_system': {'mode': 'expert_system', 'expert_system': {'config_path': 'configs/generators.yaml'}},
                'logging': {'level': 'INFO'},
                'performance': {'process_timeout': 5.0}
            }
    
    def _setup_logging(self):
        """设置日志"""
        log_level = getattr(logging, self.config.get('logging', {}).get('level', 'INFO'))
        log_path = self.config.get('logging', {}).get('save_path', 'logs/client_{aircraft_id}.log').format(aircraft_id=self.aircraft_id)
        
        # 确保日志目录存在
        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        
        logging.basicConfig(
            level=log_level,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.StreamHandler(),
                logging.FileHandler(log_path)
            ]
        )
        self.logger = logging.getLogger(f"{__name__}_{self.aircraft_id}")
    
    def _init_decision_system(self):
        """初始化决策系统"""
        try:
            if self.decision_mode == "expert_system":
                self._init_expert_system()
            elif self.decision_mode == "neural_network":
                self._init_neural_network()
            elif self.decision_mode == "toybrick_network":
                self._init_toybrick_network()
            else:
                raise ValueError(f"未知的决策模式: {self.decision_mode}")
                
        except Exception as e:
            self.logger.error(f"初始化决策系统失败: {e}")
            raise
    
    def _init_expert_system(self):
        """初始化专家系统"""
        try:
            expert_config = self.config['decision_system']['expert_system']
            config_path = expert_config['config_path']
            
            self.expert_system = create_expert_system_from_config(config_path)
            self.logger.info("专家系统初始化成功")
            
        except Exception as e:
            self.logger.error(f"专家系统初始化失败: {e}")
            raise
    
    def _init_neural_network(self):
        """初始化TD3神经网络模型（替换原有MLP）"""
        try:
            # 导入TD3相关模块
            sys.path.append(os.path.join(root_path, 'reinforcelearning'))
            from reinforcelearning.TD3 import GlobalTD3Agent
            nn_config = self.config['decision_system']['neural_network']
            td3_config = nn_config['td3_config']
            model_config = nn_config['model_config']
            
            # 创建TD3代理（参数与训练时一致）
            self.td3_agent = GlobalTD3Agent(
                global_obs_dim=model_config['global_obs_dim'],
                global_action_dim=model_config['global_action_dim'],
                num_agents=model_config['num_agents'],
                action_dim_per_agent=model_config['action_dim_per_agent'],
                reward_dim=model_config['num_agents'],
                embedding_hidden_size=model_config['embedding_hidden_size'],
                embedding_output_size=model_config['embedding_output_size'],
                rnn_type='LSTM',
                rnn_hidden_size=model_config['rnn_hidden_size'],
                sequence_length=model_config['sequence_length'],
                actor_hidden_sizes=model_config['actor_hidden_sizes'],
                critic_hidden_sizes=model_config['critic_hidden_sizes'],
                binary_action=model_config['binary_action'],
                max_action=model_config['max_action'],
                exploration_noise=td3_config['exploration_noise'],
            )
            self.prev_state = None
            # 加载预训练权重
            model_path = nn_config['model_path']
            if os.path.exists(model_path):
                self.td3_agent.load_pretrained_actor(model_path)
                self.logger.info(f"成功加载TD3预训练权重: {model_path}")
            else:
                self.logger.warning(f"TD3模型文件不存在: {model_path}")
            
            # 初始化状态变量
            self.hidden_state = None
            self.prev_global_action = np.zeros(
                model_config['global_action_dim'], 
                dtype=np.float32
            )
            
            # 初始化专家系统（用于状态转换）
            if td3_config['use_expert_system']:
                if not hasattr(self, 'expert_system') or self.expert_system is None:
                    self.expert_system = create_expert_system_from_config(
                        td3_config['expert_config_path']
                    )
            
            self.logger.info("TD3神经网络模型初始化成功")
            
        except Exception as e:
            self.logger.error(f"TD3神经网络模型初始化失败: {e}")
            raise

    def _init_toybrick_network(self):
        """初始化TD3神经网络模型（替换原有MLP）"""
        try:
            # 导入TD3相关模块
            sys.path.append(os.path.join(root_path, 'reinforcelearning'))
            from reinforcelearning.TD3 import GlobalTD3Agent
            # 板卡延迟计数
            self.time_delay = 0

            nn_config = self.config['decision_system']['neural_network']
            td3_config = nn_config['td3_config']
            model_config = nn_config['model_config']
            
            # 创建TD3代理（参数与训练时一致）
            self.td3_agent = GlobalTD3Agent(
                global_obs_dim=model_config['global_obs_dim'],
                global_action_dim=model_config['global_action_dim'],
                num_agents=model_config['num_agents'],
                action_dim_per_agent=model_config['action_dim_per_agent'],
                reward_dim=model_config['num_agents'],
                embedding_hidden_size=model_config['embedding_hidden_size'],
                embedding_output_size=model_config['embedding_output_size'],
                rnn_type='LSTM',
                rnn_hidden_size=model_config['rnn_hidden_size'],
                sequence_length=model_config['sequence_length'],
                actor_hidden_sizes=model_config['actor_hidden_sizes'],
                critic_hidden_sizes=model_config['critic_hidden_sizes'],
                binary_action=model_config['binary_action'],
                max_action=model_config['max_action'],
                exploration_noise=td3_config['exploration_noise'],
            )
            self.prev_state = None
            # 加载预训练权重
            model_path = nn_config['model_path']
            if os.path.exists(model_path):
                self.td3_agent.load_pretrained_actor(model_path)
                self.logger.info(f"成功加载TD3预训练权重: {model_path}")
            else:
                self.logger.warning(f"TD3模型文件不存在: {model_path}")
            
            # 初始化状态变量
            self.hidden_state = None
            self.prev_global_action = np.zeros(
                model_config['global_action_dim'], 
                dtype=np.float32
            )
            
            # 初始化专家系统（用于状态转换）
            if td3_config['use_expert_system']:
                if not hasattr(self, 'expert_system') or self.expert_system is None:
                    self.expert_system = create_expert_system_from_config(
                        td3_config['expert_config_path']
                    )
            
            self.logger.info("TD3神经网络模型初始化成功")

            # 创建TCP客户端
            network_config = self.config["network"]
            self.ui_host = network_config['ui_host']
            self.ui_port = network_config['ui_port']
            self.model_host = network_config['model_host']
            self.model_port = network_config['model_port']
            self.uiserver = RemoteDataSender(self.ui_host,self.ui_port)
            self.ui_instruction_host = network_config['ui_instruction_host']
            self.ui_instruction_port = network_config['ui_instruction_port']
            # 创建接收服务器实例
            self.agent_receiver = TcpReceiver(self.ui_instruction_host, self.ui_instruction_port)
            # 在后台线程中启动接收服务器
            def run_agent_receiver():
                try:
                    self.agent_receiver.start()
                except Exception as e:
                    print(f"智能体操作数据接收服务器出错: {e}")
            
            self.agent_receiver_thread = threading.Thread(target=run_agent_receiver, daemon=True)
            self.agent_receiver_thread.start()
            time.sleep(1)  # 等待服务器启动
            print(f"✓ 智能体操作数据接收服务器（{self.ui_instruction_host}:{self.ui_instruction_port}）已启动")
            if not self.uiserver.connect():
                print("无法连接到远程ui，请检查：")
            #self.model_client = FloatArrayTCPClient(self.model_host, self.model_port)
        except Exception as e:
            self.logger.error(f"TD3神经网络模型初始化失败: {e}")
            raise      

    def connect_to_server(self):
        """连接到中央服务器"""
        for attempt in range(self.reconnect_attempts):
            try:
                self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self.sock.connect((self.server_host, self.server_port))
                self.sock.sendall(self.aircraft_id.encode())
                
                ack = self.sock.recv(1024)
                if ack != b"ACK":
                    raise ConnectionError("服务器未确认连接")
                
                self.logger.info(f"成功连接到服务器 {self.server_host}:{self.server_port}")
                return True
                
            except Exception as e:
                self.logger.warning(f"连接服务器失败 (尝试 {attempt + 1}/{self.reconnect_attempts}): {e}")
                if attempt < self.reconnect_attempts - 1:
                    time.sleep(self.reconnect_interval)
                else:
                    self.logger.error("无法连接到服务器")
                    return False
        
        return False
    
    def process_expert_system(self, state: dict) -> tuple[List[dict], float, float]:
        """使用专家系统处理状态"""
        try:
            start_time = time.time()
            #print("state",state)
            # 转换状态格式（专家系统需要NED坐标格式）
            transformed_state = transform_state(state)            
            # 调用专家系统
            result = self.expert_system.process(transformed_state)
            actions = result['actions']           
            globalization,_ = self.expert_system.attack_system.threat_model.get_overall_situation()
            print(f"当前态势值: {globalization}")
            self.logger.debug(f"专家系统返回 {len(actions)} 个动作")

            end_time = time.time()
            processing_time = end_time - start_time
            return result, processing_time, globalization*0.5
            
        except Exception as e:
            self.logger.error(f"专家系统处理失败: {e}")
            return self._generate_default_actions(state), 0.0, 0.0
    
    def process_neural_network(self, state: dict) -> tuple[List[dict], float, float]:
        """使用TD3神经网络处理状态（替换原有MLP处理）"""
        try:
            # 导入训练时的转换函数
            from reinforcelearning.main import obs_convert, actions_convert, calculate_rewards, fix_rewards_mapping
            start_time = time.time()
            # 使用训练时的观测转换函数
            nn_config = self.config['decision_system']['neural_network']
            model_config = nn_config['model_config']
            global_obs_dim = model_config['global_obs_dim']
            global_obs = obs_convert(state, self.expert_system, global_obs_dim)
            #print("state",state)
            if self.prev_state is not None:
                #计算奖励
                transformed_next_global_obs_raw = transform_state(state)
                transformed_global_obs_raw = transform_state(self.prev_state)
                raw_rewards = calculate_rewards(transformed_global_obs_raw, transformed_next_global_obs_raw,self.expert_system)            
                # 修正奖励的位置映射
                current_rewards = fix_rewards_mapping(raw_rewards, self.prev_state, model_config["num_agents"])
                print(f"当前奖励: {current_rewards}")
            else:
                # 构建当前步的奖励向量（推理时使用零向量）
                current_rewards = np.zeros(model_config['num_agents'], dtype=np.float32)       
    
           
            # 选择全局动作（维护隐藏状态以确保时序连续性）
            reset_hidden = (self.hidden_state is None)
            _, global_action = self.td3_agent.select_global_action(
                global_obs, 
                self.prev_global_action,
                current_rewards,
                deterministic=True,
                reset_hidden=reset_hidden
            )
            
            # 更新隐藏状态和之前动作
            self.prev_global_action = global_action.copy()
            self.prev_state = state.copy()
            # 使用训练时的动作转换函数
            result = actions_convert(global_action, model_config['action_dim_per_agent'], state, self.expert_system)
            actions = result['actions']
            
            # 计算态势值（使用专家系统）
            try:
                transformed_state = transform_state(state)
                self.expert_system.process(transformed_state)
                globalization,_ = self.expert_system.attack_system.threat_model.get_overall_situation()
            except:
                globalization = 0.5  # 默认中性态势值
            
            self.logger.debug(f"TD3神经网络返回 {len(actions)} 个动作")
            end_time = time.time()
            processing_time = end_time - start_time
            return actions, processing_time, globalization
            
        except Exception as e:
            self.logger.error(f"TD3神经网络处理失败: {e}")
            import traceback
            self.logger.error(f"错误详情: {traceback.format_exc()}")
            return self._generate_default_actions(state), 0.0, 0.0

    def process_toybrick_network(self, state: dict,explain) -> tuple[List[dict], float, float]:
            """使用板卡处理状态"""
            try:
                # 导入训练时的转换函数
                from reinforcelearning.main import obs_convert, actions_convert, calculate_rewards, fix_rewards_mapping
                from utils import log_data_to_jsonl
                import queue
                start_time = time.time()
                
                # 循环读取队列中所有数据，只保留最后一个（最新的）
                ui_instruction = None
                while True:
                    try:
                        ui_instruction = self.agent_receiver.data_queue.get_nowait()
                    except queue.Empty:
                        break                
                # 如果获取到最新的UI指令数据，进行处理
                if ui_instruction is not None:
                    print(f"\n[主线程] 收到最新UI指令: {ui_instruction}")
                    # 这里可以根据ui_instruction处理智能体操作
                    # 例如: 
                    # if ui_instruction.get('radar_switch') == 1:
                    #     # 处理雷达开启逻辑
                    # if ui_instruction.get('launch_permission') == 1:
                    #     # 处理发射权限逻辑
                
                # 使用训练时的观测转换函数
                nn_config = self.config['decision_system']['neural_network']
                model_config = nn_config['model_config']
                global_obs_dim = model_config['global_obs_dim']
                global_obs = obs_convert(state, self.expert_system, global_obs_dim)
                # 生成并发送数据
                data = state
                data["self_id"] = self.aircraft_id
                data["time_delay"] = self.time_delay
                data["summary_info"] = explain
                self.uiserver.send_data(data)                  
                #print("data",data)
                # 记录到JSON文件
                log_data_to_jsonl(data, filepath="logs/state_data.jsonl")
                if self.prev_state is not None:
                    #计算奖励
                    transformed_next_global_obs_raw = transform_state(state)
                    transformed_global_obs_raw = transform_state(self.prev_state)
                    raw_rewards = calculate_rewards(transformed_global_obs_raw, transformed_next_global_obs_raw,self.expert_system)            
                    # 修正奖励的位置映射
                    current_rewards = fix_rewards_mapping(raw_rewards, self.prev_state, model_config["num_agents"])
                    #print(f"当前奖励: {current_rewards}")
                else:
                    # 构建当前步的奖励向量（推理时使用零向量）
                    current_rewards = np.zeros(model_config['num_agents'], dtype=np.float32)       
        
            
                # 选择全局动作（维护隐藏状态以确保时序连续性）
                reset_hidden = (self.hidden_state is None)
                _, global_action = self.td3_agent.select_global_action(
                    global_obs, 
                    self.prev_global_action,
                    current_rewards,
                    deterministic=True,
                    reset_hidden=reset_hidden
                )
                toybrick_send_data = {
                    "global_obs_1":global_obs,
                    "global_obs_2":global_obs,
                    "prev_global_action":self.prev_global_action,
                    "reward":current_rewards}
                def prepare_npu_input_simple(toybrick_send_data: dict) -> List[np.ndarray]:
                    """简化版本：直接转换为 NPU 输入格式"""
                    return [
                        np.array(toybrick_send_data["global_obs_1"], dtype=np.float32).reshape(1, -1),
                        np.array(toybrick_send_data["global_obs_2"], dtype=np.float32).reshape(1, -1),
                        np.array(toybrick_send_data["prev_global_action"], dtype=np.float32).reshape(1, -1),
                        np.array(toybrick_send_data["reward"], dtype=np.float32).reshape(1, -1)
                    ]

                # 使用
                npu_input_arrays = prepare_npu_input_simple(toybrick_send_data)
                # main_inference_workflow 将负责打印所有计时信息
                # output_results_variable = main_inference_workflow(self.model_host, self.model_port, npu_input_arrays)
                #print("toybrick_send_data",toybrick_send_data)             

                # 更新隐藏状态和之前动作
                self.prev_global_action = global_action.copy()
                self.prev_state = state.copy()
                # 使用训练时的动作转换函数
                result = actions_convert(global_action, model_config['action_dim_per_agent'], state, self.expert_system)
                actions = result['actions']
                #print("global_action",global_action)
                #print("output_results_variable",output_results_variable)
                # 计算态势值（使用专家系统）
                try:
                    transformed_state = transform_state(state)
                    self.expert_system.process(transformed_state)
                    globalization,_ = self.expert_system.attack_system.threat_model.get_overall_situation()
                except:
                    globalization = 0.5  # 默认中性态势值
                
                self.logger.debug(f"板卡返回 {len(actions)} 个动作")
                end_time = time.time()
                processing_time = end_time - start_time
                self.time_delay = processing_time
                return actions, processing_time, globalization                          
            except Exception as e:
                import traceback
                self.logger.error(f"错误详情: {traceback.format_exc()}")
                return self._generate_default_actions(state), 0.0, 0.0

    def _generate_default_actions(self, state: dict) -> List[dict]:
        """生成默认动作"""
        our_aircrafts = state.get('our_aircrafts', [])
        default_actions = []
        
        for aircraft in our_aircrafts:
            default_action = {
                'speed': aircraft.get('speed', 250),
                'height': aircraft.get('height', 8000),
                'heading': aircraft.get('heading', 0),
                'position': aircraft.get('position', [0, 0])
            }
            default_actions.append(default_action)
        
        return default_actions
    
    def process(self, state: dict,explain) -> tuple[List[dict], float, float]:
        """处理状态并生成动作"""
        try:
            if self.decision_mode == "expert_system":
                result, processing_time, globalization = self.process_expert_system(state)
                return result['actions'],processing_time, globalization 
            elif self.decision_mode == "neural_network":
                return self.process_neural_network(state)
            elif self.decision_mode == "toybrick_network":
                return self.process_toybrick_network(state,explain)
            else:
                self.logger.error(f"未知的决策模式: {self.decision_mode}")
                return self._generate_default_actions(state), 0.0, 0.0
                
        except Exception as e:
            self.logger.error(f"状态处理失败: {e}")
            return self._generate_default_actions(state), 0.0, 0.0
    
    def run(self):
        """客户端主循环"""
        if not self.connect_to_server():
            return
        
        self.logger.info(f"客户端 {self.aircraft_id} 开始运行，决策模式：{self.decision_mode}")
        
        try:
            while True:
                # 接收状态数据长度
                size_bytes = self.sock.recv(4)
                if not size_bytes:
                    self.logger.warning("服务器连接关闭")
                    break
                
                state_size = int.from_bytes(size_bytes, 'big')
                
                # 接收完整状态数据
                state_data = b''
                while len(state_data) < state_size:
                    chunk = self.sock.recv(state_size - len(state_data))
                    if not chunk:
                        break
                    state_data += chunk
                
                if len(state_data) != state_size:
                    self.logger.error("接收状态数据不完整")
                    break
                
                # 解析状态
                try:
                    state = json.loads(state_data.decode())
                except json.JSONDecodeError as e:
                    self.logger.error(f"状态数据解析失败: {e}")
                    continue
                
                # 处理状态并生成动作
                result,_,_ = self.process_expert_system(state)
                explain = result['explanations']
                actions_list, processing_time, globalization = self.process(state,explain)
                
                # 将动作、处理时间和态势值打包发送
                response_data = {
                    "actions": actions_list,
                    "processing_time": processing_time,
                    "globalization": globalization,
                    "aircraft_id": self.aircraft_id
                }
                
                # 发送动作和时间数据回服务器
                try:
                    action_data = json.dumps(response_data, cls=self._NumpyEncoder).encode()
                    self.sock.sendall(len(action_data).to_bytes(4, 'big'))
                    self.sock.sendall(action_data)
                    
                    self.logger.debug(f"已发送 {len(actions_list)} 个动作和处理时间 {processing_time:.4f}s 到服务器")
                    
                except Exception as e:
                    self.logger.error(f"发送动作失败: {e}")
                    break
                
        except KeyboardInterrupt:
            self.logger.info("收到中断信号，退出客户端")
        except Exception as e:
            self.logger.error(f"客户端运行异常: {e}")
        finally:
            try:
                self.sock.close()
                if self.uisever:
                    self.uiserver.stop()
            except:
                pass
            self.logger.info("客户端已关闭")
    
    class _NumpyEncoder(json.JSONEncoder):
        """处理numpy数组的JSON编码器"""
        def default(self, obj):
            if isinstance(obj, np.ndarray):
                return obj.tolist()
            if isinstance(obj, (np.integer, np.floating)):
                return obj.item()
            return super().default(obj)


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='集成飞机客户端')
    parser.add_argument('--aircraft_id', type=str, required=True,
                        help='飞机ID (例如: blue_1, blue_2)')
    parser.add_argument('--config', type=str, default='configs/client_config.yaml',
                        help='客户端配置文件路径')
    args = parser.parse_args()
    
    try:
        client = IntegratedAircraftClient(args.aircraft_id, args.config)
        client.run()
    except KeyboardInterrupt:
        print("\n收到中断信号，正在关闭客户端...")
    except Exception as e:
        print(f"客户端启动失败: {e}")


if __name__ == "__main__":
    main()
