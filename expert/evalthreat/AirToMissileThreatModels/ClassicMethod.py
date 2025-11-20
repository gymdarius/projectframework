import numpy as np
import warnings

"""
层次分析法
"""
class AHP:
    """
    AHP（层次分析法）权重求解类

    用途：
    - 根据成对比较判断矩阵（criteria）求解各准则/指标的权重向量
    - 提供两种常见求权重的方法：特征向量法（calculate_weights）和均值法（calculate_mean_weights）
    - 计算一致性比率 CR，用于判断判断矩阵的一致性（CR < 0.1 通常认为一致性可接受）
    """
    def __init__(self, criteria):
        # 随机一致性指标（Random Index, RI），n=1..10 的经验常数，用于计算 CR
        # 参考 Saaty 的 AHP 方法；当 n > 9 时，下面代码会给出“无法判断一致性”的警告。
        self.RI = (0, 0, 0.58, 0.9, 1.12, 1.24, 1.32, 1.41, 1.45, 1.49)

        # 判断矩阵（pairwise comparison matrix），要求是 n×n 的正互反矩阵（a_ij = 1 / a_ji, a_ii = 1）
        # 这里不改变传入的数据类型（保持与原实现一致），具体检查在方法内部做。
        self.criteria = criteria

        # 准则数量（矩阵阶数）
        self.num_criteria = criteria.shape[0]

    def calculate_weights(self, input_matrix):
        """
        特征向量法求权重（主特征向量法）

        步骤：
        1) 检查方阵（必须 n×n）
        2) 检查“互反性”：a_ij * a_ji ≈ 1（允许极小数值误差）
        3) 求解最大特征值及其对应特征向量
        4) 将该特征向量按元素和归一化为权重向量
        5) 计算一致性比率 CR = CI / RI，其中 CI = (λ_max - n) / (n - 1)
        """
        input_matrix = np.array(input_matrix)
        n, n1 = input_matrix.shape

        # 断言：矩阵必须是方阵
        # 注意：报错信息 "the matrix is not orthogonal" 与语义不符，实际上应为 "the matrix is not square"
        assert n == n1, "the matrix is not orthogonal"

        # 检查互反性（reciprocal）：a_ij * a_ji ≈ 1
        # 注意：报错信息 "the matrix is not symmetric" 与语义不符，实际上应为 "the matrix is not reciprocal"
        for i in range(n):
            for j in range(n):
                if np.abs(input_matrix[i, j] * input_matrix[j, i] - 1) > 1e-7:
                    raise ValueError("the matrix is not symmetric")

        # 求解特征值和特征向量
        eigen_values, eigen_vectors = np.linalg.eig(input_matrix)

        # 取最大特征值 λ_max 及其对应的特征向量（主特征向量）
        max_eigen = np.max(eigen_values)
        max_index = np.argmax(eigen_values)
        eigen = eigen_vectors[:, max_index]

        # 将特征向量按元素和归一化，得到权重向量（各项为正且和为 1）
        eigen = eigen / eigen.sum()

        # 一致性检验：计算 CI 与 CR
        if n > 9:
            # n>9 时未给出 RI，无法判断一致性 → 返回 CR=None 并给出告警
            CR = None
            warnings.warn("can not judge the uniformity")
        else:
            CI = (max_eigen - n) / (n - 1)   # 一致性指标 CI
            CR = CI / self.RI[n - 1]         # 一致性比率 CR（<0.1 通常认为可接受）

        # 返回：最大特征值、CR、一致化后的权重向量
        return max_eigen, CR, eigen

    def calculate_mean_weights(self, input_matrix):
        """
        均值法（列归一+按行平均）求权重

        步骤：
        1) 检查方阵
        2) 对判断矩阵按列归一化（每列元素 / 该列元素之和）
        3) 对归一化矩阵按行求平均，得到权重向量
        4) 用 A*w 近似估计最大特征值：λ_max ≈ mean((A*w) / w)
        5) 计算一致性比率 CR
        """
        input_matrix = np.array(input_matrix)
        n, n1 = input_matrix.shape

        # 断言：矩阵必须是方阵
        assert n == n1, "the matrix is not orthogonal"

        # 按列归一化
        A_mean = []
        for i in range(n):
            # 第 i 列归一化：该列每个元素 / 该列元素和
            mean_value = input_matrix[:, i] / np.sum(input_matrix[:, i])
            A_mean.append(mean_value)

        # A_mean 现为 n×n 矩阵（行：列索引，列：行索引），下面按“行均值”得到权重
        eigen = []
        A_mean = np.array(A_mean)

        # 对每一列（即原矩阵的每一行）取均值，得到权重向量
        for i in range(n):
            eigen.append(np.sum(A_mean[:, i]) / n)
        eigen = np.array(eigen)

        # 估计 λ_max：利用 A*w 与 w 的按元素比值的均值
        matrix_sum = np.dot(input_matrix, eigen)
        max_eigen = np.mean(matrix_sum / eigen)

        # 一致性检验
        if n > 9:
            CR = None
            warnings.warn("can not judge the uniformity")
        else:
            CI = (max_eigen - n) / (n - 1)
            CR = CI / self.RI[n - 1]

        # 返回：最大特征值（估计值）、CR、权重向量
        return max_eigen, CR, eigen

    def run(self, method="calculate_weights"):
        """
        运行入口：对初始化时的判断矩阵（self.criteria）求权重

        参数：
        - method: str，选择权重求解方法
            - "calculate_weights"       → 主特征向量法
            - "calculate_mean_weights"  → 均值法

        返回：
        - criteria_eigen: np.ndarray 权重向量（和为 1）

        说明：
        - 使用 eval 反射调用方法（有一定安全隐患，生产环境建议用显式映射字典代替）
        - 打印 λ_max、CR 与是否通过一致性检验（CR < 0.1 视为通过）
        """
        # 通过方法名字符串选择实际函数（注意：eval 存在安全隐患）
        weight_func = eval(f"self.{method}")

        # 对 self.criteria 求解权重
        max_eigen, CR, criteria_eigen = weight_func(self.criteria)

        # 输出检验信息（控制台打印）
        print('准则层：最大特征值{:<5f},CR={:<5f},检验{}通过'.format(max_eigen, CR, '' if CR < 0.1 else '不'))
        print('准则层权重={}\n'.format(criteria_eigen))

        # 返回权重向量
        return criteria_eigen
import math as m
"""
    1、角度威胁模型
        初始化参数：
    ----------
    Heading_max: 0 < double类型 < pi/2
             来袭导弹的最大水平攻击角度
    Pitch_max:0 < double类型 < pi/2
              来袭导弹的最大俯仰攻击角度
    omega:0 < double类型 < 1
          水平角度的加权值，越大说明水平角度对角度威胁的影响越大
    Returns
    -----------
    AngleThreat对象
"""
class AngleThreat:
    def __init__(self, Heading_max, Pitch_max, omega):
        self.Heading_max = Heading_max
        self.Pitch_max = Pitch_max
        self.omega = omega
    """
        角度威胁值计算函数
            参数：
            ----------
            Heading:double类型 
                    我方战斗机相对于敌方导弹单位的水平角度
            Pitch:double类型
                  我方导弹相对于敌方反导单位的俯仰角度
            Returns
            -----------
            角度威胁值：0 <= Ta <= 1                       
    """
    def CalTa(self, Heading, Pitch):
        Ta = m.exp(
            max(1 - self.omega * (abs(Heading) / self.Heading_max) - (1 - self.omega) * (abs(Pitch) / self.Pitch_max),
                0))
        return Ta/m.e
"""
    2、距离威胁模型
        初始化参数：
    ----------
    dist_max: 0 < double类型 
           敌方导弹的最大攻击距离
    Returns
    -----------
    DistanceThreat对象
"""
class DistanceThreat:
    def __init__(self, kd, sigma, dist_max):
        self.dist_max = dist_max
        self.kd = kd # 距离威胁模型的比例系数
        self.sigma = sigma # 避免除零误差的微小正数
    """
        距离威胁值计算函数
            参数：
            ----------
            dist:double类型 
                    我方战斗机与敌方来袭导弹之间的距离
            Returns
            -----------
            距离威胁值：0 <= Td <= 1                       
    """
    def CalTd(self, dist):
        # Td = m.exp(max(1 - (abs(dist) / self.dist_max), 0))
        # return Td/m.e
        Td = self.kd * (1 / (abs(dist) + self.sigma) - 1 / self.dist_max) ** 2 * (abs(dist) + self.sigma) ** 2
        return Td
"""
    3、速度威胁模型
        初始化参数：
    ----------
    ve: 0 < double类型 
        敌方导弹的预估速度
    v: 0 < double类型
      我方飞机的预估速度
    Returns
    -----------
    SpeedThreat对象
"""
# 3、速度威胁模型
class SpeedThreat:
    def __init__(self, ve, v):
        self.ve = ve
        self.v = v
    """
        速度威胁值计算函数
            参数：
            ----------
            无
            Returns
            -----------
            速度威胁值：0 <= Ts <= 1                       
    """
    def CalTs(self):
        Adv_speed = self.ve / self.v
        if Adv_speed <= 0.6:
            return 0.1
        if Adv_speed > 1.5:
            return 1
        else:
            return Adv_speed - 0.5
    def setV(self, ve, v):
        self.ve = ve
        self.v = v


# 4、总体受威胁态势建模
class TreatEva:
    # 没有被使用，且实现有误
    def __init__(self, at, dt, st, rola, rold, rols):
        self.AT = at
        self.DT = dt
        self.ST = st
        self.rola = rola
        self.rold = rold
        self.rols = rols

    def CalT(self):
        T = self.AT.CalTa * self.rola + self.DT.CalTd * self.rold + self.ST.CalTs * self.rols
        return T


"""
    威胁评估的超参数
"""

fi_max, theta_max = m.pi * 0.5, m.pi * 0.5
omega = 0.2
dist_max = 150000
angle_threat = AngleThreat(fi_max, theta_max, omega)
distance_threat = DistanceThreat(kd=1, sigma=1e-8, dist_max=dist_max)
speed_threat = SpeedThreat(100, 200)
# 输入Angle、distance、speed威胁评估矩阵
#           角威胁 速度威胁 距离威胁
# 角威胁
# 速度威胁
# 距离威胁
criteria = np.array([[1, 1 / 2, 1 / 8],
                     [2, 1, 1 / 6],
                     [8, 6, 1]])
a = AHP(criteria).run("calculate_mean_weights")


# 根据飞机和导弹的位置计算威胁度（传入对象）- 单个导弹版本

def CalTreat_single_missile(plane: dict, missile: dict):
    """
    计算单个飞机对单个导弹的威胁评估
    参数:
        plane: dict - 飞机信息字典，包含position、height、speed等字段
        missile: dict - 导弹信息字典，包含position、height、speed等字段
    返回:
        float - 威胁值 (0-1之间)
    """
    # 计算角度威胁
    plane_position = [plane["position"][0], plane["height"], plane["position"][1]] #北天东坐标系 北→positon[0] 天→height 东→position[1]
    missile_position = [missile["position"][0], missile["height"],missile["position"][1]]
    V_m = missile["speed"]
    V_p = plane["speed"]
    angle_Heading = ComputeHeading(plane_position, missile_position)
    angle_Pitch = ComputePitch(plane_position, missile_position)
    Treat_a = angle_threat.CalTa(angle_Heading, angle_Pitch)
    # 计算距离威胁
    dist = CalDistance(plane_position, missile_position)
    Treat_d = distance_threat.CalTd(dist)
    # 计算速度威胁
    speed_threat.setV(V_m, V_p)
    Treat_v = speed_threat.CalTs()
    # 计算加权后的威胁度
    Treat_tot = np.array([Treat_a, Treat_v, Treat_d])
    Treat = np.dot(Treat_tot, a) # 权重加权求和
    return Treat


def CalTreat_obj(plane: dict, missile: list[dict]):
    """
    计算单个飞机对多个导弹的威胁评估，返回威胁值列表，使用单个导弹评估函数
    参数:
        plane: dict - 飞机信息字典，包含position、height、speed等字段
        missile: list[dict] - 导弹信息列表，每个元素包含position、height、speed等字段
    
    返回:
        list[float] - 威胁值列表，每个值对应一个导弹的威胁评估
    """
    if not missile:  # 处理空导弹列表
        return []
    threats = []
    for single_missile in missile:
        threat = CalTreat_single_missile(plane, single_missile)
        threats.append(threat)
    return threats


# 根据飞机和导弹的位置计算威胁度

def CalTreat(plane_position, missile_position, V_p, V_m):
    # 计算角度威胁
    angle_Heading = ComputeHeading(plane_position, missile_position)
    angle_Pitch = ComputePitch(plane_position, missile_position)
    Treat_a = angle_threat.CalTa(angle_Heading, angle_Pitch)

    # 计算距离威胁
    dist = CalDistance(plane_position, missile_position)
    Treat_d = distance_threat.CalTd(dist)

    # 计算速度威胁
    speed_threat.setV(V_m, V_p)
    Treat_v = speed_threat.CalTs()

    # 计算加权后的威胁度
    Treat_tot = np.array([Treat_a, Treat_v, Treat_d])
    Treat = np.dot(Treat_tot, a)

    return Treat


def intervalEvaluation(Treat):
    # 置信区间输出威胁等级
    low = 0.1
    mid = 0.5
    EvaResult = ''
    if Treat <= low:
        EvaResult = '低危'
    elif low < Treat <= mid:
        EvaResult = '中危'
    else:
        EvaResult = '高危'
    return EvaResult


'''
根据当前位置计算自身指向目标时的偏航角
（相较于坐标轴的角度）
'''


def ComputeHeading(TargetPos, SelfPos):
    m_x = SelfPos[0]
    a_x = TargetPos[0]
    m_z = SelfPos[2]
    a_z = TargetPos[2]

    x = a_x - m_x
    z = a_z - m_z
    Heading = m.atan(abs(z) / abs(x + 10e-8))

    if (x >= 0 and z > 0):
        Heading = -Heading

    elif (x < 0 and z <= 0):
        Heading = m.pi - Heading

    elif (x < 0 and z > 0):
        Heading = Heading - m.pi

    return Heading  # 模型的xz坐标系，当x轴正方向向上↑👆的时候z轴正方向向左←👈


def ComputePitch(TargetPos, SelfPos):
    m_y = SelfPos[1]
    a_y = TargetPos[1]

    m_x = SelfPos[0]
    a_x = TargetPos[0]

    m_z = SelfPos[2]
    a_z = TargetPos[2]

    Pitch = m.atan((a_y - m_y) / m.sqrt(((a_x - m_x) ** 2) + ((a_z - m_z) ** 2) + 10e-8))

    return Pitch


def CalDistance(SelfPosition, TargetPosition):
    """
        函数功能：根据两个点的坐标计算【距离】
        输入参数：
                SelfPosition：[x, y, z]坐标
                TargetPosition: [x, y, z]坐标
        ----------
        Returns
        ----------
        距离：distance： double型
    """
    SelfPosition = np.array(SelfPosition)
    TargetPosition = np.array(TargetPosition)

    distance = abs(np.linalg.norm(SelfPosition - TargetPosition))

    return distance
