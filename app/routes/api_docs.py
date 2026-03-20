"""
API 文档生成和下载
"""

import json
from flask import Blueprint, jsonify, Response

api_docs_bp = Blueprint('api_docs', __name__)


@api_docs_bp.route('/docs/openapi.json', methods=['GET'])
def get_openapi_json():
    """获取 OpenAPI/Swagger 格式的 API 文档"""
    openapi_spec = {
        "openapi": "3.0.0",
        "info": {
            "title": "UniFi Access Gateway API",
            "description": "通用 UniFi Access 门禁中间服务 API",
            "version": "1.0.0",
            "contact": {
                "name": "API Support"
            }
        },
        "servers": [
            {
                "url": "/api/v1",
                "description": "Gateway API Server"
            }
        ],
        "paths": {
            "/health": {
                "get": {
                    "summary": "健康检查",
                    "tags": ["System"],
                    "responses": {
                        "200": {
                            "description": "服务健康",
                            "content": {
                                "application/json": {
                                    "example": {
                                        "status": "healthy",
                                        "timestamp": "2024-01-01T00:00:00",
                                        "version": "1.0.0"
                                    }
                                }
                            }
                        }
                    }
                }
            },
            "/doors": {
                "get": {
                    "summary": "获取门禁列表",
                    "tags": ["Doors"],
                    "responses": {
                        "200": {
                            "description": "门禁列表",
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "properties": {
                                            "doors": {"type": "array"},
                                            "count": {"type": "integer"}
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            },
            "/doors/{id}/unlock": {
                "post": {
                    "summary": "远程开锁",
                    "tags": ["Doors"],
                    "parameters": [
                        {
                            "name": "id",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "string"}
                        }
                    ],
                    "requestBody": {
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "actor_id": {"type": "string"},
                                        "actor_name": {"type": "string"},
                                        "extra": {"type": "object"}
                                    }
                                }
                            }
                        }
                    },
                    "responses": {
                        "200": {"description": "开锁成功"}
                    }
                }
            },
            "/users": {
                "get": {
                    "summary": "获取用户列表",
                    "tags": ["Users"],
                    "responses": {
                        "200": {"description": "用户列表"}
                    }
                },
                "post": {
                    "summary": "创建用户",
                    "tags": ["Users"],
                    "requestBody": {
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "required": ["first_name", "last_name"],
                                    "properties": {
                                        "first_name": {"type": "string"},
                                        "last_name": {"type": "string"},
                                        "email": {"type": "string"},
                                        "employee_number": {"type": "string"}
                                    }
                                }
                            }
                        }
                    },
                    "responses": {
                        "201": {"description": "创建成功"}
                    }
                }
            },
            "/users/{id}": {
                "get": {
                    "summary": "获取用户详情",
                    "tags": ["Users"],
                    "parameters": [
                        {
                            "name": "id",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "string"}
                        }
                    ],
                    "responses": {
                        "200": {"description": "用户详情"}
                    }
                },
                "put": {
                    "summary": "更新用户",
                    "tags": ["Users"],
                    "parameters": [
                        {
                            "name": "id",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "string"}
                        }
                    ],
                    "responses": {
                        "200": {"description": "更新成功"}
                    }
                },
                "delete": {
                    "summary": "删除用户",
                    "tags": ["Users"],
                    "parameters": [
                        {
                            "name": "id",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "string"}
                        }
                    ],
                    "responses": {
                        "200": {"description": "删除成功"}
                    }
                }
            },
            "/logs": {
                "get": {
                    "summary": "查询日志",
                    "tags": ["Logs"],
                    "parameters": [
                        {
                            "name": "topic",
                            "in": "query",
                            "schema": {"type": "string", "default": "all"}
                        },
                        {
                            "name": "since",
                            "in": "query",
                            "schema": {"type": "integer"}
                        },
                        {
                            "name": "until",
                            "in": "query",
                            "schema": {"type": "integer"}
                        }
                    ],
                    "responses": {
                        "200": {"description": "日志列表"}
                    }
                }
            },
            "/import/users": {
                "post": {
                    "summary": "批量导入用户",
                    "tags": ["Import"],
                    "requestBody": {
                        "content": {
                            "multipart/form-data": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "file": {"type": "string", "format": "binary"},
                                        "skip_first_row": {"type": "boolean", "default": True}
                                    }
                                }
                            }
                        }
                    },
                    "responses": {
                        "200": {"description": "导入结果"}
                    }
                }
            },
            "/system/status": {
                "get": {
                    "summary": "系统状态",
                    "tags": ["System"],
                    "responses": {
                        "200": {"description": "系统状态信息"}
                    }
                }
            }
        }
    }

    return jsonify(openapi_spec)


