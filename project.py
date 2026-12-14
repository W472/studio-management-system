from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user
from extensions import db
from models import User, Customer, Project, Bug, ProjectRequest
from datetime import datetime

project_bp = Blueprint('project', __name__, url_prefix='/projects')

# ---------- 辅助权限函数 ----------
def can_view_project(project):
    role = current_user.role
    if role in ['super_admin', 'tech_1']:
        return True
    if role == 'tech_2':
        return True
    if role == 'tech_3':
        return project in current_user.participating_projects
    return False

def can_edit_project(project):
    role = current_user.role
    if role == 'super_admin':
        return True
    if role == 'tech_1':
        return True
    if role == 'tech_2' and project.owner_id == current_user.id:
        return True
    return False

def can_manage_bug(bug):
    role = current_user.role
    if role in ['super_admin', 'tech_1']:
        return True
    if role == 'tech_2' and bug.project.owner_id == current_user.id:
        return True
    if role == 'tech_3' and bug.assignee_id == current_user.id:
        return True
    return False

# ---------- 项目列表 ----------
@project_bp.route('/')
@login_required
def list_projects():
    role = current_user.role
    if role in ['super_admin', 'tech_1', 'tech_2']:
        projects = Project.query.all()
    else:  # tech_3
        projects = current_user.participating_projects
    return render_template('project_list.html', projects=projects)

# ---------- 项目详情 ----------
@project_bp.route('/<int:project_id>')
@login_required
def view_project(project_id):
    project = Project.query.get_or_404(project_id)
    if not can_view_project(project):
        abort(403)
    bugs = Bug.query.filter_by(project_id=project.id).all()
    return render_template('project_view.html', project=project, bugs=bugs)

# ---------- 直接立项（仅超级管理员和技术一级）----------
@project_bp.route('/add', methods=['GET', 'POST'])
@login_required
def add_project():
    if current_user.role not in ['super_admin', 'tech_1']:
        abort(403)
    if request.method == 'POST':
        name = request.form.get('name')
        customer_id = request.form.get('customer_id')
        description = request.form.get('description')
        planned_start = request.form.get('planned_start')
        planned_end = request.form.get('planned_end')
        owner_id = request.form.get('owner_id')
        progress = int(request.form.get('progress') or 0)
        actual_progress_notes = request.form.get('actual_progress_notes')
        
        project = Project(
            name=name,
            customer_id=customer_id,
            description=description,
            planned_start=datetime.strptime(planned_start, '%Y-%m-%d') if planned_start else None,
            planned_end=datetime.strptime(planned_end, '%Y-%m-%d') if planned_end else None,
            owner_id=owner_id,
            status='in_progress',
            progress=progress,
            actual_progress_notes=actual_progress_notes,
            created_by=current_user.id
        )
        db.session.add(project)
        db.session.commit()
        
        participant_ids = request.form.getlist('participants')
        if participant_ids:
            participants = User.query.filter(User.id.in_(participant_ids), User.role=='tech_3').all()
            project.participants = participants
            db.session.commit()
        
        flash(f'项目 {project.name} 已创建', 'success')
        return redirect(url_for('project.list_projects'))
    
    customers = Customer.query.all()
    potential_owners = User.query.filter(User.role.in_(['tech_2', 'tech_1'])).all()
    tech3_users = User.query.filter_by(role='tech_3').all()
    return render_template('project_form.html', project=None, customers=customers,
                           owners=potential_owners, tech3_users=tech3_users)

