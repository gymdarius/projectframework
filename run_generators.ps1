# =============================================================================
# generators.py Enhanced Serial Execution Script (Windows PowerShell)
# Function: Enhanced serial execution with comprehensive process tree management
# Features: Memory leak prevention, process tree cleanup, resource monitoring
# Author: Optimized for robust process management
# Version: v2.0 (Enhanced)
# Compatible: Windows PowerShell / PyCharm Terminal
# =============================================================================

param(
    [int]$Count = 2,
    [int]$Interval = 10,
    [int]$Timeout = 400,
    [switch]$Help,
    [switch]$EnableMemoryMonitor
)

# =============================================================================
# Script Configuration Parameters
# =============================================================================

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$GeneratorsPy = Join-Path $ScriptDir "generators.py"
$StopFile = Join-Path $env:TEMP "run_generators.stop"

# Default parameters
$DEFAULT_COUNT = 200
$DEFAULT_INTERVAL = 10
$DEFAULT_TIMEOUT = 400

# Global variables for enhanced process management
$Global:RunningProcesses = @()
$Global:ProcessTreeMap = @{}
$Global:MemoryBaseline = $null
$Global:MaxMemoryUsage = 0

# Enhanced timeout configurations
$PROCESS_TREE_SCAN_TIMEOUT = 30    # 进程树扫描超时
$GRACEFUL_SHUTDOWN_TIMEOUT = 15    # 优雅关闭超时
$FORCE_KILL_TIMEOUT = 10          # 强制终止超时
$RESOURCE_CLEANUP_TIMEOUT = 5     # 资源清理超时

# =============================================================================
# Enhanced Utility Functions
# =============================================================================

# Enhanced output function with memory info
function Write-Message {
    param(
        [string]$Level,
        [string]$Message,
        [switch]$IncludeMemory
    )
    
    $Timestamp = Get-Date -Format "HH:mm:ss"
    $MemoryInfo = ""
    
    if ($IncludeMemory -and $EnableMemoryMonitor) {
        $CurrentMemory = Get-ProcessMemoryUsage -ProcessName "python"
        if ($CurrentMemory -gt 0) {
            $MemoryInfo = " [Memory: $([math]::Round($CurrentMemory/1MB, 1))MB]"
        }
    }
    
    switch ($Level) {
        "ERROR" {
            Write-Host "[$Timestamp] [ERROR]$MemoryInfo $Message" -ForegroundColor Red
        }
        "WARN" {
            Write-Host "[$Timestamp] [WARNING]$MemoryInfo $Message" -ForegroundColor Yellow
        }
        "SUCCESS" {
            Write-Host "[$Timestamp] [SUCCESS]$MemoryInfo $Message" -ForegroundColor Green
        }
        "INFO" {
            Write-Host "[$Timestamp] [INFO]$MemoryInfo $Message" -ForegroundColor Cyan
        }
        "DEBUG" {
            Write-Host "[$Timestamp] [DEBUG]$MemoryInfo $Message" -ForegroundColor Gray
        }
        default {
            Write-Host "[$Timestamp]$MemoryInfo $Message"
        }
    }
}

# Get process tree recursively
function Get-ProcessTree {
    param(
        [int]$ParentProcessId,
        [int]$MaxDepth = 5,
        [int]$CurrentDepth = 0
    )
    
    if ($CurrentDepth -ge $MaxDepth) {
        return @()
    }
    
    $ProcessTree = @()
    
    try {
        $ChildProcesses = Get-CimInstance Win32_Process | Where-Object { $_.ParentProcessId -eq $ParentProcessId }
        
        foreach ($childProcess in $ChildProcesses) {
            $ProcessInfo = @{
                ProcessId = $childProcess.ProcessId
                ProcessName = $childProcess.Name
                CommandLine = $childProcess.CommandLine
                ParentProcessId = $childProcess.ParentProcessId
                Depth = $CurrentDepth + 1
            }
            
            $ProcessTree += $ProcessInfo
            
            # Recursively get child processes
            $SubTree = Get-ProcessTree -ParentProcessId $childProcess.ProcessId -MaxDepth $MaxDepth -CurrentDepth ($CurrentDepth + 1)
            $ProcessTree += $SubTree
        }
    } catch {
        Write-Message "WARN" "Failed to enumerate child processes for PID $ParentProcessId`: $($_.Exception.Message)"
    }
    
    return $ProcessTree
}

