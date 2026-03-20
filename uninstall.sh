#!/bin/bash
#
# UniFi Access Gateway 卸载脚本
#

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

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

# 默认配置
INSTALL_DIR="/opt/unifi-access-gateway"
LOG_DIR="/var/log/unifi-access-gateway"
USER="uag"

echo ""
echo "=========================================="
echo "   UniFi Access Gateway 卸载程序"
echo "=========================================="
echo ""

# 确认卸载
read -p "确定要卸载 UniFi Access Gateway 吗? [y/N]: " CONFIRM
if [[ ! "$CONFIRM" =~ ^[Yy]$ ]]; then
    info "卸载已取消"
    exit 0
fi

# 检查 root 权限
if [[ $EUID -ne 0 ]]; then
    error "请使用 root 权限运行此脚本"
    exit 1
fi

# 停止服务
info "停止服务..."
systemctl stop unifi-access-gateway 2>/dev/null || warning "服务未运行"
systemctl disable unifi-access-gateway 2>/dev/null || true

# 删除服务文件
info "删除 systemd 服务..."
rm -f /etc/systemd/system/unifi-access-gateway.service
systemctl daemon-reload

# 删除安装目录
read -p "是否删除安装目录 $INSTALL_DIR? [y/N]: " DELETE_DIR
if [[ "$DELETE_DIR" =~ ^[Yy]$ ]]; then
    rm -rf "$INSTALL_DIR"
    success "安装目录已删除"
else
    info "保留安装目录"
fi

# 删除日志目录
read -p "是否删除日志目录 $LOG_DIR? [y/N]: " DELETE_LOGS
if [[ "$DELETE_LOGS" =~ ^[Yy]$ ]]; then
    rm -rf "$LOG_DIR"
    success "日志目录已删除"
else
    info "保留日志目录"
fi

# 删除用户
read -p "是否删除用户 $USER? [y/N]: " DELETE_USER
if [[ "$DELETE_USER" =~ ^[Yy]$ ]]; then
    userdel "$USER" 2>/dev/null || warning "用户不存在或删除失败"
    success "用户已删除"
else
    info "保留用户"
fi

echo ""
success "卸载完成!"
echo ""
