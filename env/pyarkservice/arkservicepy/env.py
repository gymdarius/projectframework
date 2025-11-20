import zmq
import json
import uuid
import base64
import logging
import traceback
from google.protobuf.json_format import MessageToJson
from .proto import arksimActions_pb2 as afsimactions

class ArkServiceEnv:
    """
    ArkService仿真环境控制类
    
    提供仿真环境控制和实体控制的功能接口。
    
    主要功能:
    - 仿真环境控制：启动、暂停、继续、停止、步进等
    - 实体控制：设置速度、高度等
    """
    def __init__(self, service_address="tcp://10.182.30.95:60004"):
        """
        初始化环境
        Args:
            service_address: 仿真服务地址
        """
        # 设置日志
        self.logger = logging.getLogger(self.__class__.__name__)
        self.logger.setLevel(logging.INFO)
        handler = logging.StreamHandler()
        formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        handler.setFormatter(formatter)
        self.logger.addHandler(handler)
        
        self.logger.info("开始初始化环境...")
        #增加平台位置信息
        self.platforms_position = {}
        
        try:
            # 通信初始化
            self.service_address = service_address
            socket_id = uuid.uuid4().hex[:8].encode()
            
            # 创建ZMQ上下文和socket
            self.context = zmq.Context()
            self.socket = self.context.socket(zmq.DEALER)
            self.socket.setsockopt(zmq.LINGER, 0)
            
            # 设置socket ID
            self.socket.setsockopt(zmq.ROUTING_ID, socket_id)
            self.logger.debug(f"设置Socket ID: {socket_id.decode()}")
            
            # 连接到服务
            self.logger.debug(f"正在连接到服务: {self.service_address}")
            self.socket.connect(self.service_address)
            self.logger.info(f"成功连接到服务: {self.service_address}")
            
            # 仿真状态初始化
            self.uuid = None
            
            self.logger.info("环境初始化完成")
            
        except Exception as e:
            self.logger.error(f"环境初始化失败: {e}")
            traceback.print_exc()
            raise

    def _setup_environment(self, scenario_paths=None, exec_type=1, timestep=1.5, realtime=True, offscreen=False, random_seed=0, sim_type=2):
        """
        内部方法：初始化仿真实例，与仿真系统建立连接
        Args:
            scenario_paths (list, optional): 想定文件路径列表
            exec_type (int): 执行类型 (0: mission, 1: warlock)
            timestep (float): 仿真步长
            realtime (bool): 是否实时仿真
            offscreen (bool): 是否无界面模式
            random_seed (int): 随机种子
            sim_type (int): 仿真类型
        """
        start_data = {
            "fn": "start",
            "args": {
                "exec": exec_type,
                "offscreen": offscreen,
                "randomSeed": random_seed,
                "timestep": timestep,
                "realtime": realtime,
                "simType": sim_type
            }
        }

        if scenario_paths:
            start_data["args"]["scenarios"] = scenario_paths

        serialized_data = json.dumps(start_data, ensure_ascii=False).encode('utf-8')
        self.socket.send(serialized_data)
        self.logger.debug(f"发送启动数据: {serialized_data}")

        routing_id, reply = self.socket.recv_multipart()
        self.logger.debug(f"收到响应: {reply}")
        data_j = json.loads(reply.decode('utf-8'))

        if data_j.get("code") != 0:
            raise Exception(f"启动仿真失败: {data_j.get('msg')}")

        self.uuid = data_j.get('data', {}).get('uuid')
        if not self.uuid:
            raise Exception("未能获取有效的UUID")

        self.logger.info(f"仿真实例UUID: {self.uuid}")

    def clear_platforms_position(self):
        """
        清除平台位置信息
        """
        self.platforms_position = {}
        #self.logger.info("清除平台位置信息")
    
    def start(self, scenario_paths=None):
        """
        启动仿真
        Args:
            scenario_paths (list, optional): 想定文件路径列表
        Returns:
            str: 仿真实例的UUID
        """
        try:
            print("开始启动仿真...")
            self._setup_environment(scenario_paths=scenario_paths)
            return self.uuid
        except Exception as e:
            self.logger.error(f"启动仿真失败: {e}")
            return None

    def pause_simulation(self):
        """
        暂停仿真
        """
        try:
            json_message = {
                "fn": "pause",
                "uuid": self.uuid
            }
            self.socket.send_string(json.dumps(json_message))
            return self._handle_response("暂停仿真")
        except Exception as e:
            self.logger.error(f"暂停仿真失败: {e}")
            return False

    def resume_simulation(self):
        """
        继续仿真
        """
        try:
            json_message = {
                "fn": "resume",
                "uuid": self.uuid
            }
            self.socket.send_string(json.dumps(json_message))
            return self._handle_response("继续仿真")
        except Exception as e:
            self.logger.error(f"继续仿真失败: {e}")
            return False

    def stop_simulation(self):
        """
        停止仿真
        """
        try:
            json_message = {
                "fn": "stop",
                "uuid": self.uuid
            }
            self.socket.send_string(json.dumps(json_message))
            return self._handle_response("停止仿真")
        except Exception as e:
            self.logger.error(f"停止仿真失败: {e}")
            return False

    def step_simulation(self, steps=1):
        """
        仿真步进
        Args:
            steps (int): 步进次数
        """
        try:
            json_message = {
                "fn": "runstep",
                "step": steps,
                "uuid": self.uuid
            }
            self.socket.send_string(json.dumps(json_message))
            return self._handle_response("仿真步进")
        except Exception as e:
            self.logger.error(f"仿真步进失败: {e}")
            return False

    def fast_forward(self, time_to_advance):
        """
        快进仿真
        Args:
            time_to_advance (float): 快进到指定时间点
        """
        try:
            json_message = {
                "fn": "advance_to_time",
                "time": time_to_advance,
                "uuid": self.uuid
            }
            self.socket.send_string(json.dumps(json_message))
            return self._handle_response("快进仿真")
        except Exception as e:
            self.logger.error(f"快进仿真失败: {e}")
            return False

    def set_simulation_rate(self, rate):
        """
        设置仿真速率
        Args:
            rate (float): 仿真速率
        """
        try:
            json_message = {
                "fn": "set_clock_rate",
                "rate": rate,
                "uuid": self.uuid
            }
            self.socket.send_string(json.dumps(json_message))
            return self._handle_response("设置仿真速率")
        except Exception as e:
            self.logger.error(f"设置仿真速率失败: {e}")
            return False

    def send_agent_control(self, agent_id):
        """
        发送agent控制权获取消息，仅需在首次发送控制指令前调用一次
        Args:
            agent_id (str): 智能体ID
        """
        try:
            agent_control_msg = afsimactions.AgentContrl(
                action=afsimactions.E_Actions.E_SetAgentOutsideControl,
                agent_id=agent_id
            )
            actions = afsimactions.ActionsFromOutside(
                a_agentcontrl=[agent_control_msg]
            )
            
            proto_msg = MessageToJson(actions)
            json_message = {
                "fn": "proto",
                "proto": proto_msg,
                "uuid": self.uuid
            }
            
            self.logger.debug(f"发送控制消息: {json_message}")
            # self.socket.send(json.dumps(json_message))
            self.socket.send_string(json.dumps(json_message))
            return self._handle_response("获取控制权")
            
        except Exception as e:
            self.logger.error(f"发送agent控制消息失败: {e}")
            return False

    def _take_action(self, action_type: str, agent_id: str, **params):
        """
        发送实体控制指令
        Args:
            action_type: 命令类型
            agent_id: 智能体ID
            params: 命令参数
        Returns:
            bool: 命令是否成功发送
        """
        try:
            if not self.uuid:
                raise Exception("仿真未初始化")

            action = {
                "command_type": action_type,
                "command_data": {
                    "agent_id": agent_id,
                    **params
                }
            }

            if not self._validate_command_params(action["command_type"], action["command_data"]):
                raise ValueError("命令参数无效")

            proto_msg = self._build_proto_message(action["command_type"], action["command_data"])
            if not proto_msg:
                raise Exception("构建proto消息失败")

            #proto_str = MessageToJson(proto_msg, including_default_value_fields=True)
            proto_str = MessageToJson(proto_msg)
            json_message = {
                "fn": "proto",
                "proto": proto_str,
                "uuid": self.uuid
            }

            self.logger.debug(f"发送控制指令: {action_type}")
            self.socket.send_string(json.dumps(json_message))
            # return self._handle_response("发送控制指令")
            return True

        except Exception as e:
            self.logger.error(f"动作执行失败: {e}")
            return False

    def _handle_response(self, operation_name: str) -> bool:
        """
        处理响应消息
        Args:
            operation_name: 操作名称，用于日志
        Returns:
            bool: 操作是否成功
        """
        try:
            frames = self.socket.recv_multipart()
            reply = frames[-1].decode('utf-8')
            response = json.loads(reply)            
            success = response.get("code", -1) == 0
            if not success:
                self.logger.error(f"{operation_name}失败: {response.get('msg', '未知错误')}")
            return success
                
        except Exception as e:
            self.logger.error(f"处理响应失败: {e}")
            return False

    def _validate_command_params(self, command_type: str, command_data: dict) -> bool:
        """
        验证命令参数
        Args:
            command_type: 命令类型
            command_data: 命令参数
        Returns:
            bool: 参数是否有效
        """
        try:
            if command_type in ["set_agent_control", "release_agent_control"]:
                if not command_data.get("agent_id"):
                    self.logger.error("agent_id is required for agent control")
                    return False
            elif command_type == "set_desired_heading":
                if not command_data.get("agent_id") or "desired_heading" not in command_data:
                    self.logger.error("agent_id and desired_heading required for set_desired_heading")
                    return False
            elif command_type == "set_desired_altitude":
                if not command_data.get("agent_id") or "desired_altitude" not in command_data:
                    self.logger.error("agent_id and desired_altitude required for set_desired_altitude")
                    return False
            elif command_type == "set_desired_velocity":
                if not command_data.get("agent_id") or "desired_velocity" not in command_data:
                    self.logger.error("agent_id and desired_velocity required for set_desired_velocity")
                    return False
            elif command_type == "go_to_location":
                if not command_data.get("agent_id") or "reportedLocationLLA" not in command_data:
                    self.logger.error("agent_id and reportedLocationLLA required for go_to_location")
                    return False
            elif command_type == "follow_route":
                if not command_data.get("agent_id") or "repeatedpoint" not in command_data:
                    self.logger.error("agent_id and repeatedpoint required for follow_route")
                    return False
            elif command_type == "sensor_action":
                if not command_data.get("agent_id") or "action" not in command_data:
                    self.logger.error("agent_id and action required for sensor_action")
                    return False
            elif command_type == "change_sensor_mode":
                if not command_data.get("agent_id") or "mode" not in command_data:
                    self.logger.error("agent_id and mode required for change_sensor_mode")
                    return False
            elif command_type == "fire_at_target":
                if not command_data.get("agent_id") or "trck_id" not in command_data:
                    self.logger.error("agent_id and trck_id required for fire_at_target")
                    return False
            elif command_type == "fire_slavo_at_target":
                if not command_data.get("agent_id") or "trck_id" not in command_data:
                    self.logger.error("agent_id and trck_id required for fire_slavo_at_target")
                    return False
            elif command_type == "change_jamming_mode":
                if not command_data.get("agent_id") or not all(k in command_data for k in ["aFrequency", "aBandwidth", "aBeamNumber"]):
                    self.logger.error("agent_id, aFrequency, aBandwidth, and aBeamNumber required for change_jamming_mode")
                    return False
            elif command_type == "send_msg_to_platform":
                if not command_data.get("agent_id") or not command_data.get("target_id") or not command_data.get("message"):
                    self.logger.error("agent_id, target_id, and message required for send_msg_to_platform")
                    return False
            elif command_type == "send_msg_to_command_chain":
                if not command_data.get("agent_id") or not command_data.get("target_id") or not command_data.get("message"):
                    self.logger.error("agent_id, target_id, and message required for send_msg_to_command_chain")
                    return False
            elif command_type == "afsim_aux_command":
                if "platformAux" not in command_data:
                    self.logger.error("platformAux required for afsim_aux_command")
                    return False
            else:
                self.logger.error(f"未知的命令类型: {command_type}")
                return False
            return True
        except Exception as e:
            self.logger.error(f"参数验证失败: {e}")
            return False

    def _build_proto_message(self, command_type: str, command_data: dict):
        actions_msg = afsimactions.ActionsFromOutside()
        if command_type == "set_agent_control":
            agent_ctrl = afsimactions.AgentContrl()
            agent_ctrl.action = afsimactions.E_Actions.E_SetAgentOutsideControl
            agent_ctrl.agent_id = command_data.get("agent_id", "")
            actions_msg.a_agentcontrl.append(agent_ctrl)
        elif command_type == "release_agent_control":
            agent_ctrl = afsimactions.AgentContrl()
            agent_ctrl.action = afsimactions.E_Actions.E_ReleaseOutsideControl
            agent_ctrl.agent_id = command_data.get("agent_id", "")
            actions_msg.a_agentcontrl.append(agent_ctrl)
        elif command_type == "set_desired_heading":
            heading_msg = afsimactions.DesiredHeading()
            heading_msg.agent_id = command_data.get("agent_id", "")
            heading_msg.desired_heading = float(command_data.get("desired_heading", 0.0))
            if "desired_velocity" in command_data:
                heading_msg.has_desired_velocity = True
                heading_msg.desired_velocity = float(command_data.get("desired_velocity", 0.0))
            else:
                heading_msg.has_desired_velocity = False
            if "desired_turn_direction" in command_data:
                heading_msg.has_desired_turn_direction = True
                heading_msg.desired_turn_direction = int(command_data.get("desired_turn_direction", 0))
            else:
                heading_msg.has_desired_turn_direction = False
            actions_msg.a_desiredheading.append(heading_msg)
        elif command_type == "set_desired_altitude":
            alt_msg = afsimactions.DesiredAltitude()
            alt_msg.agent_id = command_data.get("agent_id", "")
            alt_msg.desired_altitude = float(command_data.get("desired_altitude", 0.0))
            if "desired_altitude_rate" in command_data:
                alt_msg.has_desired_altitude_rate = True
                alt_msg.desired_altitude_rate = float(command_data.get("desired_altitude_rate", 0.0))
            else:
                alt_msg.has_desired_altitude_rate = False
            actions_msg.a_desiredaltitude.append(alt_msg)
        elif command_type == "set_desired_velocity":
            vel_msg = afsimactions.DesiredVelocity()
            vel_msg.agent_id = command_data.get("agent_id", "")
            vel_msg.desired_velocity = float(command_data.get("desired_velocity", 0.0))
            vel_msg.linearAccel = float(command_data.get("linearAccel", 0.0))
            actions_msg.a_desiredvelocity.append(vel_msg)
        elif command_type == "go_to_location":
            loc_msg = afsimactions.GoToLocation()
            loc_msg.agent_id = command_data.get("agent_id", "")
            loc_msg.priority = int(command_data.get("priority", 0))
            loc = command_data.get("reportedLocationLLA", [])
            if isinstance(loc, list):
                loc_msg.reportedLocationLLA.extend([float(x) for x in loc])
            actions_msg.a_gotolocation.append(loc_msg)
        elif command_type == "follow_route":
            route_msg = afsimactions.FollowRoute()
            route_msg.agent_id = command_data.get("agent_id", "")
            route_msg.aRouteName = command_data.get("aRouteName", "")
            points = command_data.get("repeatedpoint", [])
            for pt in points:
                wp = afsimactions.Waypoint()
                wp.WaypointID = pt.get("WaypointID", "")
                wp.speed = float(pt.get("speed", 0.0))
                loc = pt.get("reportedLocationLLA", [])
                if isinstance(loc, list):
                    wp.reportedLocationLLA.extend([float(x) for x in loc])
                route_msg.repeatedpoint.append(wp)
            actions_msg.a_followroute.append(route_msg)
        elif command_type == "sensor_action":
            sensor_msg = afsimactions.SensorAction()
            sensor_msg.action = int(command_data.get("action", 0))
            agent = afsimactions.AgentName()
            agent.agent_id = command_data.get("agent_id", "")
            agent.Component_id = command_data.get("Component_id", "")
            sensor_msg.agent.CopyFrom(agent)
            actions_msg.a_sensoraction.append(sensor_msg)
        elif command_type == "change_sensor_mode":
            change_msg = afsimactions.ChangeSensorMode()
            agent = afsimactions.AgentName()
            agent.agent_id = command_data.get("agent_id", "")
            agent.Component_id = command_data.get("Component_id", "")
            change_msg.agent.CopyFrom(agent)
            change_msg.mode = command_data.get("mode", "")
            actions_msg.a_changesensormode.append(change_msg)
        elif command_type == "fire_at_target":
            fire_msg = afsimactions.FireAtTarget()
            fire_msg.action = afsimactions.E_Actions.E_FireAtTarget
            agent = afsimactions.AgentName()
            agent.agent_id = command_data.get("agent_id", "")
            agent.Component_id = command_data.get("Component_id", "")
            fire_msg.agent.CopyFrom(agent)
            fire_msg.trck_id = command_data.get("trck_id", "")
            actions_msg.a_fireattarget.append(fire_msg)
        elif command_type == "fire_slavo_at_target":
            fire_slavo = afsimactions.FireSlavoAtTarget()
            agent = afsimactions.AgentName()
            agent.agent_id = command_data.get("agent_id", "")
            agent.Component_id = command_data.get("Component_id", "")
            fire_slavo.agent.CopyFrom(agent)
            fire_slavo.trck_id = command_data.get("trck_id", "")
            fire_slavo.slavo_size = int(command_data.get("slavo_size", 0))
            actions_msg.a_fireslavoattarget.append(fire_slavo)
        elif command_type == "change_jamming_mode":
            jamming = afsimactions.ChangeJammingMode()
            agent = afsimactions.AgentName()
            agent.agent_id = command_data.get("agent_id", "")
            agent.Component_id = command_data.get("Component_id", "")
            jamming.agent.CopyFrom(agent)
            mode_struct = afsimactions.JammingModeStruct()
            mode_struct.aFrequency = float(command_data.get("aFrequency", 0.0))
            mode_struct.aBandwidth = float(command_data.get("aBandwidth", 0.0))
            mode_struct.aBeamNumber = int(command_data.get("aBeamNumber", 0))
            jamming.mode.CopyFrom(mode_struct)
            actions_msg.a_changejammingmode.append(jamming)
        elif command_type == "send_msg_to_platform":
            msg_platform = afsimactions.SendMsgToPlatform()
            agent = afsimactions.AgentName()
            agent.agent_id = command_data.get("agent_id", "")
            agent.Component_id = command_data.get("Component_id", "")
            msg_platform.agent.CopyFrom(agent)
            msg_platform.target_id = command_data.get("target_id", "")
            msg_platform.message = command_data.get("message", "")
            actions_msg.a_sendmsgtoplatform.append(msg_platform)
        elif command_type == "send_msg_to_command_chain":
            msg_cmd = afsimactions.SendMsgToCommandChain()
            agent = afsimactions.AgentName()
            agent.agent_id = command_data.get("agent_id", "")
            agent.Component_id = command_data.get("Component_id", "")
            msg_cmd.agent.CopyFrom(agent)
            msg_cmd.target_id = command_data.get("target_id", "")
            msg_cmd.mode = int(command_data.get("mode", 0))
            msg_cmd.message = command_data.get("message", "")
            actions_msg.a_sendmsgtocommandchain.append(msg_cmd)
        elif command_type == "afsim_aux_command":
            aux_cmd = afsimactions.AfsimAuxCommand()
            aux_list = command_data.get("platformAux", [])
            for aux_item in aux_list:
                platform_aux = afsimactions.PlatformAuxData()
                platform_aux.name = aux_item.get("name", "")
                platform_aux.index = int(aux_item.get("index", 0))
                aux_data_list = aux_item.get("auxdata", [])
                for ad in aux_data_list:
                    aux = afsimactions.AuxData()
                    aux.key = ad.get("key", "")
                    aux.type = int(ad.get("type", 0))
                    if aux.type == 0:
                        aux.stringValue = ad.get("stringValue", "")
                    elif aux.type == 1:
                        aux.doubleValue = float(ad.get("doubleValue", 0.0))
                    elif aux.type == 2:
                        aux.boolValue = bool(ad.get("boolValue", False))
                    elif aux.type == 3:
                        aux.stringValue = ad.get("stringValue", "")
                    platform_aux.auxdata.append(aux)
                aux_cmd.platformAux.append(platform_aux)
            actions_msg.a_afsimauxcommand.append(aux_cmd)
        else:
            self.logger.error(f"未知的命令类型: {command_type}")
            return None
        return actions_msg

    def close(self):
        """
        清理环境，释放资源
        """
        if self.uuid:
            stop_message = {
                "fn": "stop",
                "uuid": self.uuid
            }
            self.socket.send_string(json.dumps(stop_message))
            # self.socket.recv_multipart()
            
            exit_message = {
                "fn": "exit",
                "uuid": self.uuid
            }
            self.socket.send_string(json.dumps(exit_message))
            # self.socket.recv_multipart()

        self.socket.close()
        self.context.term()

