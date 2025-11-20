import random, threading, time
import numpy as np

class arksim_env:
    def __init__(self, service_address="tcp://10.100.70.140:60004", scenario_paths=["D:/Code/air_to_air/2v2.txt"]):
        # 使用假数据初始化环境
        self.scenario_paths = scenario_paths
        self.uuid = f"fake_uuid_{random.randint(1000, 9999)}"
        self.blue_agents_count = 4
        print(f"仿真已启动（假数据模式），UUID: {self.uuid}")
        
        # 初始化假数据状态
        self._init_fake_data()
        
        # 初始化消息处理（假数据版本）
        self.response_handler = FakeResponseHandler(self)
        self.response_handler.start()
        
        # 模拟获取智能体控制权
        for i in range(self.blue_agents_count):
            agent_id = f"blue_{i + 1}"
            
        
        print("仿真速率已设置为 10.0（假数据）")
    
    def _init_fake_data(self):
        """初始化假数据"""
        self.platforms_position = {
            'our_aircrafts': [
                {
                    'position': np.array([random.uniform(-50, 50), random.uniform(-50, 50)]),
                    'speed': random.uniform(200, 400),
                    'height': random.uniform(5000, 15000),
                    'heading': random.uniform(0, 360)
                } for _ in range(2)
            ],
            'enemies': [
                {
                    'position': np.array([random.uniform(30, 100), random.uniform(30, 100)]),
                    'speed': random.uniform(200, 400),
                    'height': random.uniform(5000, 15000),
                    'heading': random.uniform(0, 360)
                } for _ in range(2)
            ],
            'missiles': [
                {
                    'position': [random.uniform(0, 50), random.uniform(0, 50)],
                    'height': random.uniform(3000, 12000),
                    'speed': random.uniform(600, 1200),
                    'target': random.choice([-1, 0, 1])  # -1表示无目标，0,1表示目标ID
                } for _ in range(random.randint(0, 3))
            ]
        }
    
    def clear_platforms_position(self):
        """清空平台位置信息"""
        self.platforms_position = {
            'our_aircrafts': [],
            'enemies': [],
            'missiles': []
        }
    
    def accelerate(self, agent_id: str = '0'):
        try:
            
            # 模拟更新飞机状态
            self._update_aircraft_state(int(agent_id), 'speed', random.uniform(350, 450))
            return True
        except Exception as e:
            print(f"加速失败: {e}")
            return False
    
    def decelerate(self, agent_id: str = '0'):
        try:
           
            self._update_aircraft_state(int(agent_id), 'speed', random.uniform(100, 200))
            return True
        except Exception as e:
            print(f"减速失败: {e}")
            return False
    
    def ascend(self, agent_id: str = '0'):
        try:
            
            self._update_aircraft_state(int(agent_id), 'height', random.uniform(15000, 25000))
            return True
        except Exception as e:
            print(f"爬升失败: {e}")
            return False
    
    def descend(self, agent_id: str = '0'):
        try:
            
            self._update_aircraft_state(int(agent_id), 'height', random.uniform(2000, 8000))
            return True
        except Exception as e:
            print(f"俯冲失败: {e}")
            return False
    
    def turn_left(self, agent_id: str = '0'):
        try:
            
            current_heading = self.platforms_position['our_aircrafts'][int(agent_id)]['heading']
            new_heading = (current_heading + 90 + random.uniform(-5, 5)) % 360
            self._update_aircraft_state(int(agent_id), 'heading', new_heading)
            return True
        except Exception as e:
            print(f"左转失败: {e}")
            return False
    
    def turn_right(self, agent_id: str = '0'):
        try:
            
            current_heading = self.platforms_position['our_aircrafts'][int(agent_id)]['heading']
            new_heading = (current_heading - 90 + random.uniform(-5, 5)) % 360
            self._update_aircraft_state(int(agent_id), 'heading', new_heading)
            return True
        except Exception as e:
            print(f"右转失败: {e}")
            return False
    
    def send_aux_data(self, agent_id: str = '0'):
        try:
            
            return True
        except Exception as e:
            print(f"发送辅助信息失败: {e}")
            return False
    
    def _update_aircraft_state(self, agent_id, attribute, value):
        """更新飞机状态"""
        if agent_id < len(self.platforms_position['our_aircrafts']):
            self.platforms_position['our_aircrafts'][agent_id][attribute] = value
    
    def reset(self):
        """重置环境"""
        print("重置环境（假数据模式）")
        self._init_fake_data()
        obs = self.get_obs()
        return obs
    
    def step(self, actions):
        """
        执行动作步骤
        :param actions: List[dict]，每个 dict 是一架飞机的动作
        :return: next_obs, rewards, done, info
        """
        
        
        # 模拟执行动作
        for i, act in enumerate(actions):
            try:
                if i < len(self.platforms_position['our_aircrafts']):
                    # 模拟更新飞机位置和状态
                    self.platforms_position['our_aircrafts'][i]['position'] = np.array(act['position'][:2])
                    self.platforms_position['our_aircrafts'][i]['height'] = act['height']
                    self.platforms_position['our_aircrafts'][i]['heading'] = act.get('heading', 
                        self.platforms_position['our_aircrafts'][i]['heading'])
                    self.platforms_position['our_aircrafts'][i]['speed'] = act.get('speed',
                        self.platforms_position['our_aircrafts'][i]['speed'])
            except Exception as e:
                print(f"step执行失败: {e}")
        
        # 模拟环境变化
        self._simulate_environment_changes()
        
        # 获取新的观测
        next_obs = self.get_obs()
        
        # 计算奖励和完成状态
        rewards = []
        dones = []
        for i in range(len(next_obs['our_aircrafts'])):
            rewards.append(self.get_reward(i))
            dones.append(self.is_done(i))
        
        done = all(dones)
        info = {'fake_data': True}
        
        return next_obs, rewards, done, info
    
    def _simulate_environment_changes(self):
        """模拟环境变化"""
        # 随机移动敌机
        for enemy in self.platforms_position['enemies']:
            enemy['position'] += np.array([random.uniform(-2, 2), random.uniform(-2, 2)])
            enemy['heading'] = (enemy['heading'] + random.uniform(-10, 10)) % 360
        
        # 随机移动导弹
        for missile in self.platforms_position['missiles']:
            missile['position'][0] += random.uniform(-5, 5)
            missile['position'][1] += random.uniform(-5, 5)
        
        # 随机添加或移除导弹
        if random.random() < 0.1:  # 10%概率添加导弹
            if len(self.platforms_position['missiles']) < 5:
                self.platforms_position['missiles'].append({
                    'position': [random.uniform(0, 100), random.uniform(0, 100)],
                    'height': random.uniform(3000, 12000),
                    'speed': random.uniform(600, 1200),
                    'target': random.choice([-1, 0, 1])
                })
        
        if random.random() < 0.05:  # 5%概率移除导弹
            if self.platforms_position['missiles']:
                self.platforms_position['missiles'].pop()
    
    def get_obs(self):
        """获取观测数据"""
        
        return self.platforms_position
    
    def get_reward(self, agent_id):
        """获取奖励"""
        agent_id = int(agent_id)
        # 返回随机奖励
        return random.uniform(-1.0, 1.0)
    
    def is_done(self, agent_id):
        """检查是否完成"""
        agent_id = int(agent_id)
        # 随机返回完成状态
        return random.random() < 0.01  # 1%概率返回完成
    
    def set_simulation_rate(self, rate):
        """设置仿真速率（假数据）"""
        print(f"设置仿真速率为 {rate}（假数据模式）")
        return True
    
    def close(self):
        """关闭环境"""
        print("关闭环境（假数据模式）")
        if hasattr(self, 'response_handler'):
            self.response_handler.stop()
            self.response_handler.join()
    # 为了保持兼容性，可以添加一些假的函数
    def _take_action(self, action_type, **kwargs):
        """模拟执行动作"""
        
        return True

