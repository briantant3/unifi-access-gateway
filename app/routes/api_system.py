"""
系统管理 API
"""

from flask import Blueprint, request, jsonify, current_app
from app.access_client import UniFiAccessError

api_system_bp = Blueprint('api_system', __name__)


@api_system_bp.route('/system/status', methods=['GET'])
def get_system_status():
    """获取系统状态"""
    config = current_app.config['gateway_config']
    log_manager = current_app.config['gateway_logger']

    # Access 连接状态
    client = current_app.get_access_client()
    access_status = {'connected': False, 'configured': False}

    access_config = config.to_dict().get('access', {})
    if access_config.get('host') and access_config.get('api_token'):
        access_status['configured'] = True
        if client:
            try:
                health = client.health_check()
                access_status.update(health)
            except Exception as e:
                access_status['error'] = str(e)

    # 日志统计
    log_stats = log_manager.get_log_stats()

    return jsonify({
        'status': 'ok',
        'access': access_status,
        'logs': log_stats,
        'config': {
            'server_port': config.get('server.port'),
            'access_host': access_config.get('host'),
        }
    })


@api_system_bp.route('/system/config', methods=['GET'])
def get_config():
    """获取系统配置（不含敏感信息）"""
    config = current_app.config['gateway_config']
    config_dict = config.to_dict()

    # 移除敏感信息
    safe_config = {
        'server': config_dict.get('server', {}),
        'access': {
            'host': config_dict.get('access', {}).get('host'),
            'port': config_dict.get('access', {}).get('port'),
            'verify_ssl': config_dict.get('access', {}).get('verify_ssl'),
        },
        'feishu': {
            'enabled': config_dict.get('feishu', {}).get('enabled'),
        },
        'logging': config_dict.get('logging', {}),
    }

    return jsonify(safe_config)


@api_system_bp.route('/system/config', methods=['PUT'])
def update_config():
    """更新系统配置"""
    config = current_app.config['gateway_config']
    data = request.get_json()

    if not data:
        return jsonify({'error': 'No data provided'}), 400

    try:
        config.update(data)
        config.save()

        # 重新初始化 Access 客户端
        current_app.config['access_client'] = None
        current_app.get_access_client()

        return jsonify({'message': 'Configuration updated successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_system_bp.route('/system/access-credentials', methods=['PUT'])
def update_access_credentials():
    """更新 Access 连接凭证"""
    config = current_app.config['gateway_config']
    data = request.get_json()

    if not data:
        return jsonify({'error': 'No data provided'}), 400

    host = data.get('host')
    api_token = data.get('api_token')
    port = data.get('port', 12445)

    if not host or not api_token:
        return jsonify({'error': 'Host and API token are required'}), 400

    try:
        # 测试连接
        from app.access_client import UniFiAccessClient
        client = UniFiAccessClient(
            host=host,
            api_token=api_token,
            port=port,
            verify_ssl=data.get('verify_ssl', False),
            use_proxy=data.get('use_proxy', False)
        )
        health = client.health_check()

        if not health.get('connected'):
            error_msg = health.get('error', 'Unknown error')
            error_code = health.get('code', 'UNKNOWN')
            return jsonify({
                'error': f'Failed to connect to Access server: {error_msg}',
                'code': error_code,
                'health': health
            }), 400

        # 保存配置
        config.set('access.host', host)
        config.set('access.api_token', api_token)
        config.set('access.port', port)
        config.set('access.verify_ssl', data.get('verify_ssl', False))
        config.save()

        # 更新客户端
        current_app.config['access_client'] = client

        return jsonify({
            'message': 'Access credentials updated successfully',
            'health': health
        })
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_system_bp.route('/system/test-access', methods=['POST'])
def test_access_connection():
    """测试 Access 连接"""
    data = request.get_json()

    if not data:
        return jsonify({'error': 'No data provided'}), 400

    host = data.get('host')
    api_token = data.get('api_token')
    port = data.get('port', 12445)

    if not host or not api_token:
        return jsonify({'error': 'Host and API token are required'}), 400

    try:
        from app.access_client import UniFiAccessClient
        client = UniFiAccessClient(
            host=host,
            api_token=api_token,
            port=port,
            verify_ssl=data.get('verify_ssl', False)
        )
        health = client.health_check()

        return jsonify({
            'success': health.get('connected', False),
            'health': health
        })
    except UniFiAccessError as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'code': e.code
        }), 400
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@api_system_bp.route('/system/logs', methods=['GET'])
def get_logs():
    """获取应用日志"""
    log_manager = current_app.config['gateway_logger']

    log_type = request.args.get('type', 'app')
    lines = request.args.get('lines', 100, type=int)

    try:
        logs = log_manager.get_logs(log_type, lines)
        return jsonify({
            'type': log_type,
            'lines': len(logs),
            'content': logs
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_system_bp.route('/system/logs/cleanup', methods=['POST'])
def cleanup_logs():
    """清理旧日志"""
    log_manager = current_app.config['gateway_logger']

    days = request.args.get('days', type=int)

    try:
        result = log_manager.cleanup_old_logs(days)
        return jsonify({
            'message': 'Logs cleaned up successfully',
            'result': result
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_system_bp.route('/system/logs/stats', methods=['GET'])
def get_log_stats():
    """获取日志统计"""
    log_manager = current_app.config['gateway_logger']

    try:
        stats = log_manager.get_log_stats()
        return jsonify(stats)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
