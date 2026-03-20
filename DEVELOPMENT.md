# UniFi Access Gateway 开发文档

## 项目概述

UniFi Access Gateway 是一个通用的门禁中间服务，为第三方 Agent 和系统提供标准化的 RESTful API 接口，用于管理 UniFi Access 门禁系统。

**版本**: 1.0.0  
**创建日期**: 2026-03-20  
**核心服务器**: 192.168.100.30:8886

---

## 项目结构

```
unifi-access-gateway/
├── app/                      # 核心应用代码
│   ├── __init__.py
│   ├── main.py              # Flask 主应用入口
│   ├── config.py            # 配置管理（支持加密存储）
│   ├── logger.py            # 日志系统（轮转、清理）
│   ├── access_client.py     # UniFi Access API 客户端封装
│   └── routes/              # API 路由模块
│       ├── __init__.py
│       ├── webui.py         # WebUI 页面路由
│       ├── api_doors.py     # 门禁控制 API
│       ├── api_users.py     # 用户管理 API
│       ├── api_logs.py      # 日志查询 API
│       ├── api_system.py    # 系统管理 API
│       └── webhooks.py      # Webhook 接收处理
├── webui/                   # 前端界面
│   └── templates/           # Jinja2 HTML 模板
│       ├── base.html        # 基础模板
│       ├── login.html       # 登录页面
│       ├── setup.html       # 初始设置页面
│       ├── dashboard.html   # 仪表盘
│       ├── doors.html       # 门禁管理
│       ├── users.html       # 用户管理
│       ├── logs.html        # 日志查看
│       ├── config.html      # 系统配置
│       └── docs.html        # API 文档
├── config/                  # 配置文件目录
├── logs/                    # 日志文件目录
├── systemd/                 # systemd 服务配置
├── docs/                    # 文档
├── install.sh               # 一键安装脚本
├── uninstall.sh             # 卸载脚本
├── build.sh                 # 打包脚本
├── requirements.txt         # Python 依赖
└── README.md                # 用户文档
```

---

## 开发环境搭建

### 1. 创建虚拟环境

```bash
cd unifi-access-gateway
python3 -m venv venv
source venv/bin/activate  # Linux/Mac
# 或 venv\Scripts\activate  # Windows
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 运行开发服务器

```bash
python3 -m app.main
```

服务将启动在 http://localhost:8886

---

## API 路由设计

### URL 前缀规范

所有 API 端点统一使用 `/api/v1` 前缀：

| 蓝图 | 注册前缀 | 示例端点 |
|------|----------|----------|
| api_doors_bp | `/api/v1` | `/api/v1/doors` |
| api_users_bp | `/api/v1` | `/api/v1/users` |
| api_logs_bp | `/api/v1` | `/api/v1/logs` |
| api_system_bp | `/api/v1` | `/api/v1/system/status` |
| webhooks_bp | `/webhooks` | `/webhooks/access` |
| webui_bp | 无 | `/dashboard` |

**重要**: WebUI 前端调用 API 时必须包含完整前缀 `/api/v1`，不能只写 `/system/xxx`。

---

## 已知问题与修复记录

### Issue #1: 初始密码设置后未自动跳转

**发现时间**: 2026-03-20  
**问题描述**: 用户在初始设置页面设置密码后，页面仍停留在设置页面，没有跳转到仪表盘。  
**根本原因**: `app/routes/webui.py` 中设置密码后只显示 flash 消息并重定向到登录页，没有自动登录。  
**修复方案**:

```python
# 修复前
config.set('security.admin_password', password)
config.save()
flash('初始密码已设置，请登录', 'success')
return redirect(url_for('webui.login'))

# 修复后
config.set('security.admin_password', password)
config.save()
session['logged_in'] = True  # 添加自动登录
flash('初始密码已设置，登录成功', 'success')
return redirect(url_for('webui.dashboard'))  # 直接跳转到仪表盘
```

**影响文件**: `app/routes/webui.py`

---

### Issue #2: WebUI API 调用路径错误（404 Not Found）

**发现时间**: 2026-03-20  
**问题描述**: 在 WebUI 的系统配置页面，点击"测试连接"按钮报错 "Not Found"。  
**根本原因**: WebUI 前端 JavaScript 中调用 API 时路径缺少 `/api/v1` 前缀。  

**错误路径**:
- `/system/test-access`
- `/system/access-credentials`
- `/system/config`

**正确路径**:
- `/api/v1/system/test-access`
- `/api/v1/system/access-credentials`
- `/api/v1/system/config`

**修复方案** (文件: `webui/templates/config.html`):

```javascript
// 修复前
const data = await apiRequest('/system/test-access', {...})
const data = await apiRequest('/system/access-credentials', {...})
const data = await apiRequest('/system/config', {...})

