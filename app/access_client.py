"""
UniFi Access API 客户端
封装所有 Access API 调用
"""

import json
import time
import requests
from urllib.parse import urljoin
from typing import Optional, Dict, List, Any


class UniFiAccessError(Exception):
    """UniFi Access API 错误"""

    def __init__(self, message, code=None, response=None):
        super().__init__(message)
        self.code = code
        self.response = response


class UniFiAccessClient:
    """UniFi Access API 客户端"""

    # 错误代码映射
    ERROR_CODES = {
        'CODE_PARAMS_INVALID': '参数无效',
        'CODE_SYSTEM_ERROR': '服务器错误',
        'CODE_RESOURCE_NOT_FOUND': '资源未找到',
        'CODE_OPERATION_FORBIDDEN': '操作不允许',
        'CODE_AUTH_FAILED': '认证失败',
        'CODE_ACCESS_TOKEN_INVALID': 'Access Token 无效',
        'CODE_UNAUTHORIZED': '未授权',
        'CODE_USER_ACCOUNT_NOT_EXIST': '用户账户不存在',
        'CODE_CREDS_NFC_HAS_BIND_USER': 'NFC 卡已绑定其他用户',
        'CODE_DEVICE_DEVICE_OFFLINE': '设备离线',
        'CODE_DEVICE_API_NOT_SUPPORTED': 'API 不支持此设备',
    }

    def __init__(self, host: str, api_token: str, port: int = 12445,
                 verify_ssl: bool = False, timeout: int = 30,
                 use_proxy: bool = False):
        """
        初始化客户端

        Args:
            host: Access 主机 IP
            api_token: API Token
            port: API 端口，默认 12445
            verify_ssl: 是否验证 SSL 证书
            timeout: 请求超时时间
            use_proxy: 是否使用 UniFi OS 代理模式（使用 443 端口和 /proxy/access 路径）
        """
        self.host = host
        self.port = port
        self.api_token = api_token
        self.verify_ssl = verify_ssl
        self.timeout = timeout
        self.use_proxy = use_proxy

        if use_proxy:
            # UniFi OS 代理模式
            self.base_url = f"https://{host}/proxy/access/api/v1/developer"
        else:
            # 直接 Access API 模式
            self.base_url = f"https://{host}:{port}/api/v1/developer"

        self.session = requests.Session()
        self.session.headers.update({
            'Authorization': f'Bearer {api_token}',
            'Content-Type': 'application/json',
        })
        self.session.verify = verify_ssl

    def _request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        """
        发送 HTTP 请求

        Args:
            method: HTTP 方法
            endpoint: API 端点（不含基础 URL）
            **kwargs: 请求参数

        Returns:
            API 响应数据

        Raises:
            UniFiAccessError: API 错误
        """
        url = urljoin(self.base_url + '/', endpoint.lstrip('/'))

        try:
            response = self.session.request(
                method=method,
                url=url,
                timeout=self.timeout,
                **kwargs
            )

            # 处理 HTTP 错误
            if response.status_code == 401:
                raise UniFiAccessError('API Token 无效或已过期', 'UNAUTHORIZED')
            elif response.status_code == 403:
                raise UniFiAccessError('权限不足', 'FORBIDDEN')
            elif response.status_code == 429:
                raise UniFiAccessError('请求过于频繁', 'RATE_LIMITED')
            elif response.status_code >= 500:
                raise UniFiAccessError('Access 服务器错误', 'SERVER_ERROR')

            response.raise_for_status()

            # 解析响应
            data = response.json()

            # 检查业务错误
            if data.get('code') != 'SUCCESS':
                error_code = data.get('code', 'UNKNOWN')
                error_msg = self.ERROR_CODES.get(error_code, data.get('msg', '未知错误'))
                raise UniFiAccessError(error_msg, error_code, data)

            return data.get('data', {})

        except requests.exceptions.SSLError as e:
            raise UniFiAccessError(f'SSL 证书验证失败: {e}', 'SSL_ERROR')
        except requests.exceptions.ConnectionError as e:
            raise UniFiAccessError(f'无法连接到 Access 服务器: {e}', 'CONNECTION_ERROR')
        except requests.exceptions.Timeout:
            raise UniFiAccessError('请求超时', 'TIMEOUT')
        except json.JSONDecodeError:
            raise UniFiAccessError('响应解析失败', 'PARSE_ERROR')

    def health_check(self) -> Dict[str, Any]:
        """健康检查"""
        try:
            # 尝试获取门列表作为健康检查
            doors = self.get_doors()
            return {'status': 'healthy', 'connected': True, 'doors_count': len(doors)}
        except UniFiAccessError as e:
            return {'status': 'unhealthy', 'connected': False, 'error': str(e), 'code': e.code}
        except Exception as e:
            return {'status': 'unhealthy', 'connected': False, 'error': str(e), 'code': 'UNKNOWN_ERROR'}

    # ==================== 门禁控制 ====================

    def get_doors(self) -> List[Dict[str, Any]]:
        """获取所有门列表"""
        return self._request('GET', '/doors')

    def get_door(self, door_id: str) -> Dict[str, Any]:
        """获取单个门详情"""
        return self._request('GET', f'/doors/{door_id}')

    def unlock_door(self, door_id: str, actor_id: str = None,
                    actor_name: str = None, extra: dict = None) -> Dict[str, Any]:
        """
        远程开锁

        Args:
            door_id: 门 ID
            actor_id: 操作者 ID（可选）
            actor_name: 操作者名称（可选）
            extra: 额外信息（可选，会透传到 Webhook）
        """
        payload = {}
        if actor_id:
            payload['actor_id'] = actor_id
        if actor_name:
            payload['actor_name'] = actor_name
        if extra:
            payload['extra'] = extra

        return self._request('PUT', f'/doors/{door_id}/unlock', json=payload)

    def get_door_topology(self) -> Dict[str, Any]:
        """获取门拓扑结构"""
        return self._request('GET', '/door_groups/topology')

    def set_lock_rule(self, door_id: str, rule_type: str, interval: int = None) -> Dict[str, Any]:
        """
        设置门锁规则

        Args:
            door_id: 门 ID
            rule_type: 规则类型
                - keep_lock: 保持锁定
                - keep_unlock: 保持解锁
                - custom: 自定义解锁时长
                - reset: 重置为初始状态
                - lock_early: 提前锁定
                - lock_now: 立即锁定
            interval: 自定义时长（秒，仅 custom 类型需要）
        """
        payload = {'type': rule_type}
        if interval is not None:
            payload['interval'] = interval

        return self._request('PUT', f'/doors/{door_id}/lock_rule', json=payload)

    def get_lock_rule(self, door_id: str) -> Dict[str, Any]:
        """获取门锁规则"""
        return self._request('GET', f'/doors/{door_id}/lock_rule')

    def set_emergency(self, lockdown: bool = False, evacuation: bool = False) -> Dict[str, Any]:
        """
        设置紧急状态

        Args:
            lockdown: 锁定模式（所有门锁死）
            evacuation: 疏散模式（所有门打开）
        """
        return self._request('PUT', '/doors/settings/emergency',
                           json={'lockdown': lockdown, 'evacuation': evacuation})

    def get_emergency(self) -> Dict[str, Any]:
        """获取紧急状态"""
        return self._request('GET', '/doors/settings/emergency')

    # ==================== 用户管理 ====================

    def get_users(self, expand: List[str] = None) -> List[Dict[str, Any]]:
        """
        获取用户列表

        Args:
            expand: 扩展字段，如 ['access_policy']
        """
        params = {}
        if expand:
            params['expand[]'] = expand

        return self._request('GET', '/users', params=params)

    def get_user(self, user_id: str, expand: List[str] = None) -> Dict[str, Any]:
        """获取用户详情"""
        params = {}
        if expand:
            params['expand[]'] = expand

        return self._request('GET', f'/users/{user_id}', params=params)

    def create_user(self, first_name: str, last_name: str,
                    email: str = None, employee_number: str = None,
                    onboard_time: int = None) -> Dict[str, Any]:
        """
        创建用户

        Args:
            first_name: 名
            last_name: 姓
            email: 邮箱
            employee_number: 工号
            onboard_time: 入职时间戳
        """
        payload = {
            'first_name': first_name,
            'last_name': last_name,
        }
        if email:
            payload['user_email'] = email
        if employee_number:
            payload['employee_number'] = employee_number
        if onboard_time:
            payload['onboard_time'] = onboard_time

        return self._request('POST', '/users', json=payload)

    def update_user(self, user_id: str, **kwargs) -> Dict[str, Any]:
        """更新用户信息"""
        return self._request('PUT', f'/users/{user_id}', json=kwargs)

    def delete_user(self, user_id: str) -> Dict[str, Any]:
        """删除用户"""
        return self._request('DELETE', f'/users/{user_id}')

    def search_users(self, query: str) -> List[Dict[str, Any]]:
        """搜索用户"""
        return self._request('POST', '/users/search', json={'query': query})

    # ==================== 用户凭证管理 ====================

    def assign_nfc_card(self, user_id: str, card_id: str) -> Dict[str, Any]:
        """分配 NFC 卡给用户"""
        return self._request('POST', f'/users/{user_id}/nfc_cards',
                           json={'nfc_card_id': card_id})

    def remove_nfc_card(self, user_id: str, card_id: str) -> Dict[str, Any]:
        """从用户移除 NFC 卡"""
        return self._request('POST', f'/users/{user_id}/nfc_cards/delete',
                           json={'nfc_card_id': card_id})

    def assign_pin_code(self, user_id: str, pin_code: str) -> Dict[str, Any]:
        """分配 PIN 码给用户"""
        return self._request('POST', f'/users/{user_id}/pin_code',
                           json={'pin_code': pin_code})

    def remove_pin_code(self, user_id: str) -> Dict[str, Any]:
        """从用户移除 PIN 码"""
        return self._request('DELETE', f'/users/{user_id}/pin_code')

    def get_nfc_cards(self) -> List[Dict[str, Any]]:
        """获取所有 NFC 卡列表"""
        return self._request('GET', '/credentials/nfc_cards')

    def delete_nfc_card(self, card_id: str) -> Dict[str, Any]:
        """删除 NFC 卡"""
        return self._request('DELETE', f'/credentials/nfc_cards/{card_id}')

    def generate_pin_code(self) -> Dict[str, Any]:
        """生成 PIN 码"""
        return self._request('POST', '/credentials/pin_code')

    # ==================== 用户组管理 ====================

    def get_user_groups(self) -> List[Dict[str, Any]]:
        """获取用户组列表"""
        return self._request('GET', '/user_groups')

    def get_user_group(self, group_id: str) -> Dict[str, Any]:
        """获取用户组详情"""
        return self._request('GET', f'/user_groups/{group_id}')

    def create_user_group(self, name: str, **kwargs) -> Dict[str, Any]:
        """创建用户组"""
        payload = {'name': name}
        payload.update(kwargs)
        return self._request('POST', '/user_groups', json=payload)

    def update_user_group(self, group_id: str, **kwargs) -> Dict[str, Any]:
        """更新用户组"""
        return self._request('PUT', f'/user_groups/{group_id}', json=kwargs)

    def delete_user_group(self, group_id: str) -> Dict[str, Any]:
        """删除用户组"""
        return self._request('DELETE', f'/user_groups/{group_id}')

    def add_user_to_group(self, group_id: str, user_id: str) -> Dict[str, Any]:
        """添加用户到组"""
        return self._request('POST', f'/user_groups/{group_id}/users',
                           json={'user_id': user_id})

    def remove_user_from_group(self, group_id: str, user_id: str) -> Dict[str, Any]:
        """从组移除用户"""
        return self._request('POST', f'/user_groups/{group_id}/users/delete',
                           json={'user_id': user_id})

    # ==================== 访问策略 ====================

    def get_access_policies(self) -> List[Dict[str, Any]]:
        """获取访问策略列表"""
        return self._request('GET', '/access_policies')

    def get_access_policy(self, policy_id: str) -> Dict[str, Any]:
        """获取访问策略详情"""
        return self._request('GET', f'/access_policies/{policy_id}')

    def create_access_policy(self, name: str, **kwargs) -> Dict[str, Any]:
        """创建访问策略"""
        payload = {'name': name}
        payload.update(kwargs)
        return self._request('POST', '/access_policies', json=payload)

    def update_access_policy(self, policy_id: str, **kwargs) -> Dict[str, Any]:
        """更新访问策略"""
        return self._request('PUT', f'/access_policies/{policy_id}', json=kwargs)

    def delete_access_policy(self, policy_id: str) -> Dict[str, Any]:
        """删除访问策略"""
        return self._request('DELETE', f'/access_policies/{policy_id}')

    def assign_policy_to_user(self, user_id: str, policy_ids: List[str]) -> Dict[str, Any]:
        """分配访问策略给用户"""
        return self._request('PUT', f'/users/{user_id}/access_policies',
                           json={'access_policy_ids': policy_ids})

    def assign_policy_to_group(self, group_id: str, policy_ids: List[str]) -> Dict[str, Any]:
        """分配访问策略给用户组"""
        return self._request('PUT', f'/user_groups/{group_id}/access_policies',
                           json={'access_policy_ids': policy_ids})

    # ==================== 访客管理 ====================

    def get_visitors(self) -> List[Dict[str, Any]]:
        """获取访客列表"""
        return self._request('GET', '/visitors')

    def get_visitor(self, visitor_id: str) -> Dict[str, Any]:
        """获取访客详情"""
        return self._request('GET', f'/visitors/{visitor_id}')

    def create_visitor(self, first_name: str, last_name: str,
                       email: str = None, **kwargs) -> Dict[str, Any]:
        """创建访客"""
        payload = {
            'first_name': first_name,
            'last_name': last_name,
        }
        if email:
            payload['email'] = email
        payload.update(kwargs)
        return self._request('POST', '/visitors', json=payload)

    def update_visitor(self, visitor_id: str, **kwargs) -> Dict[str, Any]:
        """更新访客信息"""
        return self._request('PUT', f'/visitors/{visitor_id}', json=kwargs)

    def delete_visitor(self, visitor_id: str) -> Dict[str, Any]:
        """删除访客"""
        return self._request('DELETE', f'/visitors/{visitor_id}')

    def assign_visitor_qr_code(self, visitor_id: str) -> Dict[str, Any]:
        """分配 QR 码给访客"""
        return self._request('POST', f'/visitors/{visitor_id}/qr_code')

    def assign_visitor_nfc(self, visitor_id: str, card_id: str) -> Dict[str, Any]:
        """分配 NFC 卡给访客"""
        return self._request('POST', f'/visitors/{visitor_id}/nfc_cards',
                           json={'nfc_card_id': card_id})

    def assign_visitor_pin(self, visitor_id: str, pin_code: str) -> Dict[str, Any]:
        """分配 PIN 码给访客"""
        return self._request('POST', f'/visitors/{visitor_id}/pin_code',
                           json={'pin_code': pin_code})

    # ==================== 设备管理 ====================

    def get_devices(self, refresh: bool = False) -> List[Dict[str, Any]]:
        """
        获取设备列表

        Args:
            refresh: 是否刷新设备缓存
        """
        params = {}
        if refresh:
            params['refresh'] = 'true'

        return self._request('GET', '/devices', params=params)

    def get_device_settings(self, device_id: str) -> Dict[str, Any]:
        """获取设备访问方式设置"""
        return self._request('GET', f'/devices/{device_id}/settings')

    def update_device_settings(self, device_id: str, settings: dict) -> Dict[str, Any]:
        """
        更新设备访问方式设置

        settings 可包含:
        - nfc: NFC 卡
        - bt_tap: 手机蓝牙轻触
        - bt_button: 手机蓝牙按钮
        - pin_code: PIN 码
        - face: 人脸识别
        - qr_code: QR 码
        """
        return self._request('PUT', f'/devices/{device_id}/settings', json=settings)

    def trigger_doorbell(self, device_id: str, room_name: str = None,
                         cancel: bool = False) -> Dict[str, Any]:
        """触发门铃"""
        payload = {'cancel': cancel}
        if room_name:
            payload['room_name'] = room_name

        return self._request('POST', f'/devices/{device_id}/doorbell', json=payload)

    # ==================== 日志查询 ====================

    def get_logs(self, topic: str = 'all', since: int = None, until: int = None,
                 actor_id: str = None, page_num: int = 1, page_size: int = 100) -> Dict[str, Any]:
        """
        获取系统日志

        Args:
            topic: 日志主题
                - all: 所有日志
                - door_openings: 门禁开启
                - critical: 关键日志
                - updates: 设备更新
                - device_events: 设备事件
                - admin_activity: 管理员活动
                - visitor: 访客相关
            since: 开始时间戳
            until: 结束时间戳
            actor_id: 操作者 ID
            page_num: 页码
            page_size: 每页数量
        """
        params = {'page_num': page_num, 'page_size': page_size}

        payload = {'topic': topic}
        if since:
            payload['since'] = since
        if until:
            payload['until'] = until
        if actor_id:
            payload['actor_id'] = actor_id

        return self._request('POST', '/system/logs', params=params, json=payload)

    def export_logs(self, topic: str = 'all', since: int = None,
                    until: int = None, actor_id: str = None) -> bytes:
        """
        导出日志为 CSV

        Returns:
            CSV 文件内容（字节）
        """
        payload = {'topic': topic}
        if since:
            payload['since'] = since
        if until:
            payload['until'] = until
        if actor_id:
            payload['actor_id'] = actor_id

        url = urljoin(self.base_url + '/', '/system/logs/export')
        response = self.session.post(url, json=payload, timeout=self.timeout)
        response.raise_for_status()

        return response.content

    # ==================== Webhook 管理 ====================

    def get_webhook_endpoints(self) -> List[Dict[str, Any]]:
        """获取 Webhook 端点列表"""
        return self._request('GET', '/webhooks/endpoints')

    def create_webhook_endpoint(self, name: str, endpoint: str,
                                events: List[str], headers: dict = None) -> Dict[str, Any]:
        """
        创建 Webhook 端点

        Args:
            name: 端点名称
            endpoint: 接收 URL
            events: 订阅的事件列表
            headers: 自定义请求头
        """
        payload = {
            'name': name,
            'endpoint': endpoint,
            'events': events,
        }
        if headers:
            payload['headers'] = headers

        return self._request('POST', '/webhooks/endpoints', json=payload)

    def update_webhook_endpoint(self, endpoint_id: str, **kwargs) -> Dict[str, Any]:
        """更新 Webhook 端点"""
        return self._request('PUT', f'/webhooks/endpoints/{endpoint_id}', json=kwargs)

    def delete_webhook_endpoint(self, endpoint_id: str) -> Dict[str, Any]:
        """删除 Webhook 端点"""
        return self._request('DELETE', f'/webhooks/endpoints/{endpoint_id}')
