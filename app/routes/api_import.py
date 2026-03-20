"""
批量导入 API
支持从 CSV 文件批量导入用户
"""

import csv
import io
from flask import Blueprint, request, jsonify, current_app
from app.access_client import UniFiAccessError

api_import_bp = Blueprint('api_import', __name__)


@api_import_bp.route('/import/users', methods=['POST'])
def import_users():
    """
    批量导入用户

    请求格式: multipart/form-data
    - file: CSV 文件
    - skip_first_row: 是否跳过首行（表头）

    CSV 格式:
    姓,名,邮箱,工号,NFC卡号,PIN码
    张,三,zhangsan@example.com,10001,ABC123,123456
    李,四,lisi@example.com,10002,DEF456,654321
    """
    client = current_app.get_access_client()
    if client is None:
        return jsonify({'error': 'UniFi Access not configured', 'code': 'NOT_CONFIGURED'}), 503

    # 检查是否有文件
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    # 获取参数
    skip_first_row = request.form.get('skip_first_row', 'true').lower() == 'true'

    try:
        # 读取 CSV 文件
        stream = io.StringIO(file.stream.read().decode('utf-8'))
        reader = csv.reader(stream)

        results = {
            'success': [],
            'failed': [],
            'total': 0
        }

        for row_index, row in enumerate(reader):
            # 跳过首行（表头）
            if skip_first_row and row_index == 0:
                continue

            # 跳过空行
            if not row or len(row) < 2:
                continue

            results['total'] += 1

            try:
                # 解析行数据
                # 支持多种列顺序，优先按名称匹配
                user_data = parse_csv_row(row)

                if not user_data.get('first_name') or not user_data.get('last_name'):
                    results['failed'].append({
                        'row': row_index + 1,
                        'data': row,
                        'error': '姓和名不能为空'
                    })
                    continue

                # 创建用户
                user = client.create_user(
                    first_name=user_data['first_name'],
                    last_name=user_data['last_name'],
                    email=user_data.get('email'),
                    employee_number=user_data.get('employee_number')
                )

                user_id = user.get('id')

                # 分配 NFC 卡（如果提供）
                if user_id and user_data.get('nfc_card'):
                    try:
                        client.assign_nfc_card(user_id, user_data['nfc_card'])
                    except Exception as e:
                        current_app.config['gateway_logger'].get_logger().warning(
                            f"Failed to assign NFC card to user {user_id}: {e}"
                        )

                # 分配 PIN 码（如果提供）
                if user_id and user_data.get('pin_code'):
                    try:
                        client.assign_pin_code(user_id, user_data['pin_code'])
                    except Exception as e:
                        current_app.config['gateway_logger'].get_logger().warning(
                            f"Failed to assign PIN code to user {user_id}: {e}"
                        )

                results['success'].append({
                    'row': row_index + 1,
                    'user_id': user_id,
                    'name': f"{user_data['first_name']} {user_data['last_name']}"
                })

            except UniFiAccessError as e:
                results['failed'].append({
                    'row': row_index + 1,
                    'data': row,
                    'error': str(e),
                    'code': e.code
                })
            except Exception as e:
                results['failed'].append({
                    'row': row_index + 1,
                    'data': row,
                    'error': str(e)
                })

        return jsonify({
            'message': f'导入完成: {len(results["success"])} 成功, {len(results["failed"])} 失败',
            'results': results
        })

    except Exception as e:
        return jsonify({'error': f'Failed to process CSV: {str(e)}'}), 500


def parse_csv_row(row):
    """
    解析 CSV 行数据
    支持多种列顺序
    """
    result = {}

    # 如果列数 >= 6，按固定顺序解析
    if len(row) >= 6:
        result = {
            'last_name': row[0].strip(),      # 姓
            'first_name': row[1].strip(),     # 名
            'email': row[2].strip() or None,  # 邮箱
            'employee_number': row[3].strip() or None,  # 工号
            'nfc_card': row[4].strip() or None,  # NFC 卡号
            'pin_code': row[5].strip() or None,  # PIN 码
        }
    elif len(row) >= 4:
        # 最少需要：姓、名、邮箱、工号
        result = {
            'last_name': row[0].strip(),
            'first_name': row[1].strip(),
            'email': row[2].strip() or None,
            'employee_number': row[3].strip() or None,
        }
    elif len(row) >= 2:
        # 最少需要：姓、名
        result = {
            'last_name': row[0].strip(),
            'first_name': row[1].strip(),
        }

    return result


@api_import_bp.route('/import/users/template', methods=['GET'])
def download_template():
    """下载 CSV 导入模板"""
    output = io.StringIO()
    writer = csv.writer(output)

    # 写入表头
    writer.writerow(['姓', '名', '邮箱', '工号', 'NFC卡号', 'PIN码'])

    # 写入示例数据
    writer.writerow(['张', '三', 'zhangsan@example.com', '10001', 'ABC123', '123456'])
    writer.writerow(['李', '四', 'lisi@example.com', '10002', 'DEF456', '654321'])

    output.seek(0)

    from flask import Response
    return Response(
        output.getvalue(),
        mimetype='text/csv',
        headers={
            'Content-Disposition': 'attachment; filename=users_import_template.csv'
        }
    )
