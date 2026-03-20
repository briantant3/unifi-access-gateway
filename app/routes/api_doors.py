"""
门禁控制 API
"""

from flask import Blueprint, request, jsonify, current_app
from app.access_client import UniFiAccessError

api_doors_bp = Blueprint('api_doors', __name__)


def get_client():
    """获取 Access 客户端"""
    client = current_app.get_access_client()
    if client is None:
        return None, jsonify({'error': 'UniFi Access not configured', 'code': 'NOT_CONFIGURED'}), 503
    return client, None, None


@api_doors_bp.route('/doors', methods=['GET'])
def get_doors():
    """获取所有门列表"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    try:
        doors = client.get_doors()
        return jsonify({'doors': doors, 'count': len(doors)})
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        current_app.config['gateway_logger'].get_logger().error(f"Get doors error: {e}")
        return jsonify({'error': str(e)}), 500


@api_doors_bp.route('/doors/<door_id>', methods=['GET'])
def get_door(door_id):
    """获取单个门详情"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    try:
        door = client.get_door(door_id)
        return jsonify(door)
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        current_app.config['gateway_logger'].get_logger().error(f"Get door error: {e}")
        return jsonify({'error': str(e)}), 500


@api_doors_bp.route('/doors/<door_id>/unlock', methods=['POST'])
def unlock_door(door_id):
    """远程开锁"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    data = request.get_json() or {}

    try:
        result = client.unlock_door(
            door_id=door_id,
            actor_id=data.get('actor_id'),
            actor_name=data.get('actor_name'),
            extra=data.get('extra')
        )

        # 记录操作日志
        current_app.config['gateway_logger'].get_logger().info(
            f"Door unlocked: {door_id}",
            extra={'actor': data.get('actor_name', 'API'), 'door_id': door_id}
        )

        return jsonify({
            'message': 'Door unlocked successfully',
            'result': result
        })
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        current_app.config['gateway_logger'].get_logger().error(f"Unlock door error: {e}")
        return jsonify({'error': str(e)}), 500


@api_doors_bp.route('/doors/<door_id>/lock', methods=['POST'])
def lock_door(door_id):
    """锁定门（设置锁定规则）"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    try:
        result = client.set_lock_rule(door_id, 'lock_now')
        return jsonify({
            'message': 'Door locked successfully',
            'result': result
        })
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_doors_bp.route('/doors/<door_id>/lock-rule', methods=['GET'])
def get_lock_rule(door_id):
    """获取门锁规则"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    try:
        rule = client.get_lock_rule(door_id)
        return jsonify(rule)
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_doors_bp.route('/doors/<door_id>/lock-rule', methods=['PUT'])
def set_lock_rule(door_id):
    """设置门锁规则"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    data = request.get_json()
    if not data or 'type' not in data:
        return jsonify({'error': 'Rule type is required'}), 400

    rule_type = data['type']
    valid_types = ['keep_lock', 'keep_unlock', 'custom', 'reset', 'lock_early', 'lock_now']

    if rule_type not in valid_types:
        return jsonify({'error': f'Invalid rule type. Must be one of: {valid_types}'}), 400

    try:
        result = client.set_lock_rule(
            door_id=door_id,
            rule_type=rule_type,
            interval=data.get('interval')
        )
        return jsonify({
            'message': 'Lock rule updated successfully',
            'result': result
        })
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_doors_bp.route('/doors/topology', methods=['GET'])
def get_door_topology():
    """获取门拓扑结构"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    try:
        topology = client.get_door_topology()
        return jsonify(topology)
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_doors_bp.route('/doors/emergency', methods=['GET'])
def get_emergency_status():
    """获取紧急状态"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    try:
        status = client.get_emergency()
        return jsonify(status)
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_doors_bp.route('/doors/emergency', methods=['PUT'])
def set_emergency_status():
    """设置紧急状态"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    data = request.get_json() or {}

    try:
        result = client.set_emergency(
            lockdown=data.get('lockdown', False),
            evacuation=data.get('evacuation', False)
        )

        # 记录操作日志
        current_app.config['gateway_logger'].get_logger().warning(
            f"Emergency status changed: lockdown={data.get('lockdown')}, evacuation={data.get('evacuation')}"
        )

        return jsonify({
            'message': 'Emergency status updated successfully',
            'result': result
        })
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_doors_bp.route('/devices', methods=['GET'])
def get_devices():
    """获取设备列表"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    refresh = request.args.get('refresh', 'false').lower() == 'true'

    try:
        devices = client.get_devices(refresh=refresh)
        return jsonify({'devices': devices, 'count': len(devices)})
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500
