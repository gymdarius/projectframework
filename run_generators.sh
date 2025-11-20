#!/bin/bash

# =============================================================================
# generators.py 串行执行脚本
# 功能：串行运行generators.py，每次更新dataset_path参数，容错处理
# 作者：自动生成脚本
# 版本：v1.0
# =============================================================================

# 脚本配置参数
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GENERATORS_PY="$SCRIPT_DIR/generators.py"
CONFIG_FILE="$SCRIPT_DIR/configs/generators.yaml"
CONFIG_BACKUP="$SCRIPT_DIR/configs/generators.yaml.backup"
LOG_DIR="$SCRIPT_DIR/logs"
LOG_FILE="$LOG_DIR/run_generators_$(date +%Y%m%d_%H%M%S).log"
PID_FILE="/tmp/run_generators.pid"
STOP_FILE="/tmp/run_generators.stop"

# 默认参数
DEFAULT_COUNT=200
DEFAULT_BASE_PATH="data/experiments"
DEFAULT_INTERVAL=10
DEFAULT_TIMEOUT=360  # 6分钟超时

# 运行参数
RUN_COUNT=$DEFAULT_COUNT
BASE_PATH=$DEFAULT_BASE_PATH
INTERVAL=$DEFAULT_INTERVAL
TIMEOUT=$DEFAULT_TIMEOUT

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# =============================================================================
# 工具函数
# =============================================================================

# 日志函数
log() {
    local level=$1
    shift
    local message="$*"
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    local log_entry="[$timestamp] [$level] $message"
    
    echo -e "$log_entry" | tee -a "$LOG_FILE"
    
    case $level in
        "ERROR")
            echo -e "${RED}$log_entry${NC}" >&2
            ;;
        "WARN")
            echo -e "${YELLOW}$log_entry${NC}"
            ;;
        "SUCCESS")
            echo -e "${GREEN}$log_entry${NC}"
            ;;
        "INFO")
            echo -e "${BLUE}$log_entry${NC}"
            ;;
        *)
            echo -e "$log_entry"
            ;;
    esac
}

# 显示使用说明
show_usage() {
    cat << EOF
使用方法: $0 [选项]

选项:
    -c, --count COUNT        执行次数 (默认: $DEFAULT_COUNT)
    -b, --base-path PATH     数据保存基础路径 (默认: $DEFAULT_BASE_PATH)
    -i, --interval SECONDS   执行间隔秒数 (默认: $DEFAULT_INTERVAL)
    -t, --timeout SECONDS    单次执行超时时间 (默认: $DEFAULT_TIMEOUT)
    -h, --help              显示此帮助信息

示例:
    $0                                    # 使用默认参数
    $0 -c 10 -b /data/exp -i 60          # 执行10次，保存到/data/exp，间隔60秒
    $0 --count 5 --timeout 7200          # 执行5次，超时时间2小时

控制文件:
    创建文件 /tmp/run_generators.stop 可以优雅停止脚本

EOF
}

# 解析命令行参数
parse_args() {
    while [[ $# -gt 0 ]]; do
        case $1 in
            -c|--count)
                RUN_COUNT="$2"
                shift 2
                ;;
            -b|--base-path)
                BASE_PATH="$2"
                shift 2
                ;;
            -i|--interval)
                INTERVAL="$2"
                shift 2
                ;;
            -t|--timeout)
                TIMEOUT="$2"
                shift 2
                ;;
            -h|--help)
                show_usage
                exit 0
                ;;
            *)
                log "ERROR" "未知参数: $1"
                show_usage
                exit 1
                ;;
        esac
    done
}

# 环境检查
check_environment() {
    log "INFO" "开始环境检查..."
    
    # 检查Python环境
    if ! command -v python3 &> /dev/null; then
        log "ERROR" "Python3 未找到，请确保已安装Python3"
        return 1
    fi
    
    # 检查generators.py文件
    if [[ ! -f "$GENERATORS_PY" ]]; then
        log "ERROR" "generators.py 文件未找到: $GENERATORS_PY"
        return 1
    fi
    
    # 检查配置文件
    if [[ ! -f "$CONFIG_FILE" ]]; then
        log "ERROR" "配置文件未找到: $CONFIG_FILE"
        return 1
    fi
    
    # 创建日志目录
    mkdir -p "$LOG_DIR"
    
    # 创建数据目录
    mkdir -p "$BASE_PATH"
    
    log "SUCCESS" "环境检查通过"
    return 0
}

