#!/bin/bash
#
# UniFi Access Gateway 安装脚本
# 支持离线安装，所有依赖已打包
#

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 默认配置
DEFAULT_PORT=8886
DEFAULT_INSTALL_DIR="/opt/unifi-access-gateway"
DEFAULT_LOG_DIR="/var/log/unifi-access-gateway"
DEFAULT_USER="uag"

# 获取脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 打印信息
info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 检查 root 权限
check_root() {
    if [[ $EUID -ne 0 ]]; then
        error "请使用 root 权限运行此脚本"
        exit 1
    fi
}

# 检查系统要求
check_requirements() {
    info "检查系统要求..."

    # 检查操作系统
    if [[ -f /etc/os-release ]]; then
        . /etc/os-release
        info "操作系统: $NAME $VERSION_ID"
    else
        warning "无法识别操作系统"
    fi

    # 检查 Python 版本
    if command -v python3 &> /dev/null; then
        PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
        info "Python 版本: $PYTHON_VERSION"

        # 检查版本是否 >= 3.8
        REQUIRED_VERSION="3.8"
        if [[ "$(printf '%s\n' "$REQUIRED_VERSION" "$PYTHON_VERSION" | sort -V | head -n1)" != "$REQUIRED_VERSION" ]]; then
            error "Python 版本需要 >= 3.8"
            exit 1
        fi
    else
        error "未找到 Python3，请先安装 Python3"
        exit 1
    fi

    # 检查 pip
    if ! command -v pip3 &> /dev/null; then
        warning "未找到 pip3，尝试安装..."
        apt-get update && apt-get install -y python3-pip || yum install -y python3-pip
    fi

    success "系统检查通过"
}

# 交互式配置
interactive_config() {
    info "配置 UniFi Access Gateway..."

    echo ""
    echo "=========================================="
    echo "   UniFi Access Gateway 安装配置"
    echo "=========================================="
    echo ""

    # 安装目录
    read -p "安装目录 [$DEFAULT_INSTALL_DIR]: " INSTALL_DIR
    INSTALL_DIR=${INSTALL_DIR:-$DEFAULT_INSTALL_DIR}

    # 服务端口
    read -p "服务端口 [$DEFAULT_PORT]: " PORT
    PORT=${PORT:-$DEFAULT_PORT}

    # 日志目录
    read -p "日志目录 [$DEFAULT_LOG_DIR]: " LOG_DIR
    LOG_DIR=${LOG_DIR:-$DEFAULT_LOG_DIR}

    # 运行用户
    read -p "运行用户 [$DEFAULT_USER]: " USER
    USER=${USER:-$DEFAULT_USER}

    echo ""
    echo "------------------------------------------"
    echo "UniFi Access 连接配置（可在 WebUI 中后续配置）"
    echo "------------------------------------------"
    echo ""

    # Access 主机
    read -p "Access 主机 IP (可选): " ACCESS_HOST

    # Access Token
    if [[ -n "$ACCESS_HOST" ]]; then
        read -s -p "Access API Token (可选): " ACCESS_TOKEN
        echo ""
    fi

    echo ""
    echo "=========================================="
    echo "   配置确认"
    echo "=========================================="
    echo ""
    echo "安装目录: $INSTALL_DIR"
    echo "服务端口: $PORT"
    echo "日志目录: $LOG_DIR"
    echo "运行用户: $USER"
    echo "Access 主机: ${ACCESS_HOST:-'(未配置)'}}"
    echo ""

    read -p "确认安装? [Y/n]: " CONFIRM
    if [[ ! "$CONFIRM" =~ ^[Yy]$ ]] && [[ -n "$CONFIRM" ]]; then
        info "安装已取消"
        exit 0
    fi
}

# 创建用户
create_user() {
    if ! id "$USER" &>/dev/null; then
        info "创建用户: $USER"
        useradd -r -s /bin/false -d "$INSTALL_DIR" "$USER"
    else
        info "用户 $USER 已存在"
    fi
}

# 安装依赖
install_dependencies() {
    info "安装 Python 依赖..."

    # 创建虚拟环境
    python3 -m venv "$INSTALL_DIR/venv"
    source "$INSTALL_DIR/venv/bin/activate"

    # 安装依赖包
    if [[ -d "$SCRIPT_DIR/deps/packages" ]]; then
        info "使用离线依赖包安装..."
        pip install --no-index --find-links="$SCRIPT_DIR/deps/packages" -r "$SCRIPT_DIR/requirements.txt"
    else
        info "在线安装依赖..."
        pip install -r "$SCRIPT_DIR/requirements.txt"
    fi

    success "依赖安装完成"
}