# ---------- 编辑项目 ----------
@project_bp.route('/edit/<int:project_id>', methods=['GET', 'POST'])
@login_required
def edit_project(project_id):
    project = Project.query.get_or_404(project_id)
    if not can_edit_project(project):
        abort(403)
    if request.method == 'POST':
        project.name = request.form.get('name')
        project.customer_id = request.form.get('customer_id')
        project.description = request.form.get('description')
        project.planned_start = datetime.strptime(request.form.get('planned_start'), '%Y-%m-%d') if request.form.get('planned_start') else None
        project.planned_end = datetime.strptime(request.form.get('planned_end'), '%Y-%m-%d') if request.form.get('planned_end') else None
        
        if current_user.role in ['super_admin', 'tech_1']:
            project.owner_id = request.form.get('owner_id')
        
        if current_user.role == 'tech_2' and project.owner_id == current_user.id:
            project.progress = int(request.form.get('progress') or 0)
            project.actual_progress_notes = request.form.get('actual_progress_notes')
        elif current_user.role in ['super_admin', 'tech_1']:
            project.progress = int(request.form.get('progress') or 0)
            project.actual_progress_notes = request.form.get('actual_progress_notes')
        
        if current_user.role in ['super_admin', 'tech_1']:
            participant_ids = request.form.getlist('participants')
            participants = User.query.filter(User.id.in_(participant_ids), User.role=='tech_3').all()
            project.participants = participants
        
        db.session.commit()
        flash('项目更新成功', 'success')
        return redirect(url_for('project.list_projects'))
    
    customers = Customer.query.all()
    potential_owners = User.query.filter(User.role.in_(['tech_2', 'tech_1'])).all()
    tech3_users = User.query.filter_by(role='tech_3').all()
    return render_template('project_form.html', project=project, customers=customers,
                           owners=potential_owners, tech3_users=tech3_users)

# ---------- 审批项目 ----------
@project_bp.route('/approve/<int:project_id>', methods=['POST'])
@login_required
def approve_project(project_id):
    if current_user.role != 'super_admin':
        abort(403)
    project = Project.query.get_or_404(project_id)
    project.status = 'in_progress'
    db.session.commit()
    flash(f'项目 {project.name} 已批准立项', 'success')
    return redirect(url_for('project.list_projects'))

# ---------- 强制结项 ----------
@project_bp.route('/close/<int:project_id>', methods=['POST'])
@login_required
def close_project(project_id):
    if current_user.role != 'super_admin':
        abort(403)
    project = Project.query.get_or_404(project_id)
    project.status = 'closed'
    db.session.commit()
    flash(f'项目 {project.name} 已强制结项', 'success')
    return redirect(url_for('project.list_projects'))

# ---------- 删除项目 ----------
@project_bp.route('/delete/<int:project_id>', methods=['POST'])
@login_required
def delete_project(project_id):
    if current_user.role != 'super_admin':
        abort(403)
    project = Project.query.get_or_404(project_id)
    db.session.delete(project)
    db.session.commit()
    flash('项目已删除', 'success')
    return redirect(url_for('project.list_projects'))

# ---------- Bug 管理 ----------
@project_bp.route('/<int:project_id>/bug/add', methods=['GET', 'POST'])
@login_required
def add_bug(project_id):
    project = Project.query.get_or_404(project_id)
    if not can_view_project(project):
        abort(403)
    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        priority = request.form.get('priority')
        assignee_id = request.form.get('assignee_id')
        bug = Bug(title=title, description=description, priority=priority,
                  project_id=project_id, reporter_id=current_user.id,
                  assignee_id=assignee_id if assignee_id else None, status='open')
        db.session.add(bug)
        db.session.commit()
        flash('Bug 已提交', 'success')
        return redirect(url_for('project.view_project', project_id=project_id))
    assignable_users = project.participants if project.participants else []
    return render_template('bug_form.html', project=project, assignable_users=assignable_users)