# Stop process tree with enhanced error handling
function Stop-ProcessTree {
    param(
        [int]$ProcessId,
        [int]$GracefulTimeout = 15,
        [int]$ForceTimeout = 10
    )
    
    Write-Message "INFO" "开始清理进程树，根进程PID: $ProcessId"
    
    # Get the complete process tree
    $ProcessTree = Get-ProcessTree -ParentProcessId $ProcessId
    $AllProcessIds = @($ProcessId) + ($ProcessTree | ForEach-Object { $_.ProcessId })
    
    Write-Message "DEBUG" "发现进程树包含 $($AllProcessIds.Count) 个进程: $($AllProcessIds -join ', ')"
    
    # Phase 1: Graceful shutdown (bottom-up, deepest processes first)
    Write-Message "INFO" "阶段1: 尝试优雅关闭进程..."
    $ProcessesByDepth = $ProcessTree | Sort-Object Depth -Descending
    
    foreach ($processInfo in $ProcessesByDepth) {
        try {
            $process = Get-Process -Id $processInfo.ProcessId -ErrorAction SilentlyContinue
            if ($process) {
                Write-Message "DEBUG" "尝试优雅关闭进程: $($processInfo.ProcessName) (PID: $($processInfo.ProcessId))"
                $process.CloseMainWindow() | Out-Null
            }
        } catch {
            Write-Message "DEBUG" "无法优雅关闭进程 $($processInfo.ProcessId): $($_.Exception.Message)"
        }
    }
    
    # Try to close the main process gracefully
    try {
        $mainProcess = Get-Process -Id $ProcessId -ErrorAction SilentlyContinue
        if ($mainProcess) {
            Write-Message "DEBUG" "尝试优雅关闭主进程: PID $ProcessId"
            $mainProcess.CloseMainWindow() | Out-Null
        }
    } catch {
        Write-Message "DEBUG" "无法优雅关闭主进程: $($_.Exception.Message)"
    }
    
    # Wait for graceful shutdown
    Write-Message "INFO" "等待优雅关闭完成 ($GracefulTimeout 秒)..."
    Start-Sleep -Seconds $GracefulTimeout
    
    # Phase 2: Force termination
    Write-Message "INFO" "阶段2: 强制终止剩余进程..."
    $TerminatedCount = 0
    $FailedCount = 0
    
    # Force kill in reverse order (deepest first, then main process)
    $AllProcessIds | Sort-Object { if ($_ -eq $ProcessId) { 999 } else { 0 } } | ForEach-Object {
        $pid = $_
        try {
            $process = Get-Process -Id $pid -ErrorAction SilentlyContinue
            if ($process -and -not $process.HasExited) {
                Write-Message "DEBUG" "强制终止进程: $($process.ProcessName) (PID: $pid)"
                $process.Kill()
                $process.WaitForExit($ForceTimeout * 1000)
                $TerminatedCount++
            }
        } catch {
            Write-Message "WARN" "无法终止进程 PID $pid`: $($_.Exception.Message)"
            $FailedCount++
        }
    }
    
    # Phase 3: System-level cleanup for stubborn processes
    if ($FailedCount -gt 0) {
        Write-Message "WARN" "阶段3: 系统级强制清理..."
        foreach ($pid in $AllProcessIds) {
            try {
                $process = Get-Process -Id $pid -ErrorAction SilentlyContinue
                if ($process -and -not $process.HasExited) {
                    Write-Message "DEBUG" "使用 taskkill 强制终止进程: PID $pid"
                    & taskkill /PID $pid /F /T | Out-Null
                }
            } catch {
                # 忽略 taskkill 错误，这是最后的清理尝试
            }
        }
        Start-Sleep -Seconds 2
    }
    
    # Verification
    $StillRunning = @()
    foreach ($pid in $AllProcessIds) {
        $process = Get-Process -Id $pid -ErrorAction SilentlyContinue
        if ($process -and -not $process.HasExited) {
            $StillRunning += $pid
        }
    }
    
    if ($StillRunning.Count -eq 0) {
        Write-Message "SUCCESS" "进程树清理完成，已终止 $TerminatedCount 个进程"
        return $true
    } else {
        Write-Message "ERROR" "进程树清理不完整，仍有 $($StillRunning.Count) 个进程运行: $($StillRunning -join ', ')"
        return $false
    }
}

# Get memory usage of specific processes
function Get-ProcessMemoryUsage {
    param(
        [string]$ProcessName
    )
    
    try {
        $processes = Get-Process -Name $ProcessName -ErrorAction SilentlyContinue
        if ($processes) {
            $totalMemory = ($processes | Measure-Object WorkingSet -Sum).Sum
            return $totalMemory
        }
    } catch {
        # 忽略获取内存信息的错误
    }
    return 0
}

# Monitor system resources
function Show-ResourceStatus {
    param(
        [string]$Phase
    )
    
    if (-not $EnableMemoryMonitor) { return }
    
    try {
        $PythonMemory = Get-ProcessMemoryUsage -ProcessName "python"
        $PowerShellMemory = Get-ProcessMemoryUsage -ProcessName "powershell"
        
        $MemoryInfo = @()
        if ($PythonMemory -gt 0) {
            $MemoryInfo += "Python: $([math]::Round($PythonMemory/1MB, 1))MB"
        }
        if ($PowerShellMemory -gt 0) {
            $MemoryInfo += "PowerShell: $([math]::Round($PowerShellMemory/1MB, 1))MB"
        }
        
        if ($MemoryInfo.Count -gt 0) {
            Write-Message "INFO" "[$Phase] 内存使用: $($MemoryInfo -join ', ')"
            
            # Update maximum memory usage
            $CurrentTotal = $PythonMemory + $PowerShellMemory
            if ($CurrentTotal -gt $Global:MaxMemoryUsage) {
                $Global:MaxMemoryUsage = $CurrentTotal
            }
        }
    } catch {
        Write-Message "DEBUG" "无法获取资源状态: $($_.Exception.Message)"
    }
}

# Comprehensive cleanup with timeout protection
function Invoke-ComprehensiveCleanup {
    param(
        [switch]$Force
    )
    
    Write-Message "INFO" "开始全面资源清理..."
    Show-ResourceStatus -Phase "清理前"
    
    $CleanupStartTime = Get-Date
    
    try {
        # Phase 1: Clean up tracked processes
        if ($Global:RunningProcesses.Count -gt 0) {
            Write-Message "INFO" "清理 $($Global:RunningProcesses.Count) 个已跟踪进程..."
            
            foreach ($process in $Global:RunningProcesses.ToArray()) {
                if ($process -and -not $process.HasExited) {
                    try {
                        $success = Stop-ProcessTree -ProcessId $process.Id
                        if (-not $success -and $Force) {
                            Write-Message "WARN" "强制模式：使用系统命令终止进程树"
                            & taskkill /PID $process.Id /F /T | Out-Null
                        }
                    } catch {
                        Write-Message "WARN" "清理进程时出错: $($_.Exception.Message)"
                    }
                }
                
                # Dispose process object
                try {
                    $process.Dispose()
                } catch {
                    # 忽略 Dispose 错误
                }
            }
            
            $Global:RunningProcesses.Clear()
        }
        
        # Phase 2: Find and clean orphaned python processes
        Write-Message "INFO" "扫描并清理孤立的Python进程..."
        $OrphanedPythonProcesses = Get-Process -Name "python" -ErrorAction SilentlyContinue | Where-Object {
            $_.CommandLine -like "*generators.py*" -or
            $_.MainModule.ModuleName -eq "python.exe"
        }
        
        foreach ($orphanProcess in $OrphanedPythonProcesses) {
            try {
                Write-Message "DEBUG" "清理孤立Python进程: PID $($orphanProcess.Id)"
                Stop-ProcessTree -ProcessId $orphanProcess.Id
            } catch {
                Write-Message "WARN" "清理孤立进程失败: $($_.Exception.Message)"
            }
        }
        
        # Phase 3: Force garbage collection
        Write-Message "DEBUG" "强制垃圾收集..."
        [System.GC]::Collect()
        [System.GC]::WaitForPendingFinalizers()
        [System.GC]::Collect()
        
        # Phase 4: Clear global variables
        $Global:ProcessTreeMap.Clear()
        
        Show-ResourceStatus -Phase "清理后"
        
        $CleanupDuration = ((Get-Date) - $CleanupStartTime).TotalSeconds
        Write-Message "SUCCESS" "全面清理完成 (耗时: $([math]::Round($CleanupDuration, 2))秒)"
        
    } catch {
        Write-Message "ERROR" "清理过程中发生异常: $($_.Exception.Message)"
    }
}

# Show usage with enhanced options
function Show-Usage {
    Write-Host @"

Usage: .\run_generators_optimized.ps1 [parameters]

Parameters:
    -Count COUNT            Number of executions (default: $DEFAULT_COUNT)
    -Interval SECONDS       Interval between executions in seconds (default: $DEFAULT_INTERVAL)
    -Timeout SECONDS        Timeout for single execution (default: $DEFAULT_TIMEOUT)
    -EnableMemoryMonitor    Enable memory usage monitoring
    -Help                   Show this help information

Examples:
    .\run_generators_optimized.ps1                                      # Use default parameters
    .\run_generators_optimized.ps1 -Count 10 -Interval 60              # Execute 10 times with 60-second interval
    .\run_generators_optimized.ps1 -Count 5 -Timeout 7200 -EnableMemoryMonitor  # With memory monitoring

Enhanced Features:
    - Complete process tree cleanup
    - Memory leak prevention
    - Resource usage monitoring
    - Enhanced error handling
    - Orphaned process detection

Stop script:
    Press Ctrl+C to stop script execution
    Or create file: $StopFile

"@ -ForegroundColor White
}

# Environment check with enhanced validation
function Test-Environment {
    Write-Message "INFO" "开始增强环境检查..."
    
    # Check Python environment
    try {
        $pythonVersion = python --version 2>&1
        if ($LASTEXITCODE -eq 0) {
            Write-Message "INFO" "Python版本: $pythonVersion"
        } else {
            Write-Message "ERROR" "Python未找到，请确保Python已安装并添加到PATH"
            return $false
        }
    } catch {
        Write-Message "ERROR" "Python检查失败"
        return $false
    }
    
    # Check generators.py file
    if (-not (Test-Path $GeneratorsPy)) {
        Write-Message "ERROR" "generators.py文件未找到: $GeneratorsPy"
        return $false
    }
    
    # Check available memory
    try {
        $AvailableMemory = (Get-CimInstance -ClassName Win32_OperatingSystem).TotalVirtualMemorySize
        if ($AvailableMemory -lt 2GB) {
            Write-Message "WARN" "可用内存不足2GB，可能影响运行稳定性"
        } else {
            Write-Message "INFO" "可用内存: $([math]::Round($AvailableMemory/1GB, 1))GB"
        }
    } catch {
        Write-Message "WARN" "无法检查可用内存"
    }
    
    # Initialize memory baseline
    if ($EnableMemoryMonitor) {
        $Global:MemoryBaseline = Get-ProcessMemoryUsage -ProcessName "powershell"
        Write-Message "INFO" "内存监控已启用，基线内存: $([math]::Round($Global:MemoryBaseline/1MB, 1))MB"
    }
    
    Write-Message "SUCCESS" "增强环境检查通过"
    return $true
}

# Enhanced generators execution with comprehensive monitoring
function Invoke-Generators {
    param(
        [int]$RunId
    )
    
    $StartTime = Get-Date
    Write-Message "INFO" "开始执行 #${RunId}..." -IncludeMemory
    Show-ResourceStatus -Phase "执行前"
    
    $Process = $null
    
    try {
        # Enhanced process startup
        $ProcessInfo = New-Object System.Diagnostics.ProcessStartInfo
        $ProcessInfo.FileName = "python"
        $ProcessInfo.Arguments = "`"$GeneratorsPy`""
        $ProcessInfo.WorkingDirectory = $ScriptDir
        $ProcessInfo.UseShellExecute = $false
        $ProcessInfo.CreateNoWindow = $false
        
        $Process = New-Object System.Diagnostics.Process
        $Process.StartInfo = $ProcessInfo
        $Process.EnableRaisingEvents = $true
        
        # Start process
        $Process.Start() | Out-Null
        $MainPid = $Process.Id
        Write-Message "INFO" "执行 #${RunId}: 进程启动，PID=$MainPid"
        
        # Add to global process list with enhanced tracking
        $Global:RunningProcesses += $Process
        $Global:ProcessTreeMap[$MainPid] = @{
            StartTime = $StartTime
            RunId = $RunId
            Process = $Process
        }
        
        # Enhanced timeout control with process tree monitoring
        $TimeoutMs = $Timeout * 1000
        $ProcessCompleted = $false
        $MonitoringInterval = 5000  # 5 seconds
        $ElapsedTime = 0
        
        while ($ElapsedTime -lt $TimeoutMs -and -not $Process.HasExited) {
            $WaitTime = [Math]::Min($MonitoringInterval, $TimeoutMs - $ElapsedTime)
            $ProcessCompleted = $Process.WaitForExit($WaitTime)
            
            if ($ProcessCompleted) {
                break
            }
            
            $ElapsedTime += $WaitTime
            
            # Monitor memory during execution
            if ($EnableMemoryMonitor -and ($ElapsedTime % 10000 -eq 0)) {  # Every 10 seconds
                Show-ResourceStatus -Phase "运行中"
            }
            
            # Check for stop signal
            if (Test-StopSignal) {
                Write-Message "WARN" "检测到停止信号，终止当前执行"
                break
            }
        }
        
        $EndTime = Get-Date
        $Duration = ($EndTime - $StartTime).TotalSeconds
        
        if ($ProcessCompleted -and -not $Process.HasExited) {
            $Process.WaitForExit(1000)  # Wait up to 1 second for final exit
        }
        
        if ($Process.HasExited) {
            $ExitCode = $Process.ExitCode
            
            if ($ExitCode -eq 0) {
                Write-Message "SUCCESS" "执行 #${RunId} 成功 (耗时: $([math]::Round($Duration, 2))秒)" -IncludeMemory
                return $true
            } else {
                Write-Message "ERROR" "执行 #${RunId} 失败 (退出码: $ExitCode, 耗时: $([math]::Round($Duration, 2))秒)"
                return $false
            }
        } else {
            Write-Message "ERROR" "执行 #${RunId} 超时 ($Timeout 秒, 实际耗时: $([math]::Round($Duration, 2))秒)"
            
            # Enhanced process tree termination for timeout
            Write-Message "WARN" "执行 #${RunId}: 开始强制终止超时进程树 PID=$MainPid"
            $TerminationSuccess = Stop-ProcessTree -ProcessId $MainPid
            
            if ($TerminationSuccess) {
                Write-Message "INFO" "执行 #${RunId}: 进程树终止成功"
            } else {
                Write-Message "ERROR" "执行 #${RunId}: 进程树终止失败，可能存在僵尸进程"
            }
            
            return $false
        }
        
    } catch {
        $EndTime = Get-Date
        $Duration = ($EndTime - $StartTime).TotalSeconds
        Write-Message "ERROR" "执行 #${RunId} 异常: $($_.Exception.Message) (耗时: $([math]::Round($Duration, 2))秒)"
        return $false
    } finally {
        # Enhanced cleanup for this execution
        if ($Process) {
            # Remove from tracking
            if ($Global:ProcessTreeMap.ContainsKey($Process.Id)) {
                $Global:ProcessTreeMap.Remove($Process.Id)
            }
            
            $Global:RunningProcesses = $Global:RunningProcesses | Where-Object { $_.Id -ne $Process.Id }
            
            # Ensure complete cleanup
            if (-not $Process.HasExited) {
                try {
                    Write-Message "DEBUG" "最终清理: 强制终止进程 PID=$($Process.Id)"
                    Stop-ProcessTree -ProcessId $Process.Id
                } catch {
                    Write-Message "WARN" "最终清理失败: $($_.Exception.Message)"
                }
            }
            
            # Dispose process object
            try {
                $Process.Dispose()
            } catch {
                # Ignore disposal errors
            }
        }
        
        Show-ResourceStatus -Phase "执行后"
    }
}

# Check stop signal
function Test-StopSignal {
    if (Test-Path $StopFile) {
        Write-Message "WARN" "检测到停止信号文件，准备停止..."
        Remove-Item $StopFile -Force -ErrorAction SilentlyContinue
        return $true
    }
    return $false
}

# Enhanced statistics with memory info
function Show-Statistics {
    param(
        [int]$TotalRuns,
        [int]$SuccessfulRuns,
        [int]$FailedRuns,
        [datetime]$StartTime,
        [datetime]$EndTime
    )
    
    $TotalDuration = ($EndTime - $StartTime).TotalSeconds
    $SuccessRate = if ($TotalRuns -gt 0) { [math]::Round(($SuccessfulRuns * 100.0 / $TotalRuns), 1) } else { 0 }
    
    Write-Host ""
    Write-Host "=============== 执行统计信息 ===============" -ForegroundColor Cyan
    Write-Host "总执行次数: $TotalRuns" -ForegroundColor White
    Write-Host "成功运行: $SuccessfulRuns" -ForegroundColor Green
    Write-Host "失败运行: $FailedRuns" -ForegroundColor Red
    Write-Host "成功率: $SuccessRate%" -ForegroundColor White
    Write-Host "总耗时: $([math]::Round($TotalDuration, 1)) 秒" -ForegroundColor White
    if ($TotalRuns -gt 0) {
        Write-Host "平均单次耗时: $([math]::Round($TotalDuration / $TotalRuns, 1)) 秒" -ForegroundColor White
    }
    
    if ($EnableMemoryMonitor -and $Global:MaxMemoryUsage -gt 0) {
        Write-Host "峰值内存使用: $([math]::Round($Global:MaxMemoryUsage/1MB, 1))MB" -ForegroundColor Yellow
        if ($Global:MemoryBaseline -gt 0) {
            $MemoryIncrease = $Global:MaxMemoryUsage - $Global:MemoryBaseline
            Write-Host "内存增量: $([math]::Round($MemoryIncrease/1MB, 1))MB" -ForegroundColor Yellow
        }
    }
    
    Write-Host "==========================================" -ForegroundColor Cyan
    Write-Host ""
}

# =============================================================================
# Main Function with Enhanced Error Handling
# =============================================================================

function Main {
    # Show help information
    if ($Help) {
        Show-Usage
        return 0
    }
    
    Write-Host ""
    Write-Host "================== 开始增强执行 ================== " -ForegroundColor Cyan
    Write-Host "执行次数: $Count" -ForegroundColor White
    Write-Host "执行间隔: $Interval 秒" -ForegroundColor White
    Write-Host "超时时间: $Timeout 秒" -ForegroundColor White
    Write-Host "内存监控: $(if ($EnableMemoryMonitor) { '启用' } else { '禁用' })" -ForegroundColor White
    Write-Host "====================================================== " -ForegroundColor Cyan
    Write-Host ""
    
    # Environment check
    if (-not (Test-Environment)) {
        Write-Message "ERROR" "环境检查失败，退出执行"
        return 1
    }
    
    # Initialize counters
    $SuccessfulRuns = 0
    $FailedRuns = 0
    $StartTime = Get-Date
    
    try {
        # Main execution loop with enhanced monitoring
        for ($run = 1; $run -le $Count; $run++) {            
            # Check stop signal
            if (Test-StopSignal) {
                Write-Message "WARN" "接收到停止信号，提前退出"
                break
            }
            
            # Pre-execution cleanup check
            if ($run -gt 1) {
                Show-ResourceStatus -Phase "循环间隙"
                
                # Periodic comprehensive cleanup every 10 runs
                if ($run % 10 -eq 0) {
                    Write-Message "INFO" "第 $run 次执行前进行定期清理..."
                    Invoke-ComprehensiveCleanup
                }
            }
            
            # Execute generators.py
            if (Invoke-Generators -RunId $run) {
                $SuccessfulRuns++
            } else {
                $FailedRuns++
                
                # After failed execution, perform cleanup
                Write-Message "INFO" "执行失败后进行清理..."
                Invoke-ComprehensiveCleanup -Force
            }
            
            # Wait interval (no need to wait after last execution)
            if ($run -lt $Count) {
                Write-Message "INFO" "等待 $Interval 秒后继续下一次执行..."
                Start-Sleep -Seconds $Interval
            }
        }
    } catch {
        Write-Message "ERROR" "执行过程中发生异常: $($_.Exception.Message)"
        Write-Message "ERROR" "堆栈跟踪: $($_.ScriptStackTrace)"
        $FailedRuns++
    } finally {
        # Final comprehensive cleanup
        Write-Message "INFO" "执行完成，进行最终全面清理..."
        Invoke-ComprehensiveCleanup -Force
    }
    
    $EndTime = Get-Date
    $TotalRuns = $SuccessfulRuns + $FailedRuns
    
    # Show enhanced statistics
    Show-Statistics -TotalRuns $TotalRuns -SuccessfulRuns $SuccessfulRuns -FailedRuns $FailedRuns -StartTime $StartTime -EndTime $EndTime
    
    # Return appropriate exit code
    if ($FailedRuns -eq 0) {
        Write-Message "SUCCESS" "所有执行均成功完成！"
        return 0
    } else {
        Write-Message "WARN" "部分执行失败，但已完成清理"
        return 1
    }
}

# =============================================================================
# Script Entry Point with Enhanced Signal Handling
# =============================================================================

# Enhanced Ctrl+C handling
$Global:CleanupExecuted = $false

function Invoke-SignalCleanup {
    if (-not $Global:CleanupExecuted) {
        $Global:CleanupExecuted = $true
        Write-Message "WARN" "接收到中断信号，执行强制清理..."
        Invoke-ComprehensiveCleanup -Force
    }
}

# Register enhanced cleanup handlers
$null = Register-EngineEvent -SourceIdentifier PowerShell.Exiting -Action {
    Invoke-SignalCleanup
}

# # Handle Ctrl+C gracefully
# [Console]::TreatControlCAsInput = $false
# $null = Register-ObjectEvent -InputObject $Host.UI.RawUI -EventName "KeyPress" -Action {
#     if ($Event.SourceEventArgs.VirtualKeyCode -eq 67 -and $Event.SourceEventArgs.ControlKeyState -band [System.ConsoleModifiers]::Control) {
#         Invoke-SignalCleanup
#     }
# }

# Execute main function with comprehensive error handling
try {
    $exitCode = Main
    exit $exitCode
} catch {
    Write-Message "ERROR" "脚本执行发生严重异常: $($_.Exception.Message)"
    Write-Message "ERROR" "详细错误: $($_.Exception.ToString())"
    Invoke-SignalCleanup
    exit 1
} finally {
    # Ensure final cleanup
    if (-not $Global:CleanupExecuted) {
        Invoke-SignalCleanup
    }
}
