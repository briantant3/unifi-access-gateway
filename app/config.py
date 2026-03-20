"""
配置管理模块
支持 YAML 配置文件和加密存储敏感信息
"""

import os
import yaml
import base64
from pathlib import Path
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC


class Config:
    """配置管理类"""

    # 默认配置
    DEFAULTS = {
        'server': {
            'host': '0.0.0.0',
            'port': 8886,
            'debug': False,
            'secret_key': None,  # 自动生成
        },
        'access': {
            'host': '',
            'port': 12445,
            'api_token': '',
            'verify_ssl': False,
            'timeout': 30,
        },
        'feishu': {
            'enabled': False,
            'app_id': '',
            'app_secret': '',
            'tenant_key': '',
        },
        'logging': {
            'level': 'INFO',
            'max_size_mb': 100,
            'backup_count': 10,
            'cleanup_days': 30,
        },
        'webhook': {
            'secret': '',  # Webhook 签名密钥
        },
        'security': {
            'admin_username': 'admin',
            'admin_password': '',  # 首次安装时设置
        }
    }

    def __init__(self, config_dir=None):
        """初始化配置"""
        if config_dir is None:
            config_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'config')

        self.config_dir = Path(config_dir)
        self.config_dir.mkdir(parents=True, exist_ok=True)

        self.config_file = self.config_dir / 'config.yaml'
        self.credentials_file = self.config_dir / 'credentials.enc'
        self.salt_file = self.config_dir / '.salt'

        self._config = {}
        self._load()

    def _get_or_create_salt(self):
        """获取或创建加密盐值"""
        if self.salt_file.exists():
            return self.salt_file.read_bytes()
        else:
            salt = os.urandom(16)
            self.salt_file.write_bytes(salt)
            return salt

    def _get_cipher(self):
        """获取加密器"""
        salt = self._get_or_create_salt()
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=480000,
        )
        # 使用机器标识作为密码
        machine_id = self._get_machine_id()
        key = base64.urlsafe_b64encode(kdf.derive(machine_id.encode()))
        return Fernet(key)

    def _get_machine_id(self):
        """获取机器标识（用于加密）"""
        # 尝试获取机器唯一标识
        try:
            with open('/etc/machine-id', 'r') as f:
                return f.read().strip()
        except:
            # 回退到主机名
            import socket
            return socket.gethostname()

    def _encrypt(self, data: str) -> str:
        """加密数据"""
        if not data:
            return ''
        cipher = self._get_cipher()
        return cipher.encrypt(data.encode()).decode()

    def _decrypt(self, data: str) -> str:
        """解密数据"""
        if not data:
            return ''
        try:
            cipher = self._get_cipher()
            return cipher.decrypt(data.encode()).decode()
        except Exception:
            return ''

    def _load(self):
        """加载配置"""
        # 加载主配置
        if self.config_file.exists():
            with open(self.config_file, 'r', encoding='utf-8') as f:
                self._config = yaml.safe_load(f) or {}
        else:
            self._config = {}

        # 合并默认值
        self._merge_defaults()

        # 加载加密的凭证
        self._load_credentials()

        # 确保 secret_key
        if not self._config['server']['secret_key']:
            self._config['server']['secret_key'] = self._generate_secret()
            self.save()

    def _merge_defaults(self):
        """合并默认配置"""
        def merge_dict(base, override):
            for key, value in base.items():
                if key not in override:
                    override[key] = value
                elif isinstance(value, dict) and isinstance(override[key], dict):
                    merge_dict(value, override[key])

        merge_dict(self.DEFAULTS, self._config)

    def _load_credentials(self):
        """加载加密的凭证"""
        if not self.credentials_file.exists():
            return

        if not self.credentials_file.exists():
            return

        try:
            with open(self.credentials_file, 'r', encoding='utf-8') as f:
                encrypted = yaml.safe_load(f) or {}

            # 解密并更新配置
            if 'access' in encrypted:
                if 'api_token' in encrypted['access']:
                    decrypted = self._decrypt(encrypted['access']['api_token'])
                    if decrypted:
                        self._config['access']['api_token'] = decrypted

            if 'feishu' in encrypted:
                for key in ['app_id', 'app_secret', 'tenant_key']:
                    if key in encrypted['feishu']:
                        decrypted = self._decrypt(encrypted['feishu'][key])
                        if decrypted:
                            self._config['feishu'][key] = decrypted

            if 'security' in encrypted:
                if 'admin_password' in encrypted['security']:
                    decrypted = self._decrypt(encrypted['security']['admin_password'])
                    if decrypted:
                        self._config['security']['admin_password'] = decrypted

        except Exception as e:
            print(f"Warning: Failed to load credentials: {e}")
            # 解密失败时，保持空值（需要重新配置）

    def _save_credentials(self):
        """保存加密的凭证"""
        encrypted = {
            'access': {
                'api_token': self._encrypt(self._config['access']['api_token']),
            },
            'feishu': {
                'app_id': self._encrypt(self._config['feishu']['app_id']),
                'app_secret': self._encrypt(self._config['feishu']['app_secret']),
                'tenant_key': self._encrypt(self._config['feishu']['tenant_key']),
            },
            'security': {
                'admin_password': self._encrypt(self._config['security']['admin_password']),
            }
        }

        with open(self.credentials_file, 'w', encoding='utf-8') as f:
            yaml.dump(encrypted, f, default_flow_style=False, allow_unicode=True)

    def _generate_secret(self):
        """生成随机密钥"""
        import secrets
        return secrets.token_hex(32)

    def save(self):
        """保存配置"""
        import copy

        # 先保存加密的凭证（在清空之前）
        self._save_credentials()

        # 深拷贝配置，避免修改原始数据
        config_to_save = copy.deepcopy(self._config)

        # 移除敏感字段（已被加密存储）
        sensitive_keys = {
            'access': ['api_token'],
            'feishu': ['app_id', 'app_secret', 'tenant_key'],
            'security': ['admin_password']
        }

        for section, keys in sensitive_keys.items():
            if section in config_to_save:
                for key in keys:
                    if key in config_to_save[section]:
                        config_to_save[section][key] = ''

        # 保存主配置
        with open(self.config_file, 'w', encoding='utf-8') as f:
            yaml.dump(config_to_save, f, default_flow_style=False, allow_unicode=True)

    def get(self, key_path, default=None):
        """
        获取配置值
        key_path: 点分隔的路径，如 'server.port'
        """
        keys = key_path.split('.')
        value = self._config

        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default

        return value

    def set(self, key_path, value):
        """
        设置配置值
        key_path: 点分隔的路径，如 'server.port'
        """
        keys = key_path.split('.')
        config = self._config

        for key in keys[:-1]:
            if key not in config:
                config[key] = {}
            config = config[key]

        config[keys[-1]] = value

    def update(self, updates: dict):
        """批量更新配置"""
        def deep_update(base, updates):
            for key, value in updates.items():
                if isinstance(value, dict) and key in base and isinstance(base[key], dict):
                    deep_update(base[key], value)
                else:
                    base[key] = value

        deep_update(self._config, updates)

    def to_dict(self):
        """返回完整配置字典（敏感信息已处理）"""
        import copy
        return copy.deepcopy(self._config)


# 全局配置实例
_config_instance = None


def get_config(config_dir=None):
    """获取配置实例（单例）"""
    global _config_instance
    if _config_instance is None:
        _config_instance = Config(config_dir)
    return _config_instance