# 备份配置文件
backup_config() {
    if [[ ! -f "$CONFIG_BACKUP" ]]; then
        cp "$CONFIG_FILE" "$CONFIG_BACKUP"
        log "INFO" "已备份原始配置文件: $CONFIG_BACKUP"
    else
        log "INFO" "配置文件备份已存在: $CONFIG_BACKUP"
    fi
}

# 恢复配置文件
restore_config() {
    if [[ -f "$CONFIG_BACKUP" ]]; then
        cp "$CONFIG_BACKUP" "$CONFIG_FILE"
        log "INFO" "已恢复原始配置文件"
    fi
}



# 杀死进程树的函数
kill_process_tree() {
    local main_pid=$1
    local run_id=$2
    
    if [[ -z "$main_pid" ]]; then
        log "WARN" "Run $run_id: 主进程PID为空，跳过进程清理"
        return 1
    fi
    
    log "INFO" "Run $run_id: 开始清理进程树 (主PID: $main_pid)"
    
    # 获取进程组ID
    local pgid=$(ps -o pgid= -p $main_pid 2>/dev/null | tr -d ' ')
    
    if [[ -n "$pgid" ]]; then
        log "INFO" "Run $run_id: 发现进程组 PGID: $pgid"
        
        # 列出进程组中的所有进程
        local child_pids=$(pgrep -g $pgid 2>/dev/null)
        if [[ -n "$child_pids" ]]; then
            log "INFO" "Run $run_id: 进程组中的进程: $child_pids"
            
            # 第一步：优雅终止整个进程组
            log "INFO" "Run $run_id: 发送SIGTERM信号到进程组 $pgid"
            kill -TERM -$pgid 2>/dev/null
            
            # 等待3秒
            sleep 3
            
            # 检查是否还有残留进程
            local remaining_pids=$(pgrep -g $pgid 2>/dev/null)
            if [[ -n "$remaining_pids" ]]; then
                log "WARN" "Run $run_id: 仍有残留进程: $remaining_pids，使用SIGKILL强制终止"
                kill -KILL -$pgid 2>/dev/null
                sleep 1
            fi
        fi
    fi
    
    # 额外清理：根据进程名查找并清理可能的遗漏进程
    cleanup_by_process_name $run_id
    
    # 验证清理结果
    verify_cleanup $main_pid $run_id
}

# 根据进程名清理遗漏的进程
cleanup_by_process_name() {
    local run_id=$1
    
    log "INFO" "Run $run_id: 开始按进程名清理遗漏进程..."
    
    # 查找generators.py相关进程
    local generators_pids=$(pgrep -f "python.*generators.py" 2>/dev/null)
    if [[ -n "$generators_pids" ]]; then
        log "WARN" "Run $run_id: 发现遗漏的generators.py进程: $generators_pids"
        kill -TERM $generators_pids 2>/dev/null
        sleep 2
        kill -KILL $generators_pids 2>/dev/null
    fi
    
    # 查找可能的子进程（根据generators.py的特征）
    local related_processes=(
        "python.*arksim"
        "python.*env.py"
        "python.*expert"
    )
    
    for pattern in "${related_processes[@]}"; do
        local pids=$(pgrep -f "$pattern" 2>/dev/null)
        if [[ -n "$pids" ]]; then
            log "WARN" "Run $run_id: 发现相关进程 ($pattern): $pids"
            kill -TERM $pids 2>/dev/null
            sleep 1
            kill -KILL $pids 2>/dev/null
        fi
    done
}

# 验证清理结果
verify_cleanup() {
    local main_pid=$1
    local run_id=$2
    
    log "INFO" "Run $run_id: 验证进程清理结果..."
    
    # 检查主进程是否还存在
    if kill -0 $main_pid 2>/dev/null; then
        log "ERROR" "Run $run_id: 主进程 $main_pid 仍然存在，强制杀死"
        kill -KILL $main_pid 2>/dev/null
    fi
    
    # 检查是否还有generators.py相关进程
    local remaining_generators=$(pgrep -f "python.*generators.py" 2>/dev/null)
    if [[ -n "$remaining_generators" ]]; then
        log "ERROR" "Run $run_id: 仍有generators.py进程残留: $remaining_generators"
        return 1
    fi
    
    log "SUCCESS" "Run $run_id: 进程清理完成，无残留进程"
    return 0
}

