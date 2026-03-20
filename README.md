# UniFi Access Gateway

通用 UniFi Access 门禁中间服务，为第三方 Agent 和系统提供标准化的 RESTful API 接口。

## 功能特性

- 🔐 **门禁控制** - 远程开锁、门锁规则管理、紧急模式
- 👥 **用户管理** - 用户 CRUD、凭证管理（NFC/PIN）、用户组
- 📜 **日志查询** - 门禁日志、系统日志、日志导出
- 🔔 **Webhook 接收** - 实时接收 Access 事件（门铃、开锁等）
- 🌐 **WebUI 管理** - 可视化配置和管理界面
- 📦 **离线安装** - 完整的离线安装包，无需外网依赖
- 🔧 **可配置** - 端口、日志、认证等全部可配置

## 系统要求

- Python 3.8+
- Linux (Ubuntu/Debian/CentOS)
- 1GB 内存
- 1GB 磁盘空间

## 快速安装

### 方式一：一键安装（推荐）

```bash
cd unifi-access-gateway
sudo bash install.sh
```

安装过程中会提示配置：
- 安装目录（默认: `/opt/unifi-access-gateway`）
- 服务端口（默认: `8886`）
- UniFi Access 连接信息

### 方式二：手动安装

```bash
# 1. 安装依赖
pip3 install -r requirements.txt

# 2. 配置
cp config/config.yaml.template config/config.yaml
# 编辑 config.yaml 配置 Access 连接信息

# 3. 启动
python3 -m app.main
```

## 服务管理

```bash
# 查看状态
systemctl status unifi-access-gateway

# 启动服务
systemctl start unifi-access-gateway

# 停止服务
systemctl stop unifi-access-gateway

# 重启服务
systemctl restart unifi-access-gateway

# 查看日志
journalctl -u unifi-access-gateway -f
```

## 访问地址

安装完成后，通过以下地址访问：

- **WebUI**: `http://<服务器IP>:8886`
- **API**: `http://<服务器IP>:8886/api/v1`
- **健康检查**: `http://<服务器IP>:8886/health`

## API 文档

### 门禁 API

| 方法 | 端点 | 描述 |
|------|------|------|
| GET | `/api/v1/doors` | 获取所有门禁列表 |
| GET | `/api/v1/doors/{id}` | 获取门禁详情 |
| POST | `/api/v1/doors/{id}/unlock` | 远程开锁 |
| PUT | `/api/v1/doors/{id}/lock-rule` | 设置门锁规则 |
| PUT | `/api/v1/doors/emergency` | 设置紧急状态 |

### 用户 API

| 方法 | 端点 | 描述 |
|------|------|------|
| GET | `/api/v1/users` | 获取用户列表 |
| POST | `/api/v1/users` | 创建用户 |
| PUT | `/api/v1/users/{id}` | 更新用户 |
| DELETE | `/api/v1/users/{id}` | 删除用户 |
| POST | `/api/v1/users/{id}/nfc` | 分配 NFC 卡 |
| POST | `/api/v1/users/{id}/pin` | 分配 PIN 码 |

### 日志 API

| 方法 | 端点 | 描述 |
|------|------|------|
| GET | `/api/v1/logs` | 查询日志 |
| GET | `/api/v1/logs/export` | 导出 CSV |
| GET | `/api/v1/logs/door-openings` | 门禁开启记录 |

### 系统 API

| 方法 | 端点 | 描述 |
|------|------|------|
| GET | `/health` | 健康检查 |
| GET | `/system/status` | 系统状态 |
| PUT | `/system/access-credentials` | 更新 Access 配置 |

## 配置说明

配置文件位置：`config/config.yaml`

```yaml
server:
  host: 0.0.0.0          # 监听地址
  port: 8886             # 服务端口

access:
  host: "192.168.1.100"  # Access 主机 IP
  port: 12445            # Access API 端口
  api_token: "xxx"       # API Token
  verify_ssl: false      # 是否验证 SSL

logging:
  level: INFO            # 日志级别
  max_size_mb: 100       # 单个日志文件大小
  backup_count: 10       # 保留文件数
  cleanup_days: 30       # 日志保留天数
```

## Webhook 配置

在 UniFi Access 中配置 Webhook URL：

```
http://<gateway-ip>:8886/webhooks/access
```

支持的事件：
- `access.doorbell.incoming` - 门铃响起
- `access.door.unlock` - 门禁解锁
- `access.device.dps_status` - 门状态变化
- `access.device.emergency_status` - 紧急状态变化

## 卸载

```bash
sudo bash uninstall.sh
```

或：

```bash
sudo bash install.sh --uninstall
```

## 目录结构

```
unifi-access-gateway/
├── app/                    # 主应用代码
│   ├── main.py            # Flask 入口
│   ├── config.py          # 配置管理
│   ├── logger.py          # 日志系统
│   ├── access_client.py   # Access API 客户端
│   └── routes/            # API 路由
├── webui/                 # WebUI 界面
│   ├── templates/         # HTML 模板
│   └── static/            # 静态资源
├── config/                # 配置文件
├── logs/                  # 日志目录
├── deps/packages/         # 离线依赖包
├── install.sh             # 安装脚本
├── uninstall.sh           # 卸载脚本
└── requirements.txt       # Python 依赖
```

## 开发

```bash
# 创建虚拟环境
python3 -m venv venv
source venv/bin/activate

# 安装开发依赖
pip install -r requirements.txt

# 运行开发服务器
python3 -m app.main
```

## 许可证

MIT License
