"""
Webhook 接收和处理
"""

import hmac
import hashlib
from flask import Blueprint, request, jsonify, current_app

webhooks_bp = Blueprint('webhooks', __name__)


def verify_webhook_signature(payload: bytes, signature: str, secret: str) -> bool:
    """验证 Webhook 签名"""
    if not secret:
        return True  # 没有配置密钥时不验证

    expected = hmac.new(
        secret.encode(),
        payload,
        hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(signature, expected)


@webhooks_bp.route('/access', methods=['POST'])
def receive_access_webhook():
    """接收 UniFi Access Webhook 事件"""
    config = current_app.config['gateway_config']
    logger = current_app.config['gateway_logger'].get_logger()

    # 获取签名
    signature = request.headers.get('X-Webhook-Signature', '')
    secret = config.get('webhook.secret', '')

    # 验证签名（如果配置了密钥）
    if secret and signature:
        payload = request.get_data()
        if not verify_webhook_signature(payload, signature, secret):
            logger.warning(f"Invalid webhook signature from {request.remote_addr}")
            return jsonify({'error': 'Invalid signature'}), 401

    # 解析事件数据
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    event_type = data.get('event')
    logger.info(f"Received Access webhook: {event_type}")

    # 处理不同类型的事件
    handlers = {
        'access.doorbell.incoming': handle_doorbell_incoming,
        'access.doorbell.completed': handle_doorbell_completed,
        'access.door.unlock': handle_door_unlock,
        'access.device.dps_status': handle_door_status_change,
        'access.device.emergency_status': handle_emergency_status,
        'access.visitor.status.changed': handle_visitor_status,
    }

    handler = handlers.get(event_type)
    if handler:
        try:
            handler(data, logger)
        except Exception as e:
            logger.error(f"Error handling webhook {event_type}: {e}")
    else:
        logger.debug(f"Unhandled webhook event type: {event_type}")

    return jsonify({'status': 'received'})


def handle_doorbell_incoming(data: dict, logger):
    """处理门铃响起事件"""
    door_id = data.get('door_id')
    door_name = data.get('door_name', 'Unknown')
    visitor = data.get('visitor', {})

    logger.info(f"Doorbell ringing at {door_name}")

    # TODO: 可以在这里添加通知逻辑
    # - 发送企业微信通知
    # - 发送飞书通知
    # - 推送到虾虾


def handle_doorbell_completed(data: dict, logger):
    """处理门铃完成事件"""
    door_id = data.get('door_id')
    result = data.get('result')  # accepted, rejected, cancelled, timeout

    logger.info(f"Doorbell completed at {door_id}, result: {result}")


def handle_door_unlock(data: dict, logger):
    """处理门禁解锁事件"""
    door_id = data.get('door_id')
    door_name = data.get('door_name', 'Unknown')
    actor_id = data.get('actor_id')
    actor_name = data.get('actor_name', 'Unknown')
    method = data.get('method')  # nfc, pin, qr, remote, etc.

    logger.info(f"Door unlocked: {door_name} by {actor_name} via {method}")

    # TODO: 可以在这里添加考勤同步逻辑


def handle_door_status_change(data: dict, logger):
    """处理门状态变化"""
    door_id = data.get('door_id')
    status = data.get('status')  # open, closed

    logger.debug(f"Door {door_id} status changed to {status}")


def handle_emergency_status(data: dict, logger):
    """处理紧急状态变化"""
    lockdown = data.get('lockdown', False)
    evacuation = data.get('evacuation', False)

    logger.warning(f"Emergency status changed: lockdown={lockdown}, evacuation={evacuation}")


def handle_visitor_status(data: dict, logger):
    """处理访客状态变化"""
    visitor_id = data.get('visitor_id')
    status = data.get('status')

    logger.info(f"Visitor {visitor_id} status changed to {status}")


@webhooks_bp.route('/test', methods=['POST'])
def test_webhook():
    """测试 Webhook 接收"""
    data = request.get_json()
    logger = current_app.config['gateway_logger'].get_logger()

    logger.info(f"Test webhook received: {data}")

    return jsonify({
        'status': 'received',
        'data': data,
        'headers': dict(request.headers)
    })