# 实时输出处理函数
process_realtime_output() {
    local prefix=$1
    local log_file=$2
    
    while IFS= read -r line; do
        # 显示实时输出（添加前缀标识）
        echo -e "${CYAN}[$prefix]${NC} $line"
        # 同时写入日志文件
        echo "[$prefix] $line" >> "$log_file"
    done
}

# 执行generators.py
run_generators() {
    local run_id=$1
    local dataset_path=$2
    local start_time=$(date +%s)
    
    log "INFO" "开始执行 Run $run_id, 数据保存路径: $dataset_path"
    
    # 创建临时日志文件
    local run_log="$LOG_DIR/generators_run${run_id}_$(date +%Y%m%d_%H%M%S).log"
    
    log "INFO" "Run $run_id: 启动进程，实时输出如下："
    echo -e "${YELLOW}==================== Run $run_id 实时输出 ====================${NC}"
    
    # # 使用setsid创建新的进程组，使用命名管道实现实时输出
    # local fifo_out="/tmp/generators_out_${run_id}_$$"
    # local fifo_err="/tmp/generators_err_${run_id}_$$"
    
    # # 创建命名管道
    # mkfifo "$fifo_out" "$fifo_err" 2>/dev/null
    
    # # 启动输出处理进程
    # process_realtime_output "STDOUT" "$run_log" < "$fifo_out" &
    # local stdout_processor_pid=$!
    
    # process_realtime_output "STDERR" "$run_log" < "$fifo_err" &
    # local stderr_processor_pid=$!
    
    # 使用setsid创建新的进程组，并重定向输出到命名管道
    setsid timeout $TIMEOUT python3 "$GENERATORS_PY"  &
    local pid=$!
    
    log "INFO" "Run $run_id: 启动进程 PID=$pid"
    
    # 等待进程完成
    wait $pid
    local exit_code=$?
    local end_time=$(date +%s)
    local duration=$((end_time - start_time))
    
    # # 清理命名管道和处理进程
    # exec 3> "$fifo_out" 4> "$fifo_err"  # 打开管道防止阻塞
    # exec 3>&- 4>&-  # 关闭管道
    
    # # 等待输出处理进程完成
    # wait $stdout_processor_pid 2>/dev/null
    # wait $stderr_processor_pid 2>/dev/null
    
    # # 删除命名管道
    # rm -f "$fifo_out" "$fifo_err" 2>/dev/null
    
    echo -e "${YELLOW}==================== Run $run_id 输出结束 ====================${NC}"
    
    # 分析执行结果
    case $exit_code in
        0)
            log "SUCCESS" "Run $run_id 执行成功 (耗时: ${duration}秒)"
            log "INFO" "日志文件: $run_log"
            if [[ -f "$dataset_path" ]]; then
                local file_size=$(du -h "$dataset_path" | cut -f1)
                log "INFO" "生成数据文件大小: $file_size"
            fi
            return 0
            ;;
        124)
            log "ERROR" "Run $run_id 执行超时 (${TIMEOUT}秒)"
            log "WARN" "Run $run_id: 开始清理超时进程..."
            kill_process_tree $pid $run_id
            ;;
        130)
            log "WARN" "Run $run_id 被用户中断"
            kill_process_tree $pid $run_id
            ;;
        *)
            log "ERROR" "Run $run_id 执行失败 (退出码: $exit_code, 耗时: ${duration}秒)"
            log "WARN" "Run $run_id: 开始清理异常退出进程..."
            kill_process_tree $pid $run_id
            ;;
    esac
    
    # 显示错误日志的最后几行（如果没有实时显示过）
    if [[ $exit_code -ne 0 && -f "$run_log" ]]; then
        log "INFO" "完整错误日志已保存到: $run_log"
    fi
    
    return $exit_code
}

# 检查停止信号
check_stop_signal() {
    if [[ -f "$STOP_FILE" ]]; then
        log "WARN" "检测到停止信号文件: $STOP_FILE"
        rm -f "$STOP_FILE"
        return 0
    fi
    return 1
}