// 修复后
const data = await apiRequest('/api/v1/system/test-access', {...})
const data = await apiRequest('/api/v1/system/access-credentials', {...})
const data = await apiRequest('/api/v1/system/config', {...})
```

**影响文件**: `webui/templates/config.html`

**检查清单**:
- [x] Line 181: `/system/test-access` → `/api/v1/system/test-access`
- [x] Line 211: `/system/access-credentials` → `/api/v1/system/access-credentials`
- [x] Line 239: `/system/config` → `/api/v1/system/config`

---

### Issue #3: 退出登录后显示设置密码页面

**发现时间**: 2026-03-20  
**问题描述**: 用户点击退出登录后，跳转到了首次设置密码的页面，而不是登录页面。  
**根本原因**: 
1. `config.py` 中 `_load_credentials()` 方法解密失败时可能导致密码值为空
2. `webui.py` 中对密码是否设置的判断不够健壮

**修复方案**:

```python
# config.py - 改进凭证加载
if 'security' in encrypted:
    if 'admin_password' in encrypted['security']:
        decrypted = self._decrypt(encrypted['security']['admin_password'])
        if decrypted:  # 只有成功解密后才更新
            self._config['security']['admin_password'] = decrypted

# webui.py - 改进判断逻辑
admin_password = config.get('security.admin_password', '')
if not admin_password or admin_password == '':  # 双重检查
    # 显示设置页面
