"""
UniFi Access Gateway - Flask 主应用
"""

import os
import sys
from datetime import datetime
from functools import wraps

from flask import Flask, jsonify, request, session, redirect, url_for
from flask_cors import CORS

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import get_config
from app.logger import get_log_manager
from app.access_client import UniFiAccessClient, UniFiAccessError


def create_app(config_dir=None):
    """创建 Flask 应用"""

    # 初始化配置
    config = get_config(config_dir)

    # 初始化日志
    log_manager = get_log_manager(
        log_dir=os.path.join(os.path.dirname(os.path.dirname(__file__)), 'logs'),
        config=config.to_dict().get('logging', {})
    )
    logger = log_manager.get_logger()

    # 创建 Flask 应用
    app = Flask(__name__,
                template_folder=os.path.join(os.path.dirname(os.path.dirname(__file__)), 'webui', 'templates'),
                static_folder=os.path.join(os.path.dirname(os.path.dirname(__file__)), 'webui', 'static'))

    # 配置
    app.secret_key = config.get('server.secret_key')
    app.config['JSON_AS_ASCII'] = False
    app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB

    # 启用 CORS
    CORS(app, resources={
        r"/api/*": {
            "origins": "*",
            "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            "allow_headers": ["Content-Type", "Authorization"]
        }
    })

    # 存储全局对象
    app.config['gateway_config'] = config
    app.config['gateway_logger'] = log_manager
    app.config['access_client'] = None

    # 初始化 Access 客户端
    def get_access_client():
        """获取或创建 Access 客户端"""
        client = app.config.get('access_client')
        if client is None:
            access_config = config.to_dict().get('access', {})
            if access_config.get('host') and access_config.get('api_token'):
                try:
                    client = UniFiAccessClient(
                        host=access_config['host'],
                        api_token=access_config['api_token'],
                        port=access_config.get('port', 12445),
                        verify_ssl=access_config.get('verify_ssl', False),
                        timeout=access_config.get('timeout', 30)
                    )
                    app.config['access_client'] = client
                    logger.info(f"UniFi Access client initialized: {access_config['host']}")
                except Exception as e:
                    logger.error(f"Failed to initialize Access client: {e}")
        return client

    app.get_access_client = get_access_client

    # 登录验证装饰器
    def login_required(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not session.get('logged_in'):
                if request.is_json or request.path.startswith('/api/'):
                    return jsonify({'error': 'Unauthorized', 'code': 'UNAUTHORIZED'}), 401
                return redirect(url_for('login'))
            return f(*args, **kwargs)
        return decorated_function

    app.login_required = login_required

    # 错误处理
    @app.errorhandler(404)
    def not_found(error):
        if request.is_json or request.path.startswith('/api/'):
            return jsonify({'error': 'Not found', 'code': 'NOT_FOUND'}), 404
        return "页面不存在", 404

    @app.errorhandler(500)
    def internal_error(error):
        logger.error(f"Internal server error: {error}")
        if request.is_json or request.path.startswith('/api/'):
            return jsonify({'error': 'Internal server error', 'code': 'SERVER_ERROR'}), 500
        return "服务器内部错误", 500

    # 请求日志
    @app.before_request
    def log_request():
        if request.path.startswith('/static/'):
            return
        access_logger = log_manager.get_access_logger()
        access_logger.info(f"{request.method} {request.path} - {request.remote_addr}")

    # 注册蓝图
    from app.routes.webui import webui_bp
    from app.routes.api_doors import api_doors_bp
    from app.routes.api_users import api_users_bp
    from app.routes.api_logs import api_logs_bp
    from app.routes.api_system import api_system_bp
    from app.routes.api_import import api_import_bp
    from app.routes.api_docs import api_docs_bp
    from app.routes.webhooks import webhooks_bp

    app.register_blueprint(webui_bp)
    app.register_blueprint(api_doors_bp, url_prefix='/api/v1')
    app.register_blueprint(api_users_bp, url_prefix='/api/v1')
    app.register_blueprint(api_logs_bp, url_prefix='/api/v1')
    app.register_blueprint(api_system_bp, url_prefix='/api/v1')
    app.register_blueprint(api_import_bp, url_prefix='/api/v1')
    app.register_blueprint(api_docs_bp)
    app.register_blueprint(webhooks_bp, url_prefix='/webhooks')

    # API 健康检查
    @app.route('/health')
    def health_check():
        """服务健康检查"""
        client = get_access_client()
        access_status = {'connected': False}

        if client:
            try:
                health = client.health_check()
                access_status = health
            except Exception as e:
                access_status['error'] = str(e)

        return jsonify({
            'status': 'healthy',
            'timestamp': datetime.now().isoformat(),
            'version': '1.0.0',
            'access': access_status
        })

    # API 文档重定向
    @app.route('/api')
    def api_docs():
        """API 文档入口"""
        return redirect('/docs')

    logger.info("UniFi Access Gateway application created")
    return app


def run_app():
    """运行应用（用于开发）"""
    app = create_app()
    config = app.config['gateway_config']

    host = config.get('server.host', '0.0.0.0')
    port = config.get('server.port', 8886)
    debug = config.get('server.debug', False)

    print(f"Starting UniFi Access Gateway on http://{host}:{port}")
    app.run(host=host, port=port, debug=debug)


if __name__ == '__main__':
    run_app()
