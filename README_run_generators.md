# generators.py 串行执行脚本使用说明

## 概述

`run_generators.sh` 是一个专为在Linux环境中串行运行`generators.py`而设计的Bash脚本。该脚本具有强大的容错能力、进程管理和日志记录功能。

## 主要功能

### ✅ 核心特性
- **串行执行**: 按顺序运行多个`generators.py`实例
- **动态参数更新**: 每次执行时自动更新`dataset_path`参数
- **强大的容错机制**: 程序崩溃时不影响主流程
- **完整的子进程清理**: 自动杀死崩溃进程创建的所有子进程
- **实时输出显示**: 实时显示generators.py的输出，便于监控执行过程
- **详细日志记录**: 彩色输出和文件日志双重记录
- **优雅停止机制**: 支持信号文件控制停止

### 🔧 高级特性
- **进程组管理**: 使用`setsid`创建独立进程组
- **超时保护**: 防止单次执行时间过长
- **配置文件备份**: 自动备份和恢复原始配置
- **执行统计**: 提供详细的成功率和耗时统计
- **多层次进程清理**: SIGTERM → SIGKILL → 进程名匹配

## 安装和使用

### 前置要求
- Linux操作系统
- Python 3.x环境
- PyYAML库 (`pip install pyyaml`)
- 项目根目录下有`generators.py`和`configs/generators.yaml`

### 基本使用

```bash
# 1. 给脚本添加执行权限
chmod +x run_generators.sh

# 2. 使用默认参数运行（5次执行，间隔10秒）
./run_generators.sh

# 3. 查看帮助信息
./run_generators.sh --help
```

### 参数说明

| 参数 | 简写 | 默认值 | 说明 |
|------|------|--------|------|
| `--count` | `-c` | 5 | 总执行次数 |
| `--base-path` | `-b` | `data/experiments` | 数据保存基础路径 |
| `--interval` | `-i` | 10 | 执行间隔秒数 |
| `--timeout` | `-t` | 3600 | 单次执行超时时间(秒) |
| `--help` | `-h` | - | 显示帮助信息 |

### 使用示例

```bash
# 执行10次，每次间隔60秒
./run_generators.sh -c 10 -i 60

# 保存数据到指定目录，超时时间2小时
./run_generators.sh -b /data/my_experiment -t 7200

# 快速测试：执行3次，间隔5秒
./run_generators.sh --count 3 --interval 5

# 长时间运行：执行50次，间隔5分钟，超时4小时
./run_generators.sh -c 50 -i 300 -t 14400
```

## 文件结构

### 自动生成的文件
```
项目目录/
├── run_generators.sh          # 主脚本
├── configs/
│   ├── generators.yaml        # 配置文件（会被动态修改）
│   └── generators.yaml.backup # 自动备份的原始配置
├── logs/                      # 日志目录
│   ├── run_generators_20250723_150000.log    # 主日志
│   ├── generators_run1_20250723_150100.log   # 第1次执行日志
│   └── generators_run2_20250723_150200.log   # 第2次执行日志
└── data/experiments/          # 数据保存目录
    ├── dataset_run1_20250723_150100.pkl
    └── dataset_run2_20250723_150200.pkl
```

### 配置文件动态更新
脚本会自动更新`configs/generators.yaml`中的`dataset_path`参数：
```yaml
generator:
  dataset_path: "data/experiments/dataset_run1_20250723_150100.pkl"
  # 其他配置保持不变
```

## 进程管理机制

### 进程组管理
```bash
# 使用setsid创建新进程组
setsid timeout 3600 python3 generators.py &
```

### 多层次清理机制
1. **进程组清理**: 使用`kill -TERM -$pgid`优雅终止整个进程组
2. **强制清理**: 如有残留，使用`kill -KILL -$pgid`强制终止
3. **进程名匹配**: 清理可能遗漏的相关进程
4. **验证清理**: 确认所有进程都已成功终止

### 监控的进程类型
- `python.*generators.py` - 主进程
- `python.*arksim` - 仿真环境进程
- `python.*env.py` - 环境相关进程
- `python.*expert` - 专家系统进程

## 控制机制

### 优雅停止
```bash
# 创建停止信号文件
touch /tmp/run_generators.stop

# 脚本会在下一次循环前检测到并优雅退出
```

### 强制停止
```bash
# 发送中断信号
kill -INT $(cat /tmp/run_generators.pid)

# 或直接使用Ctrl+C
```

## 实时输出系统

### 实时显示功能
脚本运行时会实时显示`generators.py`的输出，让您能够：
- 实时监控执行进度
- 及时发现问题和错误
- 观察训练过程的详细信息
- 跟踪数据生成状态

### 输出格式
```bash
==================== Run 1 实时输出 ====================
[STDOUT] 2025-07-23 15:30:15 INFO [generators] 开始数据生成...
[STDOUT] 2025-07-23 15:30:16 INFO [expert] 初始化专家系统...
[STDERR] 2025-07-23 15:30:17 WARN [env] 环境连接延迟...
[STDOUT] 2025-07-23 15:30:18 INFO [generators] Episode 1/100 开始
==================== Run 1 输出结束 ====================
```

### 输出特性
- 🟦 **[STDOUT]** (青色): 标准输出流
- 🟦 **[STDERR]** (青色): 错误输出流  
- 📁 **双重记录**: 实时显示的同时保存到日志文件
- 🔄 **无延迟**: 使用命名管道技术确保实时性

## 日志系统

### 日志级别和颜色
- 🔵 **INFO** (蓝色): 一般信息
- 🟢 **SUCCESS** (绿色): 成功操作
- 🟡 **WARN** (黄色): 警告信息
- 🔴 **ERROR** (红色): 错误信息

### 日志内容
- 执行开始/结束时间
- 每次运行的详细状态
- 进程管理操作记录
- 错误信息和堆栈跟踪
- 最终统计信息
- generators.py的完整输出记录

## 故障排除

### 常见问题

1. **权限错误**
   ```bash
   chmod +x run_generators.sh
   ```

2. **Python环境问题**
   ```bash
   which python3
   pip3 install pyyaml
   ```

3. **配置文件问题**
   ```bash
   # 检查配置文件是否存在
   ls -la configs/generators.yaml
   ```

4. **进程残留问题**
   ```bash
   # 手动清理残留进程
   pkill -f "python.*generators.py"
   ```

### 调试模式
查看详细的执行日志：
```bash
tail -f logs/run_generators_*.log
```

## 最佳实践

### 推荐设置
```bash
# 生产环境：长时间稳定运行
./run_generators.sh -c 100 -i 120 -t 7200 -b /data/production

# 开发测试：快速验证
./run_generators.sh -c 3 -i 10 -t 600 -b /tmp/test

# 资源受限环境：减少并发和频率
./run_generators.sh -c 20 -i 300 -t 3600
```

### 监控建议
1. 定期检查日志文件大小
2. 监控数据目录磁盘空间
3. 观察系统资源使用情况
4. 设置适当的超时时间

### 注意事项
- 确保有足够的磁盘空间存储生成的数据
- 根据系统性能调整执行间隔和超时时间
- 在生产环境中建议使用绝对路径
- 定期清理旧的日志文件和数据文件

## 技术细节

### 进程树清理算法
```bash
1. 获取主进程PID
2. 查找进程组ID (PGID)
3. 列出进程组中所有进程
4. 发送SIGTERM信号
5. 等待3秒
6. 检查残留进程
7. 必要时发送SIGKILL信号
8. 按进程名模式清理遗漏进程
9. 验证清理结果
```

### 配置更新机制
使用Python脚本动态更新YAML配置文件，保持格式和注释不变。

### 错误恢复策略
- 单次执行失败不影响后续执行
- 自动清理异常退出的进程树
- 保留错误日志供后续分析
- 提供详细的失败原因

---

**版本**: v1.0  
**作者**: 自动生成脚本  
**更新时间**: 2025-07-23