@project_bp.route('/bug/<int:bug_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_bug(bug_id):
    bug = Bug.query.get_or_404(bug_id)
    if not can_manage_bug(bug):
        abort(403)
    if request.method == 'POST':
        bug.title = request.form.get('title')
        bug.description = request.form.get('description')
        bug.priority = request.form.get('priority')
        bug.status = request.form.get('status')
        bug.assignee_id = request.form.get('assignee_id')
        bug.resolution_note = request.form.get('resolution_note')
        db.session.commit()
        flash('Bug 已更新', 'success')
        return redirect(url_for('project.view_project', project_id=bug.project_id))
    assignable_users = bug.project.participants if bug.project.participants else []
    return render_template('bug_form.html', bug=bug, project=bug.project, assignable_users=assignable_users)

@project_bp.route('/bug/<int:bug_id>/delete', methods=['POST'])
@login_required
def delete_bug(bug_id):
    bug = Bug.query.get_or_404(bug_id)
    if current_user.role not in ['super_admin', 'tech_1']:
        abort(403)
    project_id = bug.project_id
    db.session.delete(bug)
    db.session.commit()
    flash('Bug 已删除', 'success')
    return redirect(url_for('project.view_project', project_id=project_id))

# ---------- 项目立项申请（行政/技术二级提交）----------
@project_bp.route('/request/add', methods=['GET', 'POST'])
@login_required
def request_add_project():
    if current_user.role not in ['admin_staff', 'tech_2']:
        abort(403)
    if request.method == 'POST':
        name = request.form.get('name')
        customer_id = request.form.get('customer_id')
        description = request.form.get('description')
        planned_start = request.form.get('planned_start')
        planned_end = request.form.get('planned_end')
        owner_id = request.form.get('owner_id')
        participant_ids = request.form.getlist('participants')
        
        if not name or not customer_id:
            flash('项目名称和关联客户不能为空', 'danger')
            return redirect(url_for('project.request_add_project'))
        
        req = ProjectRequest(
            requester_id=current_user.id,
            name=name,
            customer_id=int(customer_id),
            description=description,
            planned_start=datetime.strptime(planned_start, '%Y-%m-%d').date() if planned_start else None,
            planned_end=datetime.strptime(planned_end, '%Y-%m-%d').date() if planned_end else None,
            owner_id=int(owner_id) if owner_id else None,
            participants=','.join(participant_ids) if participant_ids else None,
            status='pending'
        )
        db.session.add(req)
        db.session.commit()
        flash('项目立项申请已提交，等待审批', 'success')
        return redirect(url_for('project.list_projects'))
    
    customers = Customer.query.all()
    potential_owners = User.query.filter(User.role.in_(['tech_1', 'tech_2'])).all()
    tech3_users = User.query.filter_by(role='tech_3').all()
    return render_template('project_request_form.html', customers=customers, owners=potential_owners, tech3_users=tech3_users)

@project_bp.route('/request/pending')
@login_required
def pending_project_requests():
    if current_user.role not in ['super_admin', 'tech_1']:
        abort(403)
    requests = ProjectRequest.query.filter_by(status='pending').order_by(ProjectRequest.created_at.desc()).all()
    return render_template('project_pending_requests.html', requests=requests)

@project_bp.route('/request/review/<int:req_id>', methods=['POST'])
@login_required
def review_project_request(req_id):
    if current_user.role not in ['super_admin', 'tech_1']:
        abort(403)
    req = ProjectRequest.query.get_or_404(req_id)
    action = request.form.get('action')
    comment = request.form.get('review_comment')
    if action == 'approve':
        new_project = Project(
            name=req.name,
            customer_id=req.customer_id,
            description=req.description,
            planned_start=req.planned_start,
            planned_end=req.planned_end,
            owner_id=req.owner_id,
            status='in_progress',
            progress=0,
            created_by=req.requester_id
        )
        db.session.add(new_project)
        db.session.commit()
        if req.participants:
            p_ids = [int(x) for x in req.participants.split(',') if x]
            participants = User.query.filter(User.id.in_(p_ids), User.role=='tech_3').all()
            new_project.participants = participants
            db.session.commit()
        req.status = 'approved'
        flash(f'项目 {new_project.name} 已创建', 'success')
    else:
        req.status = 'rejected'
        flash('申请已拒绝', 'danger')
    req.reviewed_by = current_user.id
    req.reviewed_at = datetime.now()
    req.review_comment = comment
    db.session.commit()
    return redirect(url_for('project.pending_project_requests'))