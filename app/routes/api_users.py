"""
用户管理 API
"""

from flask import Blueprint, request, jsonify, current_app
from app.access_client import UniFiAccessError

api_users_bp = Blueprint('api_users', __name__)


def get_client():
    """获取 Access 客户端"""
    client = current_app.get_access_client()
    if client is None:
        return None, jsonify({'error': 'UniFi Access not configured', 'code': 'NOT_CONFIGURED'}), 503
    return client, None, None


@api_users_bp.route('/users', methods=['GET'])
def get_users():
    """获取用户列表"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    expand = request.args.getlist('expand')

    try:
        users = client.get_users(expand=expand if expand else None)
        return jsonify({'users': users, 'count': len(users)})
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        current_app.config['gateway_logger'].get_logger().error(f"Get users error: {e}")
        return jsonify({'error': str(e)}), 500


@api_users_bp.route('/users/<user_id>', methods=['GET'])
def get_user(user_id):
    """获取用户详情"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    expand = request.args.getlist('expand')

    try:
        user = client.get_user(user_id, expand=expand if expand else None)
        return jsonify(user)
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_users_bp.route('/users', methods=['POST'])
def create_user():
    """创建用户"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    required_fields = ['first_name', 'last_name']
    for field in required_fields:
        if field not in data:
            return jsonify({'error': f'{field} is required'}), 400

    try:
        result = client.create_user(
            first_name=data['first_name'],
            last_name=data['last_name'],
            email=data.get('email'),
            employee_number=data.get('employee_number'),
            onboard_time=data.get('onboard_time')
        )

        current_app.config['gateway_logger'].get_logger().info(
            f"User created: {data['first_name']} {data['last_name']}"
        )

        return jsonify({
            'message': 'User created successfully',
            'user': result
        }), 201
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_users_bp.route('/users/<user_id>', methods=['PUT'])
def update_user(user_id):
    """更新用户信息"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    try:
        result = client.update_user(user_id, **data)

        current_app.config['gateway_logger'].get_logger().info(
            f"User updated: {user_id}"
        )

        return jsonify({
            'message': 'User updated successfully',
            'user': result
        })
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_users_bp.route('/users/<user_id>', methods=['DELETE'])
def delete_user(user_id):
    """删除用户"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    try:
        result = client.delete_user(user_id)

        current_app.config['gateway_logger'].get_logger().info(
            f"User deleted: {user_id}"
        )

        return jsonify({
            'message': 'User deleted successfully',
            'result': result
        })
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_users_bp.route('/users/search', methods=['POST'])
def search_users():
    """搜索用户"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    data = request.get_json()
    if not data or 'query' not in data:
        return jsonify({'error': 'Query is required'}), 400

    try:
        users = client.search_users(data['query'])
        return jsonify({'users': users, 'count': len(users)})
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ==================== 用户凭证管理 ====================

@api_users_bp.route('/users/<user_id>/nfc', methods=['POST'])
def assign_nfc_card(user_id):
    """分配 NFC 卡给用户"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    data = request.get_json()
    if not data or 'card_id' not in data:
        return jsonify({'error': 'card_id is required'}), 400

    try:
        result = client.assign_nfc_card(user_id, data['card_id'])

        current_app.config['gateway_logger'].get_logger().info(
            f"NFC card assigned to user {user_id}: {data['card_id']}"
        )

        return jsonify({
            'message': 'NFC card assigned successfully',
            'result': result
        })
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_users_bp.route('/users/<user_id>/nfc', methods=['DELETE'])
def remove_nfc_card(user_id):
    """从用户移除 NFC 卡"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    data = request.get_json() or {}
    card_id = data.get('card_id')

    if not card_id:
        return jsonify({'error': 'card_id is required'}), 400

    try:
        result = client.remove_nfc_card(user_id, card_id)

        current_app.config['gateway_logger'].get_logger().info(
            f"NFC card removed from user {user_id}: {card_id}"
        )

        return jsonify({
            'message': 'NFC card removed successfully',
            'result': result
        })
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_users_bp.route('/users/<user_id>/pin', methods=['POST'])
def assign_pin_code(user_id):
    """分配 PIN 码给用户"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    data = request.get_json()
    if not data or 'pin_code' not in data:
        return jsonify({'error': 'pin_code is required'}), 400

    try:
        result = client.assign_pin_code(user_id, data['pin_code'])

        current_app.config['gateway_logger'].get_logger().info(
            f"PIN code assigned to user {user_id}"
        )

        return jsonify({
            'message': 'PIN code assigned successfully',
            'result': result
        })
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_users_bp.route('/users/<user_id>/pin', methods=['DELETE'])
def remove_pin_code(user_id):
    """从用户移除 PIN 码"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    try:
        result = client.remove_pin_code(user_id)

        current_app.config['gateway_logger'].get_logger().info(
            f"PIN code removed from user {user_id}"
        )

        return jsonify({
            'message': 'PIN code removed successfully',
            'result': result
        })
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_users_bp.route('/credentials/nfc', methods=['GET'])
def get_nfc_cards():
    """获取所有 NFC 卡列表"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    try:
        cards = client.get_nfc_cards()
        return jsonify({'cards': cards, 'count': len(cards)})
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_users_bp.route('/credentials/pin/generate', methods=['POST'])
def generate_pin_code():
    """生成 PIN 码"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    try:
        result = client.generate_pin_code()
        return jsonify(result)
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ==================== 用户组管理 ====================

@api_users_bp.route('/user-groups', methods=['GET'])
def get_user_groups():
    """获取用户组列表"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    try:
        groups = client.get_user_groups()
        return jsonify({'groups': groups, 'count': len(groups)})
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_users_bp.route('/user-groups', methods=['POST'])
def create_user_group():
    """创建用户组"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    data = request.get_json()
    if not data or 'name' not in data:
        return jsonify({'error': 'name is required'}), 400

    try:
        result = client.create_user_group(name=data['name'], **{
            k: v for k, v in data.items() if k != 'name'
        })

        return jsonify({
            'message': 'User group created successfully',
            'group': result
        }), 201
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_users_bp.route('/user-groups/<group_id>', methods=['PUT'])
def update_user_group(group_id):
    """更新用户组"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    try:
        result = client.update_user_group(group_id, **data)
        return jsonify({
            'message': 'User group updated successfully',
            'group': result
        })
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_users_bp.route('/user-groups/<group_id>', methods=['DELETE'])
def delete_user_group(group_id):
    """删除用户组"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    try:
        result = client.delete_user_group(group_id)
        return jsonify({
            'message': 'User group deleted successfully',
            'result': result
        })
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_users_bp.route('/user-groups/<group_id>/users', methods=['POST'])
def add_user_to_group(group_id):
    """添加用户到组"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    data = request.get_json()
    if not data or 'user_id' not in data:
        return jsonify({'error': 'user_id is required'}), 400

    try:
        result = client.add_user_to_group(group_id, data['user_id'])
        return jsonify({
            'message': 'User added to group successfully',
            'result': result
        })
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_users_bp.route('/user-groups/<group_id>/users', methods=['DELETE'])
def remove_user_from_group(group_id):
    """从组移除用户"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    data = request.get_json()
    if not data or 'user_id' not in data:
        return jsonify({'error': 'user_id is required'}), 400

    try:
        result = client.remove_user_from_group(group_id, data['user_id'])
        return jsonify({
            'message': 'User removed from group successfully',
            'result': result
        })
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ==================== 访问策略 ====================

@api_users_bp.route('/access-policies', methods=['GET'])
def get_access_policies():
    """获取访问策略列表"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    try:
        policies = client.get_access_policies()
        return jsonify({'policies': policies, 'count': len(policies)})
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@api_users_bp.route('/users/<user_id>/access-policies', methods=['PUT'])
def assign_policy_to_user(user_id):
    """分配访问策略给用户"""
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    data = request.get_json()
    if not data or 'policy_ids' not in data:
        return jsonify({'error': 'policy_ids is required'}), 400

    try:
        result = client.assign_policy_to_user(user_id, data['policy_ids'])
        return jsonify({
            'message': 'Access policies assigned successfully',
            'result': result
        })
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500