# 复制文件
copy_files() {
    info "复制程序文件..."

    # 创建目录
    mkdir -p "$INSTALL_DIR"
    mkdir -p "$INSTALL_DIR/logs"
    mkdir -p "$INSTALL_DIR/config"
    mkdir -p "$LOG_DIR"

    # 复制程序文件
    cp -r "$SCRIPT_DIR/app" "$INSTALL_DIR/"
    cp -r "$SCRIPT_DIR/webui" "$INSTALL_DIR/"
    cp "$SCRIPT_DIR/requirements.txt" "$INSTALL_DIR/"

    # 创建启动脚本
    cat > "$INSTALL_DIR/start.sh" << 'EOF'
#!/bin/bash
# UniFi Access Gateway 启动脚本

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/venv/bin/activate"

export PYTHONPATH="$SCRIPT_DIR:$PYTHONPATH"
cd "$SCRIPT_DIR"

exec python3 -m app.main
EOF

    chmod +x "$INSTALL_DIR/start.sh"

    # 创建初始配置
    cat > "$INSTALL_DIR/config/config.yaml" << EOF
server:
  host: 0.0.0.0
  port: $PORT
  debug: false

access:
  host: "${ACCESS_HOST:-}"
  port: 12445
  api_token: ""
  verify_ssl: false
  timeout: 30

feishu:
  enabled: false
  app_id: ""
  app_secret: ""
  tenant_key: ""

logging:
  level: INFO
  max_size_mb: 100
  backup_count: 10
  cleanup_days: 30

webhook:
  secret: ""

security:
  admin_username: admin
  admin_password: ""
EOF

    # 设置权限
    chown -R "$USER:$USER" "$INSTALL_DIR"
    chown -R "$USER:$USER" "$LOG_DIR"

    success "文件复制完成"
}

# 创建 systemd 服务
create_systemd_service() {
    info "创建 systemd 服务..."

    cat > /etc/systemd/system/unifi-access-gateway.service << EOF
[Unit]
Description=UniFi Access Gateway
After=network.target

[Service]
Type=simple
User=$USER
Group=$USER
WorkingDirectory=$INSTALL_DIR
Environment=PYTHONPATH=$INSTALL_DIR
Environment=UAG_CONFIG_DIR=$INSTALL_DIR/config
Environment=UAG_LOG_DIR=$LOG_DIR
ExecStart=$INSTALL_DIR/venv/bin/python3 -m app.main
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

    systemctl daemon-reload
    success "systemd 服务创建完成"
}

# 启动服务
start_service() {
    info "启动服务..."

    systemctl enable unifi-access-gateway
    systemctl start unifi-access-gateway

    # 等待服务启动
    sleep 2

    if systemctl is-active --quiet unifi-access-gateway; then
        success "服务启动成功"
    else
        error "服务启动失败，请检查日志"
        systemctl status unifi-access-gateway
        exit 1
    fi
}

# 打印安装完成信息
print_completion() {
    IP=$(hostname -I | awk '{print $1}')

    echo ""
    echo "=========================================="
    echo "   安装完成!"
    echo "=========================================="
    echo ""
    echo "服务状态:"
    systemctl status unifi-access-gateway --no-pager
    echo ""
    echo "访问地址:"
    echo "  WebUI: http://$IP:$PORT"
    echo "  API:   http://$IP:$PORT/api/v1"
    echo "  Health: http://$IP:$PORT/health"
    echo ""
    echo "管理命令:"
    echo "  查看状态: systemctl status unifi-access-gateway"
    echo "  启动服务: systemctl start unifi-access-gateway"
    echo "  停止服务: systemctl stop unifi-access-gateway"
    echo "  重启服务: systemctl restart unifi-access-gateway"
    echo "  查看日志: journalctl -u unifi-access-gateway -f"
    echo ""
    echo "配置文件:"
    echo "  $INSTALL_DIR/config/config.yaml"
    echo ""
    echo "日志文件:"
    echo "  $LOG_DIR/"
    echo ""
    echo "=========================================="
    echo ""
    echo "首次使用请访问 http://$IP:$PORT 进行初始化配置"
    echo ""
}

# 卸载函数
uninstall() {
    info "卸载 UniFi Access Gateway..."

    # 停止服务
    systemctl stop unifi-access-gateway 2>/dev/null || true
    systemctl disable unifi-access-gateway 2>/dev/null || true

    # 删除服务文件
    rm -f /etc/systemd/system/unifi-access-gateway.service
    systemctl daemon-reload

    # 删除安装目录
    read -p "是否删除安装目录? [y/N]: " DELETE_DIR
    if [[ "$DELETE_DIR" =~ ^[Yy]$ ]]; then
        rm -rf "$DEFAULT_INSTALL_DIR"
        info "安装目录已删除"
    fi

    # 删除日志目录
    read -p "是否删除日志目录? [y/N]: " DELETE_LOGS
    if [[ "$DELETE_LOGS" =~ ^[Yy]$ ]]; then
        rm -rf "$DEFAULT_LOG_DIR"
        info "日志目录已删除"
    fi

    success "卸载完成"
}

# 主函数
main() {
    # 检查是否为卸载模式
    if [[ "$1" == "--uninstall" ]] || [[ "$1" == "-u" ]]; then
        uninstall
        exit 0
    fi

    # 显示欢迎信息
    echo ""
    echo "=========================================="
    echo "   UniFi Access Gateway 安装程序"
    echo "   版本: 1.0.0"
    echo "=========================================="
    echo ""

    # 执行安装步骤
    check_root
    check_requirements
    interactive_config
    create_user
    install_dependencies
    copy_files
    create_systemd_service
    start_service
    print_completion
}

# 运行主函数
main "$@"
