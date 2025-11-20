# 设置环境变量解决OpenMP库冲突
$env:KMP_DUPLICATE_LIB_OK = "TRUE"

# 显示设置的环境变量
Write-Host "已设置环境变量: KMP_DUPLICATE_LIB_OK = $env:KMP_DUPLICATE_LIB_OK"

# 启动服务器
Write-Host "正在启动集成服务器..."
python integrated_server.py