```

**影响文件**: 
- `app/config.py`
- `app/routes/webui.py`

---

### Issue #4: 日志页面模板语法错误

**发现时间**: 2026-03-20  
**问题描述**: 访问日志页面时报错，显示模板语法错误。  
**根本原因**: `logs.html` 第 51 行有额外的 `n` 字符混入了 Jinja2 模板语法。  
**修复方案**:

```html
<!-- 修复前 -->
{% endfor %n        {% else %}

<!-- 修复后 -->
{% endfor %}
        {% else %}
```

**影响文件**: `webui/templates/logs.html`

---

### Issue #5: WebUI API 路径错误（dashboard.html, doors.html, logs.html）

**发现时间**: 2026-03-20  
**问题描述**: 多个页面中的 API 调用路径使用了旧的 `/api/proxy/` 前缀。  
**修复方案**:
- `dashboard.html`: `/api/proxy/doors/${doorId}/unlock` → `/api/v1/doors/${doorId}/unlock`
- `doors.html`: `/api/proxy/doors/${doorId}/unlock` → `/api/v1/doors/${doorId}/unlock`
- `logs.html`: `/api/proxy/logs/cleanup` → `/api/v1/system/logs/cleanup`

---

## 功能更新记录

### 批量导入用户功能 (2026-03-20)

**功能描述**: 支持通过 CSV 文件批量导入用户，解决官方 WebUI 不支持中文姓名的问题。

**API 端点**:
- `POST /api/v1/import/users` - 批量导入用户
- `GET /api/v1/import/users/template` - 下载 CSV 模板

**CSV 格式**:
```
姓,名,邮箱,工号,NFC卡号,PIN码
张,三,zhangsan@example.com,10001,ABC123,123456
李,四,lisi@example.com,10002,DEF456,654321
```

**支持字段**:
- 姓（必填）
- 名（必填）
- 邮箱（可选）
- 工号（可选）
- NFC 卡号（可选，导入后自动分配）
- PIN 码（可选，导入后自动分配）

**特性**:
- 支持 UTF-8 编码，完美支持中文
- 自动跳过表头行
- 导入失败时继续处理其他行
- 详细的导入结果报告（成功/失败列表）

**影响文件**:
- `app/routes/api_import.py` (新增)
- `app/main.py` (注册蓝图)
- `webui/templates/import.html` (新增)
- `webui/templates/base.html` (添加导航)
- `webui/templates/users.html` (添加导入入口)

---

### API 文档下载功能 (2026-03-20)

**功能描述**: 提供 OpenAPI/Swagger 格式和 Markdown 格式的 API 文档下载。

**API 端点**:
- `GET /docs/openapi.json` - OpenAPI/Swagger JSON 格式
- `GET /docs/download` - Markdown 格式文档

**特性**:
- 完整的 API 端点说明
- 请求/响应示例
- 错误码定义
- 可直接导入 Postman 或 Swagger UI

**影响文件**:
- `app/routes/api_docs.py` (新增)
- `app/main.py` (注册蓝图)
- `webui/templates/docs.html` (添加下载按钮)

---

### UniFi OS 代理模式支持 (2026-03-20)

**功能描述**: 支持通过 UniFi OS 代理访问 Access API，适用于 Access 集成在 UniFi OS 控制台中的场景。

**配置选项**:
- 直接模式: `https://<host>:12445/api/v1/developer/`
- 代理模式: `https://<host>/proxy/access/api/v1/developer/`

**影响文件**:
- `app/access_client.py`
- `webui/templates/config.html`

---

## 开发流程规范

### 代码同步规范

**重要**: 所有代码修改必须遵循以下流程：

1. **本地开发** → 在本地项目目录修改代码
2. **上传到服务器** → 使用 scp 上传到服务器测试
3. **服务器验证** → 测试功能是否正常
4. **同步回本地** → 将服务器上的最终代码下载回本地
5. **更新文档** → 同步更新 DEVELOPMENT.md 和 README.md

**禁止**: 直接在服务器上修改代码而不同步回本地！

### 文件同步检查清单

部署前必须确认以下文件已同步：

- [ ] `app/main.py` - 主应用入口
- [ ] `app/config.py` - 配置管理
- [ ] `app/access_client.py` - Access 客户端
- [ ] `app/routes/*.py` - 所有路由文件
- [ ] `webui/templates/*.html` - 所有模板文件
- [ ] `DEVELOPMENT.md` - 开发文档
- [ ] `README.md` - 用户文档

### 版本控制建议

虽然当前项目未使用 Git，但建议：
1. 定期备份本地项目目录
2. 重大功能更新前创建版本快照
3. 记录每次更新的变更日志

---

## 配置管理

### 配置文件位置

- **开发环境**: `./config/config.yaml`
- **生产环境**: `/opt/unifi-access-gateway/config/config.yaml`

### 敏感信息加密

API Token、密码等敏感信息使用 Fernet 对称加密存储在 `credentials.enc` 文件中。

加密密钥基于机器标识（/etc/machine-id 或主机名）生成，确保配置文件不能跨机器直接使用。

### 配置项说明

```yaml
server:
  host: 0.0.0.0          # 监听地址
  port: 8886             # 服务端口（可配置）
  debug: false           # 调试模式

access:
  host: ""               # UniFi Access 主机 IP
  port: 12445            # Access API 端口（默认）
  api_token: ""          # API Token（加密存储）
  verify_ssl: false      # 是否验证 SSL（Access 使用自签名证书）
  timeout: 30            # 请求超时时间

logging:
  level: INFO            # 日志级别
  max_size_mb: 100       # 单个日志文件大小限制
  backup_count: 10       # 保留的日志文件数量
  cleanup_days: 30       # 日志保留天数
```

---

## 日志系统

### 日志文件

| 文件 | 说明 |
|------|------|
| `logs/app.log` | 应用日志（文本格式） |
| `logs/app.json.log` | 应用日志（JSON 格式） |
| `logs/error.log` | 错误日志（ERROR 级别以上） |
| `logs/access.log` | HTTP 访问日志 |

### 日志清理

支持自动和手动清理：
- 自动：超过 `cleanup_days` 天的日志自动删除
- 手动：通过 WebUI 或 API 触发清理

---

## 部署检查清单

### 打包前检查

- [ ] 所有 API 路径正确（包含 `/api/v1` 前缀）
- [ ] WebUI 模板中的 API 调用路径正确
- [ ] 配置文件模板已更新
- [ ] README.md 文档已更新
- [ ] 版本号已更新

### 安装包测试

- [ ] 首次安装流程测试
- [ ] 初始密码设置测试
- [ ] Access 连接配置测试
- [ ] 门禁控制功能测试
- [ ] 用户管理功能测试
- [ ] 日志查看功能测试
- [ ] 卸载流程测试

---

## 后续开发计划

### 功能增强

1. **飞书考勤对接**
   - 门禁打卡同步到飞书考勤
   - 用户组织架构同步

2. **Webhook 增强**
   - 支持企业微信通知
   - 支持飞书通知

3. **API 认证**
   - API Key 认证
   - JWT Token 认证

4. **多 Access 实例支持**
   - 同时管理多个 Access 控制器

### 优化项

1. 前端框架升级（考虑使用 Vue.js 或 React）
2. 数据库支持（SQLite/PostgreSQL）
3. 缓存层（Redis）
4. 性能监控

---

## 重要提示

### 路径规范

**必须严格遵守**: 所有 API 端点在 WebUI 中调用时必须使用完整路径 `/api/v1/xxx`，不能省略前缀。

### 加密密钥

`credentials.enc` 和 `.salt` 文件是机器绑定的，不能跨服务器复制使用。

### 日志安全

日志文件中可能包含敏感信息（如用户操作记录），请妥善保管日志文件。

---

## 联系与支持

- **项目位置**: `/Users/tanping/Documents/qoder项目目录/虾虾幕后的英雄/unifi-access-gateway`
- **核心服务器**: 192.168.100.30:8886
- **文档更新**: 每次修复 bug 后必须同步更新本文档
