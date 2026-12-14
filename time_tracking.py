from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, Response
from flask_login import login_required, current_user
from extensions import db
from models import User, Project, TimeEntry
from datetime import datetime
import csv
from io import StringIO

# 定义蓝图变量（必须导出）
time_bp = Blueprint('time', __name__, url_prefix='/time')

# ---------- 辅助函数 ----------
def can_view_all_entries():
    return current_user.role in ['super_admin', 'tech_1']

def can_review_entries():
    return current_user.role in ['super_admin', 'tech_1']

def get_visible_entries():
    if current_user.role in ['super_admin', 'tech_1']:
        return TimeEntry.query
    if current_user.role == 'tech_2':
        # 查看自己的 + 组员（group_leader_id == current_user.id 的技术三级）
        subquery = User.query.filter(
            User.group_leader_id == current_user.id,
            User.role == 'tech_3'
        ).with_entities(User.id)
        return TimeEntry.query.filter(
            (TimeEntry.user_id == current_user.id) | (TimeEntry.user_id.in_(subquery))
        )
    return TimeEntry.query.filter(False)  # 其他角色无数据

# ---------- 工时列表 ----------
@time_bp.route('/')
@login_required
def list_entries():
    if current_user.role == 'tech_3':
        abort(403)
    entries = get_visible_entries().order_by(TimeEntry.date.desc()).all()
    return render_template('time_list.html', entries=entries)

# ---------- 填报工时 ----------
@time_bp.route('/add', methods=['GET', 'POST'])
@login_required
def add_entry():
    if current_user.role == 'tech_3':
        abort(403)
    if request.method == 'POST':
        project_id = request.form.get('project_id')
        date_str = request.form.get('date')
        hours = request.form.get('hours')
        description = request.form.get('description')
        if not project_id or not date_str or not hours:
            flash('请填写完整信息', 'danger')
            return redirect(url_for('time.add_entry'))
        try:
            entry_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            hours_val = float(hours)
            if hours_val <= 0 or hours_val > 24:
                raise ValueError
        except:
            flash('日期或工时格式错误', 'danger')
            return redirect(url_for('time.add_entry'))
        
        entry = TimeEntry(
            user_id=current_user.id,
            project_id=int(project_id),
            date=entry_date,
            hours=hours_val,
            description=description,
            status='pending'
        )
        db.session.add(entry)
        db.session.commit()
        flash('工时提交成功，等待审核', 'success')
        return redirect(url_for('time.list_entries'))
    
    # 获取可选项目
    if current_user.role in ['super_admin', 'tech_1']:
        projects = Project.query.all()
    elif current_user.role == 'tech_2':
        projects = Project.query.filter_by(owner_id=current_user.id).all()
    else:
        projects = []
    return render_template('time_form.html', projects=projects, entry=None)

# ---------- 编辑工时 ----------
@time_bp.route('/edit/<int:entry_id>', methods=['GET', 'POST'])
@login_required
def edit_entry(entry_id):
    entry = TimeEntry.query.get_or_404(entry_id)
    if not (current_user.role in ['super_admin', 'tech_1'] or (entry.user_id == current_user.id and entry.status == 'pending')):
        abort(403)
    if request.method == 'POST':
        entry.project_id = int(request.form.get('project_id'))
        entry.date = datetime.strptime(request.form.get('date'), '%Y-%m-%d').date()
        entry.hours = float(request.form.get('hours'))
        entry.description = request.form.get('description')
        if current_user.role in ['super_admin', 'tech_1']:
            new_status = request.form.get('status')
            if new_status in ['pending', 'approved', 'rejected']:
                entry.status = new_status
                if new_status != 'pending':
                    entry.reviewed_by = current_user.id
                    entry.reviewed_at = datetime.now()
                    entry.review_comment = request.form.get('review_comment')
        db.session.commit()
        flash('工时记录已更新', 'success')
        return redirect(url_for('time.list_entries'))
    
    if current_user.role in ['super_admin', 'tech_1']:
        projects = Project.query.all()
    else:
        projects = Project.query.filter_by(owner_id=current_user.id).all()
    return render_template('time_form.html', projects=projects, entry=entry)

# ---------- 删除工时 ----------
@time_bp.route('/delete/<int:entry_id>', methods=['POST'])
@login_required
def delete_entry(entry_id):
    if current_user.role not in ['super_admin', 'tech_1']:
        abort(403)
    entry = TimeEntry.query.get_or_404(entry_id)
    db.session.delete(entry)
    db.session.commit()
    flash('工时记录已删除', 'success')
    return redirect(url_for('time.list_entries'))

# ---------- 审核工时 ----------
@time_bp.route('/review/<int:entry_id>', methods=['POST'])
@login_required
def review_entry(entry_id):
    if not can_review_entries():
        abort(403)
    entry = TimeEntry.query.get_or_404(entry_id)
    action = request.form.get('action')
    if action == 'approve':
        entry.status = 'approved'
    elif action == 'reject':
        entry.status = 'rejected'
    else:
        flash('无效操作', 'danger')
        return redirect(url_for('time.list_entries'))
    entry.reviewed_by = current_user.id
    entry.reviewed_at = datetime.now()
    entry.review_comment = request.form.get('review_comment')
    db.session.commit()
    flash(f'工时已{("批准" if action=="approve" else "驳回")}', 'success')
    return redirect(url_for('time.list_entries'))

# ---------- 导出CSV ----------
@time_bp.route('/export')
@login_required
def export_report():
    if current_user.role not in ['super_admin', 'tech_1']:
        abort(403)
    entries = get_visible_entries().all()
    si = StringIO()
    cw = csv.writer(si)
    cw.writerow(['用户', '项目', '日期', '工时', '描述', '状态', '审核人', '审核时间'])
    for e in entries:
        reviewer_name = ''
        if e.reviewed_by:
            reviewer = User.query.get(e.reviewed_by)
            reviewer_name = reviewer.real_name or reviewer.username if reviewer else ''
        cw.writerow([
            e.user.real_name or e.user.username,
            e.project.name,
            e.date,
            float(e.hours),
            e.description or '',
            e.status,
            reviewer_name,
            e.reviewed_at.strftime('%Y-%m-%d %H:%M') if e.reviewed_at else ''
        ])
    output = si.getvalue()
    si.close()
    response = Response(output, mimetype='text/csv')
    response.headers['Content-Disposition'] = 'attachment; filename=time_report.csv'
    return response

# ---------- 成本统计 ----------
@time_bp.route('/cost')
@login_required
def cost_dashboard():
    if current_user.role not in ['super_admin', 'tech_1']:
        abort(403)
    hourly_rate = 100
    from sqlalchemy import func
    project_stats = db.session.query(
        Project.id, Project.name,
        func.sum(TimeEntry.hours).label('total_hours'),
        func.sum(TimeEntry.hours * hourly_rate).label('total_cost')
    ).join(TimeEntry, TimeEntry.project_id == Project.id)\
     .filter(TimeEntry.status == 'approved')\
     .group_by(Project.id).all()
    total_hours = sum([stat.total_hours for stat in project_stats]) if project_stats else 0
    total_cost = total_hours * hourly_rate
    return render_template('time_cost.html', stats=project_stats, total_hours=total_hours, total_cost=total_cost)