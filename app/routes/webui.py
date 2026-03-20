"""
WebUI 路由
"""

import os
from functools import wraps
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify, current_app

webui_bp = Blueprint('webui', __name__)


def login_required(f):
    """登录验证装饰器"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('logged_in'):
            return redirect(url_for('webui.login'))
        return f(*args, **kwargs)
    return decorated_function


def get_config():
    """获取配置"""
    return current_app.config['gateway_config']


def get_logger():
    """获取日志记录器"""
    return current_app.config['gateway_logger'].get_logger()


@webui_bp.route('/')
def index():
    """首页 - 重定向到仪表盘"""
    return redirect(url_for('webui.dashboard'))


@webui_bp.route('/login', methods=['GET', 'POST'])
def login():
    """登录页面"""
    if session.get('logged_in'):
        return redirect(url_for('webui.dashboard'))

    config = get_config()

    # 首次安装，没有设置密码
    admin_password = config.get('security.admin_password', '')
    if not admin_password or admin_password == '':
        if request.method == 'POST':
            password = request.form.get('password')
            confirm = request.form.get('confirm_password')

            if not password:
                flash('请输入密码', 'error')
            elif password != confirm:
                flash('两次输入的密码不一致', 'error')
            else:
                # 保存密码
                config.set('security.admin_password', password)
                config.save()
                # 自动登录
                session['logged_in'] = True
                flash('初始密码已设置，登录成功', 'success')
                return redirect(url_for('webui.dashboard'))

        return render_template('setup.html')

    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        if (username == config.get('security.admin_username') and
            password == admin_password):
            session['logged_in'] = True
            return redirect(url_for('webui.dashboard'))
        else:
            flash('用户名或密码错误', 'error')

    return render_template('login.html')


@webui_bp.route('/logout')
def logout():
    """退出登录"""
    session.pop('logged_in', None)
    return redirect(url_for('webui.login'))


@webui_bp.route('/dashboard')
@login_required
def dashboard():
    """仪表盘"""
    config = get_config()

    # 获取 Access 连接状态
    client = current_app.get_access_client()
    access_status = {'connected': False, 'configured': False}
    doors = []
    users_count = 0

    access_config = config.to_dict().get('access', {})
    if access_config.get('host') and access_config.get('api_token'):
        access_status['configured'] = True
        if client:
            try:
                health = client.health_check()
                access_status.update(health)

                # 获取门列表
                doors = client.get_doors()

                # 获取用户数量
                users = client.get_users()
                users_count = len(users)
            except Exception as e:
                access_status['error'] = str(e)

    return render_template('dashboard.html',
                         access_status=access_status,
                         doors=doors,
                         users_count=users_count)


@webui_bp.route('/doors')
@login_required
def doors():
    """门禁管理"""
    client = current_app.get_access_client()
    doors_list = []
    error = None

    if client:
        try:
            doors_list = client.get_doors()
        except Exception as e:
            error = str(e)

    return render_template('doors.html', doors=doors_list, error=error)


@webui_bp.route('/users')
@login_required
def users():
    """用户管理"""
    client = current_app.get_access_client()
    users_list = []
    error = None

    if client:
        try:
            users_list = client.get_users()
        except Exception as e:
            error = str(e)

    return render_template('users.html', users=users_list, error=error)


@webui_bp.route('/logs')
@login_required
def logs():
    """日志查看"""
    log_manager = current_app.config['gateway_logger']

    # 获取日志统计
    stats = log_manager.get_log_stats()

    # 获取最近日志
    app_logs = log_manager.get_logs('app', 50)
    error_logs = log_manager.get_logs('error', 50)

    return render_template('logs.html',
                         stats=stats,
                         app_logs=app_logs,
                         error_logs=error_logs)


@webui_bp.route('/config')
@login_required
def config_page():
    """系统配置"""
    config = get_config()
    config_dict = config.to_dict()

    return render_template('config.html', config=config_dict)


@webui_bp.route('/docs')
def docs():
    """API 文档"""
    return render_template('docs.html')


@webui_bp.route('/import')
@login_required
def import_page():
    """批量导入页面"""
    return render_template('import.html')


# ==================== API 代理（用于 WebUI） ====================

@webui_bp.route('/api/proxy/doors/<door_id>/unlock', methods=['POST'])
@login_required
def proxy_unlock_door(door_id):
    """代理开锁请求"""
    client = current_app.get_access_client()
    if not client:
        return jsonify({'error': 'Not configured'}), 503

    try:
        result = client.unlock_door(door_id, actor_name='WebUI')
        return jsonify({'success': True, 'result': result})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@webui_bp.route('/api/proxy/logs/cleanup', methods=['POST'])
@login_required
def proxy_cleanup_logs():
    """代理日志清理"""
    log_manager = current_app.config['gateway_logger']

    try:
        result = log_manager.cleanup_old_logs()
        return jsonify({'success': True, 'result': result})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
