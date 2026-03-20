"""
日志查询 API
"""

import time
from flask import Blueprint, request, jsonify, current_app, send_file
from app.access_client import UniFiAccessError
from io import BytesIO

api_logs_bp = Blueprint('api_logs', __name__)


def get_client():
    """获取 Access 客户端"""
    client = current_app.get_access_client()
    if client is None:
        return None, jsonify({'error': 'UniFi Access not configured', 'code': 'NOT_CONFIGURED'}), 503
    return client, None, None


@api_logs_bp.route('/logs', methods=['GET'])
def get_logs():
    """
    获取系统日志

    Query Parameters:
        topic: 日志主题 (all, door_openings, critical, updates, device_events, admin_activity, visitor)
        since: 开始时间戳
        until: 结束时间戳
        actor_id: 操作者 ID
        page: 页码 (默认 1)
        per_page: 每页数量 (默认 100)
    """
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    # 解析参数
    topic = request.args.get('topic', 'all')
    since = request.args.get('since', type=int)
    until = request.args.get('until', type=int)
    actor_id = request.args.get('actor_id')
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 100, type=int)

    # 限制每页数量
    if per_page > 1000:
        per_page = 1000

    try:
        result = client.get_logs(
            topic=topic,
            since=since,
            until=until,
            actor_id=actor_id,
            page_num=page,
            page_size=per_page
        )

        return jsonify({
            'logs': result.get('logs', []),
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': result.get('total', 0),
            },
            'filters': {
                'topic': topic,
                'since': since,
                'until': until,
                'actor_id': actor_id,
            }
        })
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        current_app.config['gateway_logger'].get_logger().error(f"Get logs error: {e}")
        return jsonify({'error': str(e)}), 500


@api_logs_bp.route('/logs/export', methods=['GET'])
def export_logs():
    """
    导出日志为 CSV

    Query Parameters:
        topic: 日志主题
        since: 开始时间戳
        until: 结束时间戳
        actor_id: 操作者 ID
    """
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    topic = request.args.get('topic', 'all')
    since = request.args.get('since', type=int)
    until = request.args.get('until', type=int)
    actor_id = request.args.get('actor_id')

    try:
        csv_data = client.export_logs(
            topic=topic,
            since=since,
            until=until,
            actor_id=actor_id
        )

        # 生成文件名
        timestamp = int(time.time())
        filename = f"access_logs_{topic}_{timestamp}.csv"

        return send_file(
            BytesIO(csv_data),
            mimetype='text/csv',
            as_attachment=True,
            download_name=filename
        )
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        current_app.config['gateway_logger'].get_logger().error(f"Export logs error: {e}")
        return jsonify({'error': str(e)}), 500


@api_logs_bp.route('/logs/door-openings', methods=['GET'])
def get_door_openings():
    """
    获取门禁开启记录（简化接口）

    Query Parameters:
        since: 开始时间（小时前，默认 24）
        door_id: 指定门 ID
        user_id: 指定用户 ID
    """
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    # 解析时间范围
    hours = request.args.get('since', 24, type=int)
    since = int(time.time()) - (hours * 3600)
    until = int(time.time())

    door_id = request.args.get('door_id')
    user_id = request.args.get('user_id')

    try:
        result = client.get_logs(
            topic='door_openings',
            since=since,
            until=until,
            actor_id=user_id,
            page_num=1,
            page_size=1000
        )

        logs = result.get('logs', [])

        # 如果指定了 door_id，进行过滤
        if door_id:
            logs = [log for log in logs if log.get('door_id') == door_id]

        return jsonify({
            'logs': logs,
            'count': len(logs),
            'time_range': {
                'since': since,
                'until': until,
                'hours': hours
            }
        })
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        current_app.config['gateway_logger'].get_logger().error(f"Get door openings error: {e}")
        return jsonify({'error': str(e)}), 500


@api_logs_bp.route('/logs/statistics', methods=['GET'])
def get_log_statistics():
    """
    获取日志统计

    Query Parameters:
        days: 统计天数（默认 7）
    """
    client, error_response, status_code = get_client()
    if error_response:
        return error_response, status_code

    days = request.args.get('days', 7, type=int)
    since = int(time.time()) - (days * 86400)
    until = int(time.time())

    try:
        # 获取门禁开启记录
        result = client.get_logs(
            topic='door_openings',
            since=since,
            until=until,
            page_num=1,
            page_size=1000
        )

        logs = result.get('logs', [])

        # 统计
        stats = {
            'total_openings': len(logs),
            'by_door': {},
            'by_user': {},
            'by_hour': {},
        }

        for log in logs:
            # 按门统计
            door_id = log.get('door_id', 'unknown')
            stats['by_door'][door_id] = stats['by_door'].get(door_id, 0) + 1

            # 按用户统计
            user_id = log.get('actor_id', 'unknown')
            stats['by_user'][user_id] = stats['by_user'].get(user_id, 0) + 1

            # 按小时统计
            timestamp = log.get('timestamp', 0)
            hour = time.strftime('%H', time.localtime(timestamp))
            stats['by_hour'][hour] = stats['by_hour'].get(hour, 0) + 1

        return jsonify({
            'statistics': stats,
            'time_range': {
                'days': days,
                'since': since,
                'until': until
            }
        })
    except UniFiAccessError as e:
        return jsonify({'error': str(e), 'code': e.code}), 400
    except Exception as e:
        current_app.config['gateway_logger'].get_logger().error(f"Get log statistics error: {e}")
        return jsonify({'error': str(e)}), 500
