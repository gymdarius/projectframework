import sys
import os

# 添加项目根目录到 Python 路径
root_path = os.path.abspath(os.path.join(os.path.dirname(__file__)))
if root_path not in sys.path:
    sys.path.append(root_path)

from arkservicepy.env import ArkServiceEnv
import time

def test_ark_env():
    # 初始化环境
    env = ArkServiceEnv()
    
    # 默认场景文件路径
    DEFAULT_SCENARIO = "C:/Program Files/Ark/ArkSIM-4.1/demos/timeline/timeline_demo.txt"
    # DEFAULT_SCENARIO = "D:/arkserverSence/orwaca_iads/Start.txt"
    # DEFAULT_SCENARIO = "D:/dev/xuance_ark/scen/ark-v0/start.txt"
    
    # 记录已获取控制权的实体
    controlled_agents = set()
    
    def ensure_agent_control(agent_id):
        """确保实体已获取控制权"""
        if agent_id not in controlled_agents:
            print(f"正在自动获取 {agent_id} 的控制权...")
            if env.send_agent_control(agent_id):
                controlled_agents.add(agent_id)
                print(f"已成功获取 {agent_id} 的控制权")
                return True
            else:
                print(f"获取控制权失败")
                return False
        return True

    try:
        while True:
            print("\n可用命令:")
            print("1: 启动仿真")
            print("2: 暂停仿真")
            print("3: 继续仿真")
            print("4: 停止仿真")
            print("5: 设置仿真速率")
            print("6: 快进仿真")
            print("7: 步进仿真")
            print("8: 实体控制")
            print("9: 测试外部控制指令")
            print("0: 退出")
            
            user_input = int(input("\n请输入命令编号: "))
            
            if user_input == 1:
                try:
                    scenario_path = input(f"请输入想定文件路径 (直接回车使用默认路径: {DEFAULT_SCENARIO}): ").strip()
                    scenario_paths = [scenario_path if scenario_path else DEFAULT_SCENARIO]
                    print(f"即将启动仿真，使用路径: {scenario_paths}")  # 调试
                    uuid = env.start(scenario_paths)
                    print(f"仿真已启动，UUID: {uuid}")
                except Exception as e:
                    print(f"启动失败: {e}")
                
            elif user_input == 2:
                try:
                    if env.pause_simulation():
                        print("仿真已暂停")
                    else:
                        print("暂停失败")
                except Exception as e:
                    print(f"暂停失败: {e}")
                
            elif user_input == 3:
                try:
                    if env.resume_simulation():
                        print("仿真已继续")
                    else:
                        print("继续失败")
                except Exception as e:
                    print(f"继续失败: {e}")
                    
            elif user_input == 4:
                try:
                    print("正在停止仿真...")
                    if env.stop_simulation():
                        print("仿真已停止")
                    else:
                        print("停止失败")
                except Exception as e:
                    print(f"停止失败: {e}")

            elif user_input == 5:
                try:
                    rate = float(input("请输入仿真速率 (0.1 - 1000): "))
                    if env.set_simulation_rate(rate):
                        print(f"仿真速率已设置为 {rate}")
                    else:
                        print("设置速率失败")
                except Exception as e:
                    print(f"设置速率失败: {e}")

            elif user_input == 6:
                try:
                    time_to_advance = float(input("请输入要快进到的时间点: "))
                    if env.fast_forward(time_to_advance):
                        print(f"已快进到时间点 {time_to_advance}")
                    else:
                        print("快进失败")
                except Exception as e:
                    print(f"快进失败: {e}")

            elif user_input == 7:
                try:
                    steps = int(input("请输入步进次数: "))
                    if env.step_simulation(steps):
                        print(f"已完成 {steps} 步仿真")
                    else:
                        print("步进失败")
                except Exception as e:
                    print(f"步进失败: {e}")

            elif user_input == 8:
                try:
                    print("\n实体控制:")
                    agent_id = input("请输入实体ID: ").strip()
                    if ensure_agent_control(agent_id):
                        print("\n可用控制命令:")
                        print("1: 设置速度")
                        print("2: 设置高度")
                        print("3: 设置航向")
                        print("0: 返回上级菜单")
                        
                        control_input = int(input("\n请输入控制命令编号: "))
                        
                        if control_input == 1:
                            speed = float(input("请输入速度值: "))
                            if env._take_action("set_speed", agent_id, speed=speed):
                                print(f"已设置 {agent_id} 的速度为 {speed}")
                            else:
                                print("设置速度失败")
                                
                        elif control_input == 2:
                            height = float(input("请输入高度值: "))
                            if env._take_action("set_height", agent_id, height=height):
                                print(f"已设置 {agent_id} 的高度为 {height}")
                            else:
                                print("设置高度失败")
                                
                        elif control_input == 3:
                            heading = float(input("请输入航向值: "))
                            if env._take_action("set_heading", agent_id, heading=heading):
                                print(f"已设置 {agent_id} 的航向为 {heading}")
                            else:
                                print("设置航向失败")
                except Exception as e:
                    print(f"实体控制失败: {e}")

            elif user_input == 9:
                test_external_instructions(env)

            elif user_input == 0:
                print("正在退出...")
                break

            else:
                print("无效的命令编号")
                
    except KeyboardInterrupt:
        print("\n检测到键盘中断，正在退出...")
    except Exception as e:
        print(f"发生错误: {e}")
    finally:
        env.close()

