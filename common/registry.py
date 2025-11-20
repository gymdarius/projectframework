# common/registry.py

import importlib
import logging
from functools import lru_cache
from typing import Any, Dict, Union

# 配置默认的 logger
logger = logging.getLogger(__name__)
# 如果主程序没有配置过 logging，在此设置一个基本的配置
if not logger.handlers:
    logging.basicConfig(
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        level=logging.INFO,
    )

"""
使用示例
假设有如下配置（config/xx.yaml）：
    policy:
      target: "sl.models.mlp.MLPPolicy"
      hidden_sizes: [64, 64]
      activation: "relu"

在 Python 中被加载成：
    cfg = {
      "policy": {
        "target": "sl.models.mlp.MLPPolicy",
        "hidden_sizes": [64, 64],
        "activation": "relu"
      }
    }

调用 build(cfg, "policy") 等价于：
from sl.models.mlp import MLPPolicy
policy = MLPPolicy(hidden_sizes=[64, 64], activation="relu")


"""
@lru_cache(maxsize=None)
def load_obj(path: str) -> Any:
    """
    根据字符串路径动态加载对象（类、函数等）。
    e.g. path = 'sl.models.mlp.MLPPolicy'
    """
    logger.debug(f"Attempting to load object from path: {path}")
    try:
        module_path, attr_name = path.rsplit('.', 1)
    except ValueError as e:
        logger.error(f"Invalid path '{path}': must be full module path plus attribute name.")
        raise

    try:
        module = importlib.import_module(module_path)
        obj = getattr(module, attr_name)
        logger.info(f"Loaded '{attr_name}' from module '{module_path}'.")
        return obj
    except ModuleNotFoundError as e:
        logger.error(f"Module '{module_path}' not found when loading '{path}'.")
        raise
    except AttributeError as e:
        logger.error(f"Attribute '{attr_name}' not found in module '{module_path}'.")
        raise

def build_from_cfg(cfg_node: Union[Dict, Any], **extra_kwargs) -> Any:
    """
    递归构建配置树中的对象，可以传入额外的参数（这些参数会覆盖配置中的同名参数）。
    """
    if not isinstance(cfg_node, dict):
        return cfg_node  # 终止递归

    if 'target' in cfg_node:
        target_path = cfg_node['target']
        cls = load_obj(target_path)

        # 收集参数，递归构建
        params = {}
        for k, v in cfg_node.items():
            if k == 'target':
                continue
            params[k] = build_from_cfg(v)  # 子节点也支持 target

        # 合并额外参数，优先级高于 config
        params.update(extra_kwargs)

        logger.info(f"Instantiating '{cls}' with params: {params!r}")
        try:
            instance = cls(**params)
            logger.info(f"Successfully instantiated '{cls.__name__}'.")
            return instance
        except Exception as e:
            logger.error(f"Error building '{cls.__name__}': {e}")
            raise
    else:
        # 对于普通 dict（不是 target 节点），递归构建其每个值
        return {k: build_from_cfg(v) for k, v in cfg_node.items()}

def build(cfg: Dict, key: str, **kwargs) -> Any:
    """
    从配置字典中读取指定 key 的节点，并递归构建对象（支持嵌套 target），可以传入额外参数。
    """
    if key not in cfg:
        logger.error(f"Key '{key}' not found in configuration.")
        raise KeyError(f"Key '{key}' not in cfg")
    cfg_node = cfg[key]
    return build_from_cfg(cfg_node, **kwargs)