# 清理函数
cleanup() {
    log "INFO" "开始清理..."
    
    # 查找并清理所有generators.py相关进程
    local generators_pids=$(pgrep -f "python.*generators.py" 2>/dev/null)
    if [[ -n "$generators_pids" ]]; then
        log "WARN" "发现正在运行的generators.py进程: $generators_pids"
        for pid in $generators_pids; do
            log "INFO" "清理进程树 PID=$pid"
            kill_process_tree $pid "cleanup"
        done
    fi
    
    # 额外的全局清理
    cleanup_by_process_name "cleanup"
    
    # 恢复配置文件
    restore_config
    
    # 删除PID文件
    rm -f "$PID_FILE"
    
    log "INFO" "清理完成"
}

# 信号处理
trap_signals() {
    trap 'log "WARN" "接收到中断信号，正在清理..."; cleanup; exit 130' INT TERM
}

# 显示统计信息
show_statistics() {
    local total_runs=$1
    local successful_runs=$2
    local failed_runs=$3
    local start_time=$4
    local end_time=$5
    local total_duration=$((end_time - start_time))
    
    log "INFO" "=============== 执行统计 ==============="
    log "INFO" "总执行次数: $total_runs"
    log "SUCCESS" "成功次数: $successful_runs"
    log "ERROR" "失败次数: $failed_runs"
    log "INFO" "成功率: $(( successful_runs * 100 / total_runs ))%"
    log "INFO" "总耗时: $total_duration 秒 ($(( total_duration / 60 )) 分钟)"
    log "INFO" "平均每次耗时: $(( total_duration / total_runs )) 秒"
    log "INFO" "日志文件: $LOG_FILE"
    log "INFO" "========================================"
}

# =============================================================================
# 主函数
# =============================================================================

main() {
    # 解析命令行参数
    parse_args "$@"
    
    # 设置信号处理
    trap_signals
    
    # 记录PID
    echo $$ > "$PID_FILE"
    
    log "INFO" "================== 开始执行 =================="
    log "INFO" "执行次数: $RUN_COUNT"
    log "INFO" "数据保存路径: $BASE_PATH"
    log "INFO" "执行间隔: $INTERVAL 秒"
    log "INFO" "超时时间: $TIMEOUT 秒"
    log "INFO" "日志文件: $LOG_FILE"
    log "INFO" "PID: $$"
    log "INFO" "=============================================="
    
    # 环境检查
    if ! check_environment; then
        log "ERROR" "环境检查失败，退出"
        exit 1
    fi
    
    # 备份配置文件
    backup_config
    
    # 初始化计数器
    local successful_runs=0
    local failed_runs=0
    local start_time=$(date +%s)
    
    # 主执行循环
    for (( run=1; run<=RUN_COUNT; run++ )); do
        log "INFO" "开始第 $run/$RUN_COUNT 次执行..."
        
        # 检查停止信号
        if check_stop_signal; then
            log "WARN" "接收到停止信号，提前退出"
            break
        fi
        
        # 更新dataset_path
        local dataset_path
        dataset_path=$(update_dataset_path $run)
        if [[ $? -ne 0 ]]; then
            log "ERROR" "第 $run 次执行：更新配置失败，跳过"
            ((failed_runs++))
            continue
        fi
        
        # 执行generators.py
        if run_generators $run "$dataset_path"; then
            ((successful_runs++))
        else
            ((failed_runs++))
        fi
        
        # 等待间隔（最后一次执行不需要等待）
        if [[ $run -lt $RUN_COUNT ]]; then
            log "INFO" "等待 $INTERVAL 秒后开始下一次执行..."
            sleep $INTERVAL
        fi
    done
    
    local end_time=$(date +%s)
    
    # 显示统计信息
    show_statistics $((successful_runs + failed_runs)) $successful_runs $failed_runs $start_time $end_time
    
    # 清理
    cleanup
    
    if [[ $failed_runs -eq 0 ]]; then
        log "SUCCESS" "所有执行均成功完成！"
        exit 0
    else
        log "WARN" "存在失败的执行，请检查日志"
        exit 1
    fi
}

# =============================================================================
# 脚本入口
# =============================================================================

# 检查是否有帮助参数
if [[ "$1" == "-h" || "$1" == "--help" ]]; then
    show_usage
    exit 0
fi

# 执行主函数
main "$@"