def test_external_instructions(env):
    """
    测试各种外部控制指令
    """
    while True:
        print("\n测试外部控制指令:")
        print("1: 设置控制权 (set_agent_control)")
        print("2: 释放控制权 (release_agent_control)")
        print("3: 设置期望朝向 (set_desired_heading)")
        print("4: 设置期望高度 (set_desired_altitude)")
        print("5: 设置期望速度 (set_desired_velocity)")
        print("6: 定位 (go_to_location)")
        print("7: 路径跟随 (follow_route)")
        print("8: 传感器指令 (sensor_action)")
        print("9: 改变传感器模式 (change_sensor_mode)")
        print("10: 开火 (fire_at_target)")
        print("11: 齐射开火 (fire_slavo_at_target)")
        print("12: 改变干扰模式 (change_jamming_mode)")
        print("13: 发送平台消息 (send_msg_to_platform)")
        print("14: 发送指挥链消息 (send_msg_to_command_chain)")
        print("15: 发送辅助命令 (afsim_aux_command)")
        print("0: 返回上级菜单")
        
        choice = input("\n请输入测试指令编号: ").strip()
        if choice == "0":
            break
        
        # 提示输入实体ID，并可选输入 Component_id
        agent_id = input("请输入实体ID: ").strip()
        comp_id = input("请输入Component_id (可空): ").strip()
        command_data = {"agent_id": agent_id}
        if comp_id:
            command_data["Component_id"] = comp_id
        print(f"agent_id: {agent_id}")
        print(f"command_data: {command_data}")
        if choice == "1":
            # set_agent_control
            result = env._take_action("set_agent_control", agent_id)
        elif choice == "2":
            # release_agent_control
            result = env._take_action("release_agent_control", agent_id)
        elif choice == "3":
            # set_desired_heading
            desired_heading = input("请输入期望朝向 (浮点数): ").strip()
            command_data["desired_heading"] = float(desired_heading)
            # 可选参数
            desired_velocity = input("请输入期望速度 (可选, 空则忽略): ").strip()
            if desired_velocity:
                command_data["desired_velocity"] = float(desired_velocity)
            desired_turn_direction = input("请输入转向方向 (0 左 / 1 右, 可选): ").strip()
            if desired_turn_direction:
                command_data["desired_turn_direction"] = int(desired_turn_direction)
            #result = env._take_action("set_desired_heading", agent_id, **command_data)
            result = env._take_action("set_desired_heading", **command_data)
        elif choice == "4":
            # set_desired_altitude
            desired_altitude = input("请输入期望高度 (浮点数): ").strip()
            command_data["desired_altitude"] = float(desired_altitude)
            desired_altitude_rate = input("请输入高度速率 (可选): ").strip()
            if desired_altitude_rate:
                command_data["desired_altitude_rate"] = float(desired_altitude_rate)
            #result = env._take_action("set_desired_altitude", agent_id, **command_data)
            result = env._take_action("set_desired_altitude", **command_data)
        elif choice == "5":
            # set_desired_velocity
            desired_velocity = input("请输入期望速度 (浮点数): ").strip()
            command_data["desired_velocity"] = float(desired_velocity)
            linear_accel = input("请输入线性加速度: ").strip()
            command_data["linearAccel"] = float(linear_accel)
            #result = env._take_action("set_desired_velocity", agent_id, **command_data)
            result = env._take_action("set_desired_velocity", **command_data)
        elif choice == "6":
            # go_to_location
            priority = input("请输入优先级 (整数): ").strip()
            command_data["priority"] = int(priority)
            loc = input("请输入位置数据，使用逗号分隔 (例如: 1.0,2.0,3.0): ").strip()
            loc_list = [float(x) for x in loc.split(",") if x.strip()]
            command_data["reportedLocationLLA"] = loc_list
            #result = env._take_action("go_to_location", agent_id, **command_data)
            result = env._take_action("go_to_location", **command_data)
        elif choice == "7":
            # follow_route
            route_name = input("请输入路线名称: ").strip()
            command_data["aRouteName"] = route_name
            # 模拟一个路径点信息
            print("请输入一个路径点信息：")
            wp_id = input("路径点ID: ").strip()
            wp_speed = input("路径点速度: ").strip()
            wp_loc = input("路径点位置，使用逗号分隔 (例如: 1.0,2.0,3.0): ").strip()
            wp = {
                "WaypointID": wp_id,
                "speed": float(wp_speed),
                "reportedLocationLLA": [float(x) for x in wp_loc.split(",") if x.strip()]
            }
            command_data["repeatedpoint"] = [wp]
            #result = env._take_action("follow_route", agent_id, **command_data)
            result = env._take_action("follow_route", **command_data)
        elif choice == "8":
            # sensor_action
            action_val = input("请输入传感器动作代码 (整数): ").strip()
            command_data["action"] = int(action_val)
            #result = env._take_action("sensor_action", agent_id, **command_data)
            result = env._take_action("sensor_action", **command_data)
        elif choice == "9":
            # change_sensor_mode
            mode = input("请输入传感器模式 (字符串): ").strip()
            command_data["mode"] = mode
            #result = env._take_action("change_sensor_mode", agent_id, **command_data)
            result = env._take_action("change_sensor_mode", **command_data)
        elif choice == "10":
            # fire_at_target
            trck_id = input("请输入目标ID (trck_id): ").strip()
            command_data["trck_id"] = trck_id
            #result = env._take_action("fire_at_target", agent_id, **command_data)
            result = env._take_action("fire_at_target", **command_data)
        elif choice == "11":
            # fire_slavo_at_target
            trck_id = input("请输入目标ID (trck_id): ").strip()
            slavo_size = input("请输入斜射规模 (整数): ").strip()
            command_data["trck_id"] = trck_id
            command_data["slavo_size"] = int(slavo_size)
            #result = env._take_action("fire_slavo_at_target", agent_id, **command_data)
            result = env._take_action("fire_slavo_at_target", **command_data)
        elif choice == "12":
            # change_jamming_mode
            aFrequency = input("请输入干扰频率 (浮点数): ").strip()
            aBandwidth = input("请输入带宽 (浮点数): ").strip()
            aBeamNumber = input("请输入波束数 (整数): ").strip()
            command_data["aFrequency"] = float(aFrequency)
            command_data["aBandwidth"] = float(aBandwidth)
            command_data["aBeamNumber"] = int(aBeamNumber)
            #result = env._take_action("change_jamming_mode", agent_id, **command_data)
            result = env._take_action("change_jamming_mode", **command_data)
        elif choice == "13":
            # send_msg_to_platform
            target_id = input("请输入目标平台ID: ").strip()
            message = input("请输入消息内容: ").strip()
            command_data["target_id"] = target_id
            command_data["message"] = message
            #result = env._take_action("send_msg_to_platform", agent_id, **command_data)
            result = env._take_action("send_msg_to_platform", **command_data)
        elif choice == "14":
            # send_msg_to_command_chain
            target_id = input("请输入目标指挥链ID: ").strip()
            mode_val = input("请输入模式 (整数): ").strip()
            message = input("请输入消息内容: ").strip()
            command_data["target_id"] = target_id
            command_data["mode"] = int(mode_val)
            command_data["message"] = message
            #result = env._take_action("send_msg_to_command_chain", agent_id, **command_data)
            result = env._take_action("send_msg_to_command_chain", **command_data)
        elif choice == "15":
            # afsim_aux_command
            # 模拟构造一个辅助命令
            platformAux = []
            print("请输入辅助命令信息：")
            aux_name = input("平台名称: ").strip()
            aux_index = input("索引 (整数): ").strip()
            aux_key = input("Aux键: ").strip()
            aux_type = int(input("Aux类型 (0=STRING,1=DOUBLE,2=BOOL,3=DICT): ").strip())
            if aux_type == 0:
                aux_value = input("Aux字符串值: ").strip()
                aux_entry = {"key": aux_key, "type": aux_type, "stringValue": aux_value}
            elif aux_type == 1:
                aux_value = float(input("Aux数值: ").strip())
                aux_entry = {"key": aux_key, "type": aux_type, "doubleValue": aux_value}
            elif aux_type == 2:
                aux_value = input("Aux布尔值 (True/False): ").strip().lower() == "true"
                aux_entry = {"key": aux_key, "type": aux_type, "boolValue": aux_value}
            elif aux_type == 3:
                aux_value = input("Aux字符串值 (DICT对应的JSON字符串): ").strip()
                aux_entry = {"key": aux_key, "type": aux_type, "stringValue": aux_value}
            platformAux.append({
                "name": aux_name,
                "index": int(aux_index),
                "auxdata": [aux_entry]
            })
            command_data["platformAux"] = platformAux
            #result = env._take_action("afsim_aux_command", agent_id, **command_data)
            result = env._take_action("afsim_aux_command", **command_data)
        else:
            print("无效输入，请重新选择。")
            continue
        
        if result:
            print("指令发送成功。")
        else:
            print("指令发送失败。")
            
        time.sleep(1)

if __name__ == "__main__":
    test_ark_env()
