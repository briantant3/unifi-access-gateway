#!/bin/bash
#
# UniFi Access Gateway 打包脚本
# 生成包含所有依赖的离线安装包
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

# 版本号
VERSION="1.0.0"
BUILD_DIR="build"
PACKAGE_NAME="unifi-access-gateway-${VERSION}"

echo ""
echo "=========================================="
echo "   UniFi Access Gateway 打包程序"
echo "   版本: $VERSION"
echo "=========================================="
echo ""

# 清理旧的构建
info "清理旧的构建..."
rm -rf "$BUILD_DIR"
mkdir -p "$BUILD_DIR/$PACKAGE_NAME"

# 复制文件
info "复制程序文件..."
cp -r app "$BUILD_DIR/$PACKAGE_NAME/"
cp -r webui "$BUILD_DIR/$PACKAGE_NAME/"
cp install.sh "$BUILD_DIR/$PACKAGE_NAME/"
cp uninstall.sh "$BUILD_DIR/$PACKAGE_NAME/"
cp requirements.txt "$BUILD_DIR/$PACKAGE_NAME/"
cp README.md "$BUILD_DIR/$PACKAGE_NAME/"

# 下载依赖
info "下载 Python 依赖包..."
mkdir -p "$BUILD_DIR/$PACKAGE_NAME/deps/packages"

# 检查 pip download 是否可用
if pip3 download --help &> /dev/null; then
    pip3 download -r requirements.txt -d "$BUILD_DIR/$PACKAGE_NAME/deps/packages" --platform manylinux2014_x86_64 --python-version 3.8 --only-binary=:all: || \
    pip3 download -r requirements.txt -d "$BUILD_DIR/$PACKAGE_NAME/deps/packages"
else
    warning "pip download 不可用，尝试使用 pip wheel"
    pip3 wheel -r requirements.txt -w "$BUILD_DIR/$PACKAGE_NAME/deps/packages" || true
fi

# 统计依赖包数量
DEPS_COUNT=$(ls -1 "$BUILD_DIR/$PACKAGE_NAME/deps/packages" 2>/dev/null | wc -l)
success "已下载 $DEPS_COUNT 个依赖包"

# 创建配置文件模板
info "创建配置文件模板..."
mkdir -p "$BUILD_DIR/$PACKAGE_NAME/config"
cat > "$BUILD_DIR/$PACKAGE_NAME/config/config.yaml.template" << 'EOF'
server:
  host: 0.0.0.0
  port: 8886
  debug: false

access:
  host: ""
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

# 创建安装说明
cat > "$BUILD_DIR/$PACKAGE_NAME/INSTALL.txt" << EOF
UniFi Access Gateway 离线安装包
版本: $VERSION

系统要求:
- Python 3.8+
- Linux 操作系统
- 1GB 内存
- 1GB 磁盘空间

安装步骤:
1. 解压安装包
   tar -xzf ${PACKAGE_NAME}.tar.gz

2. 进入目录
   cd ${PACKAGE_NAME}

3. 运行安装脚本
   sudo bash install.sh

4. 按照提示完成配置

安装完成后访问:
- WebUI: http://<服务器IP>:8886
- API: http://<服务器IP>:8886/api/v1

管理命令:
- 查看状态: systemctl status unifi-access-gateway
- 启动服务: systemctl start unifi-access-gateway
- 停止服务: systemctl stop unifi-access-gateway
- 重启服务: systemctl restart unifi-access-gateway
- 查看日志: journalctl -u unifi-access-gateway -f

卸载:
   sudo bash uninstall.sh

更多信息请查看 README.md
EOF

# 打包
info "创建压缩包..."
cd "$BUILD_DIR"
tar -czf "${PACKAGE_NAME}.tar.gz" "$PACKAGE_NAME"
cd ..

# 计算文件大小
PACKAGE_SIZE=$(du -h "$BUILD_DIR/${PACKAGE_NAME}.tar.gz" | cut -f1)

echo ""
echo "=========================================="
echo "   打包完成!"
echo "=========================================="
echo ""
echo "安装包: $BUILD_DIR/${PACKAGE_NAME}.tar.gz"
echo "大小: $PACKAGE_SIZE"
echo ""
echo "文件列表:"
ls -lh "$BUILD_DIR/${PACKAGE_NAME}.tar.gz"
echo ""
echo "安装包内容:"
tar -tzf "$BUILD_DIR/${PACKAGE_NAME}.tar.gz" | head -20
echo "..."
echo ""

success "打包完成!"
