from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user
from extensions import db
from models import User

user_bp = Blueprint('user', __name__, url_prefix='/users')

# ---------- 辅助权限函数 ----------
def can_view_user(target_user):
    role = current_user.role
    if role == 'super_admin' or role == 'tech_1':
        return True
    if role == 'tech_2':
        return target_user.id == current_user.id or target_user.role == 'tech_3'
    if role == 'tech_3':
        return target_user.id == current_user.id
    return False

def can_edit_user(target_user):
    return current_user.role == 'super_admin'

def can_delete_user(target_user):
    return current_user.role == 'super_admin' and target_user.id != current_user.id

# ---------- 用户列表 ----------
@user_bp.route('/')
@login_required
def list_users():
    role = current_user.role
    if role == 'super_admin' or role == 'tech_1':
        users = User.query.all()
    elif role == 'tech_2':
        users = User.query.filter(
            (User.id == current_user.id) | (User.role == 'tech_3')
        ).all()
    elif role == 'tech_3':
        users = [current_user]
    else:
        users = []
    return render_template('user_list.html', users=users)

# ---------- 添加用户 ----------
@user_bp.route('/add', methods=['GET', 'POST'])
@login_required
def add_user():
    if current_user.role != 'super_admin':
        abort(403)
    if request.method == 'POST':
        username = request.form.get('username')
        real_name = request.form.get('real_name')
        password = request.form.get('password')
        role = request.form.get('role')
        is_active = request.form.get('is_active') == 'on'
        
        if User.query.filter_by(username=username).first():
            flash('用户名已存在', 'danger')
            return redirect(url_for('user.add_user'))
        
        new_user = User(username=username, real_name=real_name, role=role, is_active=is_active)
        new_user.set_password(password)
        db.session.add(new_user)
        db.session.commit()
        flash(f'用户 {username} 添加成功', 'success')
        return redirect(url_for('user.list_users'))
    
    return render_template('user_form.html', user=None)

# ---------- 编辑用户 ----------
@user_bp.route('/edit/<int:user_id>', methods=['GET', 'POST'])
@login_required
def edit_user(user_id):
    if current_user.role != 'super_admin':
        abort(403)
    target = User.query.get_or_404(user_id)
    if request.method == 'POST':
        # 超级管理员可修改用户名
        new_username = request.form.get('username')
        if new_username and new_username != target.username:
            existing = User.query.filter_by(username=new_username).first()
            if existing:
                flash('用户名已存在，请换一个', 'danger')
                return redirect(url_for('user.edit_user', user_id=user_id))
            target.username = new_username
        
        target.real_name = request.form.get('real_name')
        target.role = request.form.get('role')
        target.is_active = request.form.get('is_active') == 'on'
        
        new_password = request.form.get('new_password')
        if new_password and new_password.strip():
            target.set_password(new_password)
            flash('密码已更新', 'info')
        
        db.session.commit()
        flash(f'用户 {target.username} 信息已更新', 'success')
        return redirect(url_for('user.list_users'))
    return render_template('user_form.html', user=target)

# ---------- 删除用户 ----------
@user_bp.route('/delete/<int:user_id>', methods=['POST'])
@login_required
def delete_user(user_id):
    if current_user.role != 'super_admin':
        abort(403)
    target = User.query.get_or_404(user_id)
    if target.id == current_user.id:
        flash('不能删除自己的账号', 'danger')
        return redirect(url_for('user.list_users'))
    db.session.delete(target)
    db.session.commit()
    flash(f'用户 {target.username} 已删除', 'success')
    return redirect(url_for('user.list_users'))

# ---------- 修改当前用户密码 ----------
@user_bp.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    if request.method == 'POST':
        old_password = request.form.get('old_password')
        new_password = request.form.get('new_password')
        confirm = request.form.get('confirm_password')
        
        if not current_user.check_password(old_password):
            flash('原密码错误', 'danger')
            return redirect(url_for('user.change_password'))
        if new_password != confirm:
            flash('两次输入的新密码不一致', 'danger')
            return redirect(url_for('user.change_password'))
        if len(new_password) < 4:
            flash('新密码长度至少4位', 'danger')
            return redirect(url_for('user.change_password'))
        
        current_user.set_password(new_password)
        db.session.commit()
        flash('密码修改成功，请重新登录', 'success')
        return redirect(url_for('auth.logout'))
    
    return render_template('change_password.html')