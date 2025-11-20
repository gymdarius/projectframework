"""随机数据生成工具。

用于 demo/联调阶段生成与 UI 兼容的随机数据：
- 敌人/友军列表；
- 自身位置与运动信息；
- 提示字符串与通信状态；
- 系统资源占用（CPU/内存）。

注意：生产环境应替换为真实数据源，本模块仅作占位与自测使用。
"""

import random
import psutil

## 随机数据生成入口
# 后续若切换为其他传输/编码格式，请在调用处替换为实际来源。


# 敌人和友军信息

def generate_random_dict_list(count=3):
    """生成包含经纬高/速度/方向的随机对象列表。

    参数：
        count: 生成元素个数。
    返回：
        list[dict]，键包括 name/longitude/latitude/altitude/speed/direction。
    """
    names = ["Eagle", "Wolf", "Panther", "Raven", "Viper", "Falcon", "Hawk", "Tiger", "Shark", "Fox"]
    return [
        {
            "name": random.choice(names) + str(i),
            "longitude": round(random.uniform(100.0, 120.0), 6),
            "latitude": round(random.uniform(30.0, 50.0), 6),
            "altitude": round(random.uniform(50.0, 300.0), 2),
            "speed": round(random.uniform(10.0, 120.0), 2),
            "direction": random.randint(0, 359)
        }
        for i in range(count)
    ]

def get_enemy_info():
    """返回随机敌方目标列表（2-5 个）。"""
    return generate_random_dict_list(count=random.randint(2, 5))

def get_ally_info():
    """返回随机友方目标列表（2-4 个）。"""
    return generate_random_dict_list(count=random.randint(2, 4))


# 自身信息

def get_self_info():
    """返回随机自身信息字典。"""
    return {
        "longitude": round(random.uniform(100.0, 120.0), 6),
        "latitude": round(random.uniform(30.0, 50.0), 6),
        "altitude": round(random.uniform(50.0, 300.0), 2),
        "speed": round(random.uniform(10.0, 120.0), 2),
        "direction": random.randint(0, 359)
    }


# 字符串

def get_warning_text():
    """返回一条随机的提示/告警文本。"""
    options = [
        "通信连接稳定",
        "警告：敌人正在接近",
        "正在侦查周围区域",
        "已建立数据连接",
        "正在执行任务",
        "低电量警告",
        "网络中断，请检查信号",
        "路径规划完成",
        "系统运行正常",
        "干扰信号检测中..."
    ]
    return random.choice(options)

def get_comm_status():
    """返回一条随机的通信状态描述。"""
    return random.choice([
        "通信正常",
        "通信丢包",
        "信道拥塞",
        "重试中...",
        "网络异常"
    ])


def get_memory_usage():
    """返回内存占用百分比（0-100）。"""
    return int(psutil.virtual_memory().percent)

def get_cpu_usage():
    """返回 CPU 占用百分比（0-100）。

    使用较短的采样间隔以便 UI 流畅刷新。
    """
    return int(psutil.cpu_percent(interval=0.1))

# -----------------------------
def generate_all_data():
    """生成一条完整的 UI 期望数据结构。"""
    return {
        "enemy_info": get_enemy_info(),
        "ally_info": get_ally_info(),
        "self_info": get_self_info(),
        "string_1": get_warning_text(),
        "string_2": get_comm_status(),
        "memory_usage": get_memory_usage(),
        "cpu_usage": get_cpu_usage()
    }