@api_docs_bp.route('/docs/download', methods=['GET'])
def download_api_docs():
    """下载 API 文档 (Markdown 格式)"""
    docs_content = """# UniFi Access Gateway API 文档

## 基础信息

- **Base URL**: `http://<host>:<port>/api/v1`
- **协议**: HTTP/HTTPS
- **认证**: 当前版本无需额外认证

## 健康检查

### GET /health

服务健康检查。

**响应示例**:
```json
{
    "status": "healthy",
    "timestamp": "2024-01-01T00:00:00",
    "version": "1.0.0",
    "access": {
        "connected": true
    }
}
```

## 门禁 API

### GET /api/v1/doors

获取所有门禁列表。

**响应示例**:
```json
{
    "doors": [
        {
            "id": "door_xxx",
            "name": "前门",
            "door_position_status": "closed",
            "door_lock_relay_status": "lock"
        }
    ],
    "count": 1
}
```

### POST /api/v1/doors/{id}/unlock

远程开锁。

**请求体**:
```json
{
    "actor_id": "user_xxx",
    "actor_name": "管理员",
    "extra": {"reason": "访客来访"}
}
```

### PUT /api/v1/doors/{id}/lock-rule

设置门锁规则。

**请求体**:
```json
{
    "type": "custom",
    "interval": 300
}
```

**type 可选值**:
- `keep_lock`: 保持锁定
- `keep_unlock`: 保持解锁
- `custom`: 自定义时长
- `reset`: 重置为初始状态
- `lock_now`: 立即锁定

### PUT /api/v1/doors/emergency

设置紧急状态。

**请求体**:
```json
{
    "lockdown": false,
    "evacuation": false
}
```

## 用户 API

### GET /api/v1/users

获取用户列表。

**查询参数**:
- `expand`: 扩展字段，如 `access_policy`

### POST /api/v1/users

创建用户。

**请求体**:
```json
{
    "first_name": "三",
    "last_name": "张",
    "email": "zhangsan@example.com",
    "employee_number": "10001"
}
```

### PUT /api/v1/users/{id}

更新用户信息。

### DELETE /api/v1/users/{id}

删除用户。

### POST /api/v1/users/{id}/nfc

分配 NFC 卡。

**请求体**:
```json
{
    "card_id": "nfc_card_xxx"
}
```

### POST /api/v1/users/{id}/pin

分配 PIN 码。

**请求体**:
```json
{
    "pin_code": "123456"
}
```

## 批量导入 API

### POST /api/v1/import/users

批量导入用户（支持 CSV 文件）。

**Content-Type**: `multipart/form-data`

**参数**:
- `file`: CSV 文件（UTF-8 编码）
- `skip_first_row`: 是否跳过首行（默认 true）

**CSV 格式**:
```
姓,名,邮箱,工号,NFC卡号,PIN码
张,三,zhangsan@example.com,10001,ABC123,123456
李,四,lisi@example.com,10002,DEF456,654321
```

### GET /api/v1/import/users/template

下载 CSV 导入模板。

## 日志 API

### GET /api/v1/logs

查询系统日志。

**查询参数**:
- `topic`: 日志主题 (all, door_openings, critical, admin_activity, visitor)
- `since`: 开始时间戳
- `until`: 结束时间戳
- `page`: 页码
- `per_page`: 每页数量

### GET /api/v1/logs/export

导出日志为 CSV 文件。

## 系统 API

### GET /api/v1/system/status

获取系统状态。

### PUT /api/v1/system/access-credentials

更新 Access 连接配置。

**请求体**:
```json
{
    "host": "192.168.1.100",
    "api_token": "your_token",
    "port": 12445,
    "verify_ssl": false,
    "use_proxy": false
}
```

### POST /api/v1/system/test-access

测试 Access 连接。

### GET /api/v1/system/config

获取系统配置。

### PUT /api/v1/system/config

更新系统配置。

## Webhook

### POST /webhooks/access

接收 UniFi Access Webhook 事件。

**支持的事件**:
- `access.doorbell.incoming`: 门铃响起
- `access.door.unlock`: 门禁解锁
- `access.device.dps_status`: 门状态变化

## 错误响应

**HTTP 状态码**:
- `200`: 请求成功
- `400`: 请求参数错误
- `401`: 未授权
- `404`: 资源不存在
- `500`: 服务器内部错误
- `503`: 服务未配置

**错误响应格式**:
```json
{
    "error": "错误描述",
    "code": "ERROR_CODE"
}
```
"""

    return Response(
        docs_content,
        mimetype='text/markdown',
        headers={
            'Content-Disposition': 'attachment; filename=API_DOCUMENTATION.md'
        }
    )
