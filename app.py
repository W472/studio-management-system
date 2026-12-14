from flask import Flask, current_app
from flask_migrate import Migrate
from flask_login import current_user, LoginManager
from extensions import db, login_manager
from auth import init_admin
import os
import sys

def get_db_path():
    """获取可执行文件同目录下的数据库路径"""
    if getattr(sys, 'frozen', False):
        base_dir = os.path.dirname(sys.executable)
    else:
        base_dir = os.path.abspath('.')
    return os.path.join(base_dir, 'studio.db')

def create_app():
    app = Flask(__name__)

    # 基础配置
    app.config['SECRET_KEY'] = 'your-secret-key-change-in-production'
    app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{get_db_path()}'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    # 上传文件配置
    app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'uploads')
    app.config['ALLOWED_EXTENSIONS'] = {'pdf', 'png', 'jpg', 'jpeg', 'doc', 'docx'}
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    # 初始化扩展
    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'

    # 配置 Flask-Migrate
    migrate = Migrate(app, db)

    from models import User
    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    # 注册蓝图
    from auth import auth_bp
    from main import main_bp
    from user_manager import user_bp
    from customer import customer_bp
    from project import project_bp
    from time_tracking import time_bp
    from admin_staff import admin_bp

    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(main_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(customer_bp)
    app.register_blueprint(project_bp)
    app.register_blueprint(time_bp)
    app.register_blueprint(admin_bp)

    # 上下文处理器：向所有模板注入待审批项目数
    @app.context_processor
    def utility_processor():
        pending_project_count = 0
        if current_user.is_authenticated and current_user.role in ['super_admin', 'tech_1']:
            from models import ProjectRequest
            pending_project_count = ProjectRequest.query.filter_by(status='pending').count()
        return dict(pending_project_requests_count=pending_project_count)

    # 创建数据库表（如果不存在）并初始化管理员
    with app.app_context():
        db.create_all()
        init_admin()

    return app

if __name__ == '__main__':
    app = create_app()
    app.run(debug=True)