from flask import Blueprint, render_template
from flask_login import login_required, current_user
from models import Customer, Project, Bug
from extensions import db

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def index():
    return render_template('index.html')

@main_bp.route('/dashboard')
@login_required
def dashboard():
    role = current_user.role
    if role == 'super_admin':
        total_customers = Customer.query.count()
        total_projects = Project.query.count()
        total_bugs = Bug.query.filter(Bug.status != 'closed').count()
        total_revenue = db.session.query(db.func.sum(Customer.contract_amount)).scalar() or 0
    elif role == 'tech_1':
        total_customers = Customer.query.count()
        total_projects = Project.query.count()
        total_bugs = Bug.query.filter(Bug.status != 'closed').count()
        total_revenue = db.session.query(db.func.sum(Customer.contract_amount)).scalar() or 0
    elif role == 'tech_2':
        total_customers = Customer.query.count()
        total_projects = Project.query.filter_by(owner_id=current_user.id).count()
        total_bugs = Bug.query.join(Project).filter(
            Project.owner_id == current_user.id,
            Bug.status != 'closed'
        ).count()
        total_revenue = 0
    elif role == 'tech_3':
        total_customers = len(current_user.participating_customers)
        total_projects = len(current_user.participating_projects)
        total_bugs = Bug.query.filter(Bug.assignee_id == current_user.id, Bug.status != 'closed').count()
        total_revenue = 0
    else:  # admin_staff
        total_customers = total_projects = total_bugs = total_revenue = 0

    role_info = get_role_info(role)
    return render_template('dashboard.html',
                           user=current_user,
                           role_info=role_info,
                           total_customers=total_customers,
                           total_projects=total_projects,
                           total_bugs=total_bugs,
                           total_revenue=total_revenue)

def get_role_info(role):
    info = {
        'super_admin': {
            'title': '超级管理员',
            'desc': '全局统筹、技术兜底、项目终审、服务器与数据最高负责人',
            'skills': '全栈开发 + 架构设计 + 服务器运维 + 安全防护 + 项目全局统筹 + 业务决策兜底'
        },
        'tech_1': {
            'title': '技术一级',
            'desc': '技术团队带头人、项目总把控、疑难问题兜底、技术审核',
            'skills': '全栈深耕 + 项目管控 + 技术审核 + 疑难问题兜底 + 线上运维排错'
        },
        'tech_2': {
            'title': '技术二级',
            'desc': '核心业务开发、小组任务负责、常规问题处理',
            'skills': '核心业务全模块开发 + 独立联调 + 常规BUG闭环 + 小组任务落地'
        },
        'tech_3': {
            'title': '技术三级',
            'desc': '基础功能开发、辅助攻坚、代码编写、简单BUG修复',
            'skills': '基础功能开发 + 静态页面制作 + 简单BUG修复 + 辅助项目落地'
        },
        'admin_staff': {
            'title': '行政',
            'desc': '纯办公运维，专注团队行政、资产、考勤、审批管理',
            'skills': '办公软件操作 + 系统行政模块运维，无代码开发要求'
        }
    }
    return info.get(role, {})