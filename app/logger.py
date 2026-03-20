"""
日志管理模块
支持日志轮转、自动清理、分级存储
"""

import os
import json
import gzip
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from logging.handlers import RotatingFileHandler
import logging


class LogManager:
    """日志管理器"""

    LEVELS = {
        'DEBUG': logging.DEBUG,
        'INFO': logging.INFO,
        'WARNING': logging.WARNING,
        'ERROR': logging.ERROR,
        'CRITICAL': logging.CRITICAL,
    }

    def __init__(self, log_dir=None, config=None):
        """初始化日志管理器"""
        if log_dir is None:
            log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'logs')

        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)

        self.config = config or {}
        self.max_size_mb = self.config.get('max_size_mb', 100)
        self.backup_count = self.config.get('backup_count', 10)
        self.cleanup_days = self.config.get('cleanup_days', 30)
        self.level = self.LEVELS.get(self.config.get('level', 'INFO'), logging.INFO)

        self.logger = self._setup_logger()

    def _setup_logger(self):
        """设置日志记录器"""
        logger = logging.getLogger('unifi_access_gateway')
        logger.setLevel(self.level)

        # 清除已有处理器
        logger.handlers = []

        # 格式化器
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )

        # JSON 格式化器（用于结构化日志）
        json_formatter = JsonFormatter()

        # 控制台处理器
        console_handler = logging.StreamHandler()
        console_handler.setLevel(self.level)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

        # 应用日志文件（轮转）
        app_log = self.log_dir / 'app.log'
        app_handler = RotatingFileHandler(
            app_log,
            maxBytes=self.max_size_mb * 1024 * 1024,
            backupCount=self.backup_count,
            encoding='utf-8'
        )
        app_handler.setLevel(self.level)
        app_handler.setFormatter(formatter)
        logger.addHandler(app_handler)

        # JSON 结构化日志
        json_log = self.log_dir / 'app.json.log'
        json_handler = RotatingFileHandler(
            json_log,
            maxBytes=self.max_size_mb * 1024 * 1024,
            backupCount=self.backup_count,
            encoding='utf-8'
        )
        json_handler.setLevel(self.level)
        json_handler.setFormatter(json_formatter)
        logger.addHandler(json_handler)

        # 错误日志（单独文件）
        error_log = self.log_dir / 'error.log'
        error_handler = RotatingFileHandler(
            error_log,
            maxBytes=self.max_size_mb * 1024 * 1024,
            backupCount=self.backup_count,
            encoding='utf-8'
        )
        error_handler.setLevel(logging.ERROR)
        error_handler.setFormatter(formatter)
        logger.addHandler(error_handler)

        # 访问日志
        access_log = self.log_dir / 'access.log'
        access_handler = RotatingFileHandler(
            access_log,
            maxBytes=self.max_size_mb * 1024 * 1024,
            backupCount=self.backup_count,
            encoding='utf-8'
        )
        access_handler.setLevel(logging.INFO)
        access_handler.setFormatter(formatter)
        access_logger = logging.getLogger('access')
        access_logger.addHandler(access_handler)
        access_logger.setLevel(logging.INFO)

        return logger

    def get_logger(self, name=None):
        """获取日志记录器"""
        if name:
            return logging.getLogger(f'unifi_access_gateway.{name}')
        return self.logger

    def get_access_logger(self):
        """获取访问日志记录器"""
        return logging.getLogger('access')

    def cleanup_old_logs(self, days=None):
        """
        清理旧日志文件
        days: 保留天数，默认使用配置值
        """
        if days is None:
            days = self.cleanup_days

        cutoff_date = datetime.now() - timedelta(days=days)
        cleaned_count = 0
        cleaned_size = 0

        for log_file in self.log_dir.iterdir():
            if not log_file.is_file():
                continue

            # 检查文件修改时间
            try:
                mtime = datetime.fromtimestamp(log_file.stat().st_mtime)
                if mtime < cutoff_date:
                    size = log_file.stat().st_size
                    log_file.unlink()
                    cleaned_count += 1
                    cleaned_size += size
            except Exception as e:
                self.logger.warning(f"Failed to cleanup log file {log_file}: {e}")

        # 压缩旧日志（7-30天）
        compress_cutoff = datetime.now() - timedelta(days=7)
        for log_file in self.log_dir.iterdir():
            if not log_file.is_file():
                continue
            if log_file.suffix == '.gz':
                continue

            try:
                mtime = datetime.fromtimestamp(log_file.stat().st_mtime)
                if mtime < compress_cutoff and mtime >= cutoff_date:
                    self._compress_log(log_file)
            except Exception as e:
                self.logger.warning(f"Failed to compress log file {log_file}: {e}")

        self.logger.info(f"Log cleanup completed: {cleaned_count} files, {cleaned_size / 1024 / 1024:.2f} MB")
        return {'cleaned_count': cleaned_count, 'cleaned_size_mb': cleaned_size / 1024 / 1024}

    def _compress_log(self, log_file: Path):
        """压缩日志文件"""
        try:
            gz_file = log_file.with_suffix(log_file.suffix + '.gz')
            with open(log_file, 'rb') as f_in:
                with gzip.open(gz_file, 'wb') as f_out:
                    shutil.copyfileobj(f_in, f_out)
            log_file.unlink()
            self.logger.debug(f"Compressed log file: {log_file.name}")
        except Exception as e:
            self.logger.warning(f"Failed to compress {log_file}: {e}")

    def get_log_stats(self):
        """获取日志统计信息"""
        stats = {
            'total_files': 0,
            'total_size_mb': 0,
            'oldest_file': None,
            'newest_file': None,
        }

        files = []
        for log_file in self.log_dir.iterdir():
            if not log_file.is_file():
                continue

            try:
                stat = log_file.stat()
                files.append({
                    'name': log_file.name,
                    'size_mb': stat.st_size / 1024 / 1024,
                    'mtime': datetime.fromtimestamp(stat.st_mtime).isoformat(),
                })
            except Exception:
                continue

        if files:
            stats['total_files'] = len(files)
            stats['total_size_mb'] = sum(f['size_mb'] for f in files)
            sorted_files = sorted(files, key=lambda x: x['mtime'])
            stats['oldest_file'] = sorted_files[0]
            stats['newest_file'] = sorted_files[-1]
            stats['files'] = files

        return stats

    def get_logs(self, log_type='app', lines=100):
        """
        读取日志内容
        log_type: app, error, access, json
        lines: 读取行数
        """
        log_file = self.log_dir / f'{log_type}.log'
        if not log_file.exists():
            return []

        try:
            with open(log_file, 'r', encoding='utf-8') as f:
                all_lines = f.readlines()
                return all_lines[-lines:] if len(all_lines) > lines else all_lines
        except Exception as e:
            self.logger.error(f"Failed to read log file {log_file}: {e}")
            return []


class JsonFormatter(logging.Formatter):
    """JSON 格式日志格式化器"""

    def format(self, record):
        log_data = {
            'timestamp': datetime.fromtimestamp(record.created).isoformat(),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno,
        }

        # 添加额外字段
        if hasattr(record, 'extra'):
            log_data.update(record.extra)

        # 添加异常信息
        if record.exc_info:
            log_data['exception'] = self.formatException(record.exc_info)

        return json.dumps(log_data, ensure_ascii=False)


# 全局日志管理器实例
_log_manager = None


def get_log_manager(log_dir=None, config=None):
    """获取日志管理器实例（单例）"""
    global _log_manager
    if _log_manager is None:
        _log_manager = LogManager(log_dir, config)
    return _log_manager
