from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, json
from flask_login import login_required, current_user
from extensions import db
from models import User, Tech3ManagementRequest, Attendance, ApprovalRequest
from datetime import datetime, date

admin_bp = Blueprint('admin_staff', __name__, url_prefix='/admin_staff')

# 权限检查：只有行政可访问
def require_admin_staff():
    if current_user.role != 'admin_staff':
        abort(403)

# ========== 技术三级人员管理（通过审批）==========
@admin_bp.route('/tech3/list')
@login_required
def tech3_list():
    require_admin_staff()
    tech3_users = User.query.filter_by(role='tech_3').all()
    # 获取待审批的管理请求
    pending_requests = Tech3ManagementRequest.query.filter_by(status='pending').all()
    return render_template('admin_tech3_list.html', tech3_users=tech3_users, pending_requests=pending_requests)

@admin_bp.route('/tech3/request_add', methods=['GET', 'POST'])
@login_required
def request_add_tech3():
    require_admin_staff()
    if request.method == 'POST':
        username = request.form.get('username')
        real_name = request.form.get('real_name')
        password = request.form.get('password')
        reason = request.form.get('reason')
        if not username or not password:
            flash('用户名和密码不能为空', 'danger')
            return redirect(url_for('admin_staff.tech3_list'))
        # 检查用户名是否已存在
        if User.query.filter_by(username=username).first():
            flash('用户名已存在', 'danger')
            return redirect(url_for('admin_staff.tech3_list'))
        # 创建审批请求，new_data 存储新用户信息（不存密码明文）
        new_data = {'username': username, 'real_name': real_name, 'role': 'tech_3'}
        req = Tech3ManagementRequest(
            requester_id=current_user.id,
            target_user_id=0,  # 新增时暂为0，审批通过后创建
            action='add',
            new_data=json.dumps(new_data, ensure_ascii=False),
            reason=reason,
            status='pending'
        )
        db.session.add(req)
        db.session.commit()
        flash('申请已提交，等待技术一级或超级管理员审批', 'success')
        return redirect(url_for('admin_staff.tech3_list'))
    return render_template('admin_tech3_request_form.html', action='add')

@admin_bp.route('/tech3/request_edit/<int:user_id>', methods=['GET', 'POST'])
@login_required
def request_edit_tech3(user_id):
    require_admin_staff()
    target = User.query.get_or_404(user_id)
    if target.role != 'tech_3':
        abort(400)
    if request.method == 'POST':
        real_name = request.form.get('real_name')
        reason = request.form.get('reason')
        new_data = {'real_name': real_name}
        req = Tech3ManagementRequest(
            requester_id=current_user.id,
            target_user_id=target.id,
            action='edit',
            new_data=json.dumps(new_data, ensure_ascii=False),
            reason=reason,
            status='pending'
        )
        db.session.add(req)
        db.session.commit()
        flash('修改申请已提交，等待审批', 'success')
        return redirect(url_for('admin_staff.tech3_list'))
    return render_template('admin_tech3_request_form.html', action='edit', user=target)

@admin_bp.route('/tech3/request_delete/<int:user_id>', methods=['POST'])
@login_required
def request_delete_tech3(user_id):
    require_admin_staff()
    target = User.query.get_or_404(user_id)
    if target.role != 'tech_3':
        abort(400)
    reason = request.form.get('reason')
    req = Tech3ManagementRequest(
        requester_id=current_user.id,
        target_user_id=target.id,
        action='delete',
        reason=reason,
        status='pending'
    )
    db.session.add(req)
    db.session.commit()
    flash('删除申请已提交，等待审批', 'success')
    return redirect(url_for('admin_staff.tech3_list'))

# ========== 审批流：技术一级/超级管理员查看待审批管理请求 ==========
@admin_bp.route('/pending_requests')
@login_required
def pending_requests():
    if current_user.role not in ['super_admin', 'tech_1']:
        abort(403)
    requests = Tech3ManagementRequest.query.filter_by(status='pending').all()
    return render_template('admin_pending_requests.html', requests=requests)

@admin_bp.route('/review_request/<int:req_id>', methods=['POST'])
@login_required
def review_request(req_id):
    if current_user.role not in ['super_admin', 'tech_1']:
        abort(403)
    req = Tech3ManagementRequest.query.get_or_404(req_id)
    action = request.form.get('action')
    comment = request.form.get('review_comment')
    if action == 'approve':
        if req.action == 'add':
            data = json.loads(req.new_data)
            new_user = User(
                username=data['username'],
                real_name=data.get('real_name', ''),
                role='tech_3',
                is_active=True
            )
            new_user.set_password(request.form.get('temp_password', '123456'))  # 默认密码需前端传
            db.session.add(new_user)
            db.session.commit()
        elif req.action == 'edit':
            target = User.query.get(req.target_user_id)
            data = json.loads(req.new_data)
            if 'real_name' in data:
                target.real_name = data['real_name']
            db.session.commit()
        elif req.action == 'delete':
            target = User.query.get(req.target_user_id)
            db.session.delete(target)
            db.session.commit()
        req.status = 'approved'
        flash('申请已批准', 'success')
    else:
        req.status = 'rejected'
        flash('申请已拒绝', 'danger')
    req.reviewed_by = current_user.id
    req.reviewed_at = datetime.now()
    req.review_comment = comment
    db.session.commit()
    return redirect(url_for('admin_staff.pending_requests'))

