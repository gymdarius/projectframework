# -*- coding: utf-8 -*-
"""数据适配器模块。

该模块提供将任意外部输入的原始数据字典规范化为 UI 可直接消费的统一数据结构的适配器。

统一数据结构（期望键）：
  - enemy_info: list[dict]    敌方目标信息列表
  - ally_info: list[dict]     友方目标信息列表
  - self_info: dict           自身信息（经纬高/速度/方向）
  - string_1: str             实时告警/提示信息（或 missle 的回退）
  - string_2: str             通信/动作状态（或 act_explain 的回退）
  - memory_usage: int         内存占用（0-100）
  - cpu_usage: int            CPU 占用（0-100）

注意：
- 适配器只负责“字段名”和“类型”的归一化，不对业务含义进行推断；
- UI 端依赖上述键进行展示，若业务扩展，可在统一结构上附加自定义键。
"""

from typing import Dict, Any


class BaseAdapter:
    """数据适配器基类。

    职责：
    - 将外部传入的原始数据 `raw` 适配/规范化为 UI 内部统一字典结构。
    - 子类应覆盖 `adapt` 方法，实现具体的字段映射与类型兜底。
    """

    def adapt(self, raw: Dict[str, Any]) -> Dict[str, Any]:  # pragma: no cover - 基类占位
        """将原始数据 `raw` 适配为统一结构。

        参数：
            raw: 任意来源的数据字典（可能字段名/类型不规范）。

        返回：
            具有统一键集的字典，键见模块顶层说明。
        """
        raise NotImplementedError


class DefaultAdapter(BaseAdapter):
    """默认适配器。

    场景：
    - 外部字段名已基本与统一结构一致，仅需做类型转换与缺省兜底；
    - 当没有更具体的映射规则时，可作为通用兜底方案使用。
    """

    def adapt(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        """最小代价地将 `raw` 归一化到统一结构。

        - 对缺失键使用合理默认值，避免 UI 崩溃；
        - 对常用数值做 `int` 转换，保证范围语义由上层校验；
        - 任意异常时返回最小可用结构。
        - 注意：CPU和内存使用率现在由硬件监控模块提供，不再从TCP接收。
        """
        try:
            return {
                "enemy_info": raw.get("enemy_info", []) or [],
                "ally_info": raw.get("ally_info", []) or [],
                "self_info": raw.get("self_info", {}) or {},
                # 字符串统一转 str，避免 None 进入 QLabel
                "string_1": str(raw.get("missile", raw.get("string_1", ""))),
                "string_2": str(raw.get("act_explain", raw.get("string_2", ""))),
                # CPU和内存使用率现在由硬件监控模块提供，不再从TCP接收
            }
        except Exception:
            # 任意异常时返回最小可用结构，避免 UI 崩溃
            return {
                "enemy_info": [],
                "ally_info": [],
                "self_info": {},
                "string_1": "",
                "string_2": "",
                # CPU和内存使用率现在由硬件监控模块提供，不再从TCP接收
            }


class MappingAdapter(BaseAdapter):
    """基于字段名映射的适配器。

    用法示例：
        mapping = {"enemy_info": "enemies", "ally_info": "friends"}
        adapter = MappingAdapter(mapping)
        data = adapter.adapt(raw)

    说明：
    - 先使用 `DefaultAdapter` 做一次宽松适配；
    - 再按 `mapping` 覆盖目标键，支持快速对接不同字段命名的上游；
    - 对关键字符串与数值字段做类型兜底。
    """

    def __init__(self, mapping: Dict[str, str]):
        """构造函数。

        参数：
            mapping: 目标键 -> 源键 的映射关系。
        """
        self._mapping = mapping or {}
        self._default = DefaultAdapter()

    def adapt(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        # 先用默认适配到统一结构
        data = self._default.adapt(raw)
        # 然后按映射覆盖：仅当源键存在于 raw 时才覆盖
        for target_key, src_key in self._mapping.items():
            if src_key in raw:
                data[target_key] = raw.get(src_key)
        # 基础类型兜底：确保用于 UI 展示的字段为期望类型
        data["string_1"] = str(data.get("string_1", ""))
        data["string_2"] = str(data.get("string_2", ""))
        # CPU和内存使用率现在由硬件监控模块提供，不再从TCP接收
        return data