class FakeResponseHandler(threading.Thread):
    """假数据响应处理器"""
    
    def __init__(self, env):
        super().__init__()
        self.env = env
        self._stop_event = threading.Event()
        self.daemon = True
    
    def run(self):
        """持续生成假数据更新"""
        while not self._stop_event.is_set():
            try:
                # 每隔一段时间更新假数据
                time.sleep(2.0)  # 2秒更新一次
                self._generate_fake_update()
            except Exception as e:
                print(f"假数据生成错误: {e}")
    
    def _generate_fake_update(self):
        """生成假数据更新"""
        # 模拟环境变化
        self.env._simulate_environment_changes()
        
        # 可以在这里添加更多的假数据生成逻辑
        if random.random() < 0.1:  # 10%概率打印更新信息
            print("假数据环境已更新")
    
    def stop(self):
        """停止假数据生成"""
        self._stop_event.set()

# def main():
#     control = arksim_env(service_address="tcp://127.0.0.1:60004", scenario_paths=["D:/Code/luoyang2025/arksim_project/smart_air_arksim/2v2_six_dof.txt"])
#     try:
#         while True:
#             print("0: 退出  ")
#             print("1: 加速  ")
#             print("2: 减速  ")
#             print("3: 上升  ")
#             print("4: 下降  ")
#             print("5: 左转  ")
#             print("6: 右转  ")
#             print("7: obs   ")
#             user_input = int(input("\n动作: "))
#             if user_input == 1:
#                     control.accelerate()
#             elif user_input == 2:
#                    control.decelerate()
#             elif user_input == 3:
#                     control.ascend()
#             elif user_input == 4:
#                     control.descend()
#             elif user_input == 5:
#                     control.turn_left()
#             elif user_input == 6:
#                     control.turn_right()
#             elif user_input == 7:
#                     control.get_obs()
#             elif user_input == 0:
#                     print(f"正常退出")
#                     break
#             else:
#                 print(f"无效的命令")
#     except KeyboardInterrupt:
#         print("\n键盘中断,正在退出...")
#     except Exception as e:
#         print(f"发生错误: {e}")
#     finally:
#         control.close()

# if __name__ == "__main__":
#     main()