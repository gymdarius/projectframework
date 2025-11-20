import sys, os, random, threading, time
import numpy as np
import json
import zmq
import queue
from threading import Lock, Event
# 添加项目根目录到 Python 路径
root_path = os.path.abspath(os.path.join(os.path.dirname(__file__)))
if root_path not in sys.path:
    sys.path.append(root_path)
from arkservicepy.env import ArkServiceEnv

class arksim_env:
    def __init__(self,service_address="tcp://10.100.70.140:60004",scenario_paths=["D:/Code/air_to_air/2v2.txt"]):
        # 初始化环境
        self.env = ArkServiceEnv(service_address=service_address)    
        self.scenario_paths = scenario_paths
        self.uuid = self.env.start(self.scenario_paths)
        self.blue_agents_count = 3 
        print(f"仿真已启动，UUID: {self.uuid}") 
        #初始化消息处理
        self.response_handler = ResponseHandler(self.env)
        self.response_handler.start()
        self.command_id = 0
       # set_agent_control
        i = 0
        while(i < self.blue_agents_count):
            agent_id = f"blue_{i + 1}"
            result = self.env._take_action("set_agent_control", agent_id)
            if result:
                print(f"成功获取 {agent_id} 的控制权")
                i+=1
            else:
                print(f"获取 {agent_id} 控制权失败")
        # rate = float(10.0)#启动自动设置10倍速
        # if self.env.set_simulation_rate(rate):
        #     print(f"仿真速率已设置为 {rate}")
        # else:
        #     print("设置速率失败")
    def accelerate(self,agent_id:str='0'):
        try:
            command_data = {}
            #print(f"加速指令: {agent_id}")
            #print(f"real加速指令: {real_agent_id}")
            # set_desired_velocity
            command_data = {
            "agent_id": str(f"blue_{int(agent_id) + 1}"),  # 显式转换为字符串
            "desired_velocity": 800.0,  # float 不需要显式转换
            "linearAccel": 15.0
            }
            #print(f"发送的命令数据: {command_data}")  # 调试输出
            result = self.env._take_action("set_desired_velocity", **command_data)
            return True
        except Exception as e:
            print(f"加速失败: {e}")
            return False
    def decelerate(self,agent_id:str='0'):
        try:
            command_data = {}
            # set_desired_velocity            
            command_data = {"agent_id": f"blue_{int(agent_id) + 1}"}
            command_data["desired_velocity"] = float(50.0)
            command_data["linearAccel"] = float(15.0)
            # result = env._take_action("set_desired_velocity", agent_id, **command_data)
            result = self.env._take_action("set_desired_velocity", **command_data)
            return True
        except Exception as e:
            print(f"减速失败: {e}")
            return False
    def ascend(self,agent_id:str='0'):
        try:
            command_data = {}
            # set_desired_altitude
            command_data = {"agent_id": f"blue_{int(agent_id) + 1}"}
            command_data["desired_altitude"] = float(50000.0)
            command_data["desired_altitude_rate"] = float(50.0)
            # result = env._take_action("set_desired_altitude", agent_id, **command_data)
            result = self.env._take_action("set_desired_altitude", **command_data)
            return True
        except Exception as e:
            print(f"爬升失败: {e}")
            return False
    def descend(self,agent_id:str='0'):
        try:
            command_data = {}
            # set_desired_altitude
            command_data = {"agent_id": f"blue_{int(agent_id) + 1}"}
            command_data["desired_altitude"] = float(2000.0)
            command_data["desired_altitude_rate"] = float(50.0)
            # result = env._take_action("set_desired_altitude", agent_id, **command_data)
            result = self.env._take_action("set_desired_altitude", **command_data)
            return True
        except Exception as e:
            print(f"俯冲失败: {e}")
            return False
    def turn_left(self,agent_id:str='0'):
        try:
            command_data = {}
            # set_desired_heading        
            command_data = {"agent_id": f"blue_{int(agent_id)+1}"}
            command_data["desired_heading"] = float(90.0 + random.randint(-1, 1))
            # 可选参数
            # desired_velocity = input("请输入期望速度 (可选, 空则忽略): ").strip()
            # if desired_velocity:
            #     command_data["desired_velocity"] = float(desired_velocity)
            command_data["desired_turn_direction"] = int(0)
            # result = env._take_action("set_desired_heading", agent_id, **command_data)
            result = self.env._take_action("set_desired_heading", **command_data)
            return True
        except Exception as e:
            print(f"左转失败: {e}")
            return False
    def turn_right(self,agent_id:str='0'):
        try:
            command_data = {}
            # set_desired_heading
            command_data = {"agent_id": f"blue_{int(agent_id) + 1}"}
            command_data["desired_heading"] = float(-90.0 + random.randint(-1, 1))#这里使用朝左转负度数进行右转
            # 可选参数
            # desired_velocity = input("请输入期望速度 (可选, 空则忽略): ").strip()
            # if desired_velocity:
            #     command_data["desired_velocity"] = float(desired_velocity)
            command_data["desired_turn_direction"] = int(0)
            # result = env._take_action("set_desired_heading", agent_id, **command_data)
            result = self.env._take_action("set_desired_heading", **command_data)
            return True
        except Exception as e:
            print(f"右转失败: {e}")
            return False

    def send_aux_data(self, agent_id: str = '0', aux_data: dict = None):
        '''
        发送辅助数据到指定智能体
        
        Args:
            agent_id: 智能体ID
            aux_data: 辅助数据字典，格式为 {"key": value, ...}
                    自动根据value类型识别数据类型
                    特殊处理：position数组会被拆分为target_lat和target_lon
        '''
        try:
            # rate = float(1.0)
            # self.env.set_simulation_rate(rate)
            
            if aux_data is None:
                aux_data = {
                    "message": "Hello, ArkSim!",
                    "target_lat": 0.0,
                    "is_active": True
                }
            
            command_data = {"agent_id": f"blue_{int(agent_id) + 1}"}
            processed_data = self._preprocess_aux_data(aux_data)
            
            auxdata_list = []
            for key, value in processed_data.items():
                aux_item = {"key": key}
                
                if isinstance(value, str):
                    aux_item.update({
                        "type": 0,
                        "stringValue": value
                    })
                elif isinstance(value, bool):
                    aux_item.update({
                        "type": 2,
                        "boolValue": value
                    })
                elif isinstance(value, (int, float, np.integer, np.floating)):
                    aux_item.update({
                        "type": 1,
                        "doubleValue": float(value)
                    })
                else:
                    aux_item.update({
                        "type": 0,
                        "stringValue": str(value)
                    })
                
                auxdata_list.append(aux_item)
            
            platformAux = [{
                "name": f"blue_{int(agent_id) + 1}",
                "index": int(agent_id) + 1,
                "auxdata": auxdata_list
            }]
            
            command_data["platformAux"] = platformAux
            result = self.env._take_action("afsim_aux_command", **command_data)
            # print(f"发送辅助数据到 {agent_id}: {platformAux}")
            return True
        except Exception as e:
            return False

    def _preprocess_aux_data(self, aux_data: dict) -> dict:
        '''
        预处理辅助数据，处理特殊字段和numpy类型
        '''
        processed_data = {}
        
        for key, value in aux_data.items():
            
            if key.lower() == 'position':
                if isinstance(value, (list, tuple, np.ndarray)):
                    try:
                        pos_array = np.array(value)
                        if len(pos_array) >= 2:
                            processed_data['target_lat'] = float(pos_array[0])
                            processed_data['target_lon'] = float(pos_array[1])
                            if len(pos_array) >= 3:
                                processed_data['target_alt'] = float(pos_array[2])
                            continue
                        else:
                            processed_data['position_error'] = f"Invalid position: {value}"
                            continue
                    except Exception as e:
                        processed_data['position_error'] = str(e)
                        continue
            
            if isinstance(value, np.ndarray):
                if value.size == 1:
                    processed_data[key] = float(value.item())
                elif value.size <= 10:
                    processed_data[key] = value.tolist()
                else:
                    processed_data[key] = f"Array shape={value.shape}, dtype={value.dtype}"
                    
            elif isinstance(value, (np.integer, np.floating)):
                processed_data[key] = float(value)
                
            elif isinstance(value, np.bool_):
                processed_data[key] = bool(value)
                
            elif isinstance(value, (list, tuple)):
                if len(value) <= 5:
                    processed_data[key] = value
                else:
                    processed_data[key] = f"List with {len(value)} elements"
                    
            else:
                processed_data[key] = value
        
        return processed_data
    def reset(self):
        # 假设 scenario_paths 已在 __init__ 里存好，可以直接使用
        # 可以调用 self.env.reset() 或者重新 start（取决于 ArkServiceEnv 接口）

        # 获取初始观测
        obs = self.get_obs()
        return obs
    def step(self, actions):
        """
        :param actions: List[dict]，每个 dict 是一架飞机的动作
                        例如 [{'speed':..., 'height':..., 'heading':..., 'position':[x,y]}, ...]
        :return: next_obs, rewards, done, info
        """
        next_obs = None
        rewards = []
        dones = []
        info = {}

        for i, act in enumerate(actions):
            
            try:
                # 创建act的副本，避免修改原始actions
                act_copy = act.copy()
                act_copy["command_id"] = self.command_id
                
                # 移除指定的决策键值对
                keys_to_remove = ['use_defense_decision', 'use_attack_decision', 'use_support_decision', 'use_radar_decision']
                for key in keys_to_remove:
                    act_copy.pop(key, None)  # 使用pop(key, None)避免键不存在时报错
                
                # 发送辅助数据
                self.send_aux_data(
                    agent_id=str(i),
                    aux_data=act_copy
                )
                time.sleep(0.3)
            except Exception as e:
                print(f"step执行失败: {e}")

        # 获取新的观测
        time.sleep(1)
        next_obs = self.get_obs()
        self.command_id += 1
        while(not next_obs):
            time.sleep(1)
            next_obs = self.get_obs()
        for i, our in enumerate(next_obs['our_aircrafts']):
            rewards.append(self.get_reward(i))
            dones.append(self.is_done(i))

        done = all(dones)
        return next_obs, rewards, done, info
    def get_obs(self):
        # print(self.env.platforms_position)
        return self.env.platforms_position
    def get_reward(self,agent_id):
        agent_id = int(agent_id)
        return 0.5 
    def is_done(self,agent_id):
        agent_id = int(agent_id)
        return False    
    def close(self):
        try:
            self.env.close()
        except Exception as e:
            print(f"关闭底层环境失败: {e}")
        
    # def is_done(self):
    #     return True

class ResponseHandler(threading.Thread):
    def __init__(self, env):
        super().__init__()
        self.env = env
        self._stop_event = threading.Event()
        self.daemon = True  # 设置为守护线程，主线程退出时自动结束       
    def run(self):
        """持续处理来自仿真环境的响应"""
        while not self._stop_event.is_set():
            try:
                # 非阻塞接收消息
                if self.env.socket.poll(100, zmq.POLLIN):  # 100ms超时
                    frames = self.env.socket.recv_multipart()
                    reply = frames[-1].decode('utf-8')
                    self._process_message(reply)
            except zmq.ZMQError as e:
                if e.errno == zmq.EAGAIN:  # 忽略正常超时
                    print(f"消息处理错误: {e}")
            time.sleep(0.05)  # 避免CPU占用过高
    def _process_message(self, message):
        """处理接收到的消息"""
        try:
            data = json.loads(message)
            platforms = []
            enemies = []
            our_aircrafts = []
            missiles = []
            # 处理平台位置信息
            #print("data",data)
            if "customizedsituation" in data:
                self.env.clear_platforms_position()                
                # 先处理所有平台，建立名称到ID的映射
                aircraft_name_to_id = {}
                
                for platform in data["customizedsituation"]["platforms"]:
                    
                    # 提取速度、航向等信息
                    velocity_ned = platform["velocityNED"]
                    heading_rad = platform["orientationNED"][0]
                    entity = {
                        'position': np.array([platform["locationLLA"][0], platform["locationLLA"][1]]),
                        'speed': float(np.linalg.norm(velocity_ned)),
                        'height': platform["locationLLA"][2],
                        'heading': float(np.degrees(heading_rad) % 360)
                    }
                    
                    # 处理飞机（非导弹）
                    if platform["side"] == 'red' and "fox" not in platform["name"] and platform.get("category") != "missile":
                        entity["name"] = platform["name"]
                        enemies.append(entity)
                        aircraft_name_to_id[platform["name"]] = len(enemies) - 1  # 敌机ID
                    elif platform["side"] == 'blue' and "fox" not in platform["name"] and platform.get("category") != "missile":
                        if "quantityRemaining" in platform["weapons"]["fox1"]:
                            entity["Interceptor_missile_nums"] = int(platform["weapons"]["fox1"]["quantityRemaining"])
                        else:
                            entity["Interceptor_missile_nums"] = 0
                        entity["name"] = platform["name"]
                        our_aircrafts.append(entity)
                        aircraft_name_to_id[platform["name"]] = len(our_aircrafts) - 1  # 我方飞机ID
                    
                    # 处理导弹
                    elif platform.get("category") == "missile":
                        missile_info = self._process_missile_data(platform, aircraft_name_to_id)
                        if missile_info:
                            missiles.append(missile_info)
                
                state = {
                    "enemies": enemies,
                    "our_aircrafts": our_aircrafts,
                    "missiles": missiles
                }
                #print("处理平台信息:",state)
                #print(f"处理完成 - 我方飞机: {len(our_aircrafts)}, 敌方飞机: {len(enemies)}, 导弹: {len(missiles)}")
                self.env.platforms_position = state
                
        except json.JSONDecodeError:
            print(f"无效的JSON消息: {message}")
    def _process_missile_data(self, missile_platform, aircraft_name_to_id):
        """
        处理单个导弹的数据
        param missile_platform: 导弹平台数据
        param aircraft_name_to_id: 飞机名称到ID的映射
        return: 导弹信息字典或None
        """
        try:
            # 基本导弹信息
            missile_info = {
                'position': [missile_platform["locationLLA"][0], missile_platform["locationLLA"][1]],
                'height': missile_platform["locationLLA"][2],
                'speed': np.linalg.norm(missile_platform["velocityNED"]),
                'target': -1,  # 默认无目标
            }
            
            # 只处理红方导弹（攻击我方的导弹）
            if missile_platform["side"] != 'red':
                return None
                
            # 查找导弹的目标
            target_aircraft_id = self._find_missile_target(missile_platform, aircraft_name_to_id)
            missile_info['target'] = target_aircraft_id
            
            return missile_info
            
        except Exception as e:
            print(f"处理导弹数据失败: {e}")
            return None
    def _find_missile_target(self, missile_platform, aircraft_name_to_id):
        """
        从导弹数据中找到目标飞机的ID
        param missile_platform: 导弹平台数据
        param aircraft_name_to_id: 飞机名称到ID的映射
        return: 目标飞机ID，如果没有目标返回-1
        """
        try:
            # 检查是否有当前目标
            if not missile_platform.get('hasCurrentTarget', False):
                return -1
            
            # 从tracks中找到质量最高的蓝方目标
            tracks = missile_platform.get('tracks', [])
            if not tracks:
                return -1
            
            # 找到trackQuality最高的蓝方飞机目标
            best_target = None
            highest_quality = -1
            
            for track in tracks:
                # 只考虑蓝方目标，且不是导弹
                if (track.get('side') == 'blue' and 
                    track.get('trackQuality', 0) > highest_quality and
                    'fox' not in track.get('targetName', '').lower()):
                    
                    highest_quality = track.get('trackQuality', 0)
                    best_target = track
            
            if best_target:
                target_name = best_target.get('targetName', '')
                # 在飞机名称映射中查找对应的ID
                if target_name in aircraft_name_to_id:
                    return aircraft_name_to_id[target_name]
                else:
                    print(f"警告: 找不到目标飞机 {target_name} 的ID映射")
                    return -1
            
            return -1
            
        except Exception as e:
            print(f"查找导弹目标失败: {e}")
            return -1
    def stop(self):
        """安全停止线程"""
        self._stop_event.set()

    def join(self, timeout=None):
        """带超时的join"""
        super().join(timeout)
        if self.is_alive():
            # 强制设置daemon属性，让主线程退出时强制结束
            self.daemon = True


def main():
    control = arksim_env(service_address="tcp://127.0.0.1:60004", scenario_paths=["D:/Code/luoyang2025/arksim_project/smart_air_arksim/2v2_six_dof.txt"])
    try:
        while True:
            print("0: 退出  ")
            print("1: 加速  ")
            print("2: 减速  ")
            print("3: 上升  ")
            print("4: 下降  ")
            print("5: 左转  ")
            print("6: 右转  ")
            print("7: obs   ")
            user_input = int(input("\n动作: "))
            if user_input == 1:
                    control.accelerate()
            elif user_input == 2:
                   control.decelerate()
            elif user_input == 3:
                    control.ascend()
            elif user_input == 4:
                    control.descend()
            elif user_input == 5:
                    control.turn_left()
            elif user_input == 6:
                    control.turn_right()
            elif user_input == 7:
                    control.get_obs()
            elif user_input == 0:
                    print(f"正常退出")
                    break
            else:
                print(f"无效的命令")
    except KeyboardInterrupt:
        print("\n键盘中断,正在退出...")
    except Exception as e:
        print(f"发生错误: {e}")
    finally:
        control.close()

if __name__ == "__main__":
    main()