# ========== 考勤统计 ==========
@admin_bp.route('/attendance')
@login_required
def attendance_dashboard():
    require_admin_staff()
    # 简单考勤统计：本月出勤率（示例）
    today = date.today()
    first_day = date(today.year, today.month, 1)
    users = User.query.filter(User.role.in_(['tech_1', 'tech_2', 'tech_3'])).all()
    stats = {}
    for u in users:
        records = Attendance.query.filter(
            Attendance.user_id == u.id,
            Attendance.date >= first_day,
            Attendance.date <= today
        ).all()
        total = len(records)
        present = sum(1 for r in records if r.status == 'present')
        stats[u.id] = {'name': u.real_name or u.username, 'total': total, 'present': present}
    return render_template('admin_attendance.html', stats=stats)

@admin_bp.route('/attendance/checkin', methods=['POST'])
@login_required
def check_in():
    # 技术三级以上可自己打卡？行政可代打卡？简化：仅行政可记录
    require_admin_staff()
    user_id = request.form.get('user_id')
    action = request.form.get('action')  # 'in' or 'out'
    today = date.today()
    record = Attendance.query.filter_by(user_id=user_id, date=today).first()
    if not record:
        record = Attendance(user_id=user_id, date=today, status='present')
        db.session.add(record)
    now = datetime.now()
    if action == 'in':
        record.check_in = now
    else:
        record.check_out = now
    db.session.commit()
    flash('打卡记录已更新', 'success')
    return redirect(url_for('admin_staff.attendance_dashboard'))

# ========== 审批流转（请假/报销/领用）==========
@admin_bp.route('/approval/list')
@login_required
def approval_list():
    require_admin_staff()
    # 行政查看所有审批申请
    approvals = ApprovalRequest.query.order_by(ApprovalRequest.created_at.desc()).all()
    return render_template('admin_approval_list.html', approvals=approvals)

@admin_bp.route('/approval/create', methods=['GET', 'POST'])
@login_required
def create_approval():
    require_admin_staff()
    if request.method == 'POST':
        req_type = request.form.get('request_type')
        title = request.form.get('title')
        content = request.form.get('content')
        amount = request.form.get('amount') or 0
        start_date = request.form.get('start_date')
        end_date = request.form.get('end_date')
        # 提交申请，状态 pending，审批人暂为空，或指定技术一级
        approver_id = None  # 可让系统自动找技术一级
        # 简单：找第一个 tech_1
        tech1 = User.query.filter_by(role='tech_1').first()
        if tech1:
            approver_id = tech1.id
        approval = ApprovalRequest(
            requester_id=current_user.id,
            request_type=req_type,
            title=title,
            content=content,
            amount=float(amount) if amount else 0,
            start_date=datetime.strptime(start_date, '%Y-%m-%d').date() if start_date else None,
            end_date=datetime.strptime(end_date, '%Y-%m-%d').date() if end_date else None,
            approver_id=approver_id,
            status='pending'
        )
        db.session.add(approval)
        db.session.commit()
        flash('审批申请已提交', 'success')
        return redirect(url_for('admin_staff.approval_list'))
    return render_template('admin_approval_form.html')

@admin_bp.route('/approval/review/<int:aid>', methods=['POST'])
@login_required
def review_approval(aid):
    # 技术一级或超级管理员可审批
    if current_user.role not in ['super_admin', 'tech_1']:
        abort(403)
    approval = ApprovalRequest.query.get_or_404(aid)
    action = request.form.get('action')
    reason = request.form.get('rejection_reason')
    if action == 'approve':
        approval.status = 'approved'
        flash('已批准', 'success')
    else:
        approval.status = 'rejected'
        approval.rejection_reason = reason
        flash('已拒绝', 'danger')
    approval.approved_at = datetime.now()
    approval.approver_id = current_user.id
    db.session.commit()
    return redirect(url_for('admin_staff.approval_list'))

# ========== 需要审批的列表（技术一级/超级管理员查看）==========
@admin_bp.route('/approval/pending')
@login_required
def pending_approvals():
    if current_user.role not in ['super_admin', 'tech_1']:
        abort(403)
    pending = ApprovalRequest.query.filter_by(status='pending').all()
    return render_template('admin_pending_approvals.html', pending=pending)