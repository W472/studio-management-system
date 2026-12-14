from extensions import db
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from datetime import datetime

# ========== 多对多关联表 ==========
customer_participants = db.Table('customer_participants',
    db.Column('customer_id', db.Integer, db.ForeignKey('customer.id'), primary_key=True),
    db.Column('user_id', db.Integer, db.ForeignKey('user.id'), primary_key=True)
)

project_participants = db.Table('project_participants',
    db.Column('project_id', db.Integer, db.ForeignKey('project.id'), primary_key=True),
    db.Column('user_id', db.Integer, db.ForeignKey('user.id'), primary_key=True)
)

# ========== User 模型 ==========
class User(UserMixin, db.Model):
    __tablename__ = 'user'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    real_name = db.Column(db.String(64))
    role = db.Column(db.String(20), nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    group_leader_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    group_leader = db.relationship('User', remote_side=[id], backref='group_members')

    # 关系
    customers = db.relationship('Customer', backref='owner', foreign_keys='Customer.assigned_to')
    participating_customers = db.relationship('Customer', secondary=customer_participants, back_populates='participants')
    owned_projects = db.relationship('Project', backref='owner', foreign_keys='Project.owner_id')
    participating_projects = db.relationship('Project', secondary=project_participants, back_populates='participants')
    time_entries = db.relationship('TimeEntry', foreign_keys='TimeEntry.user_id', backref='user', lazy='dynamic')
    reviewed_entries = db.relationship('TimeEntry', foreign_keys='TimeEntry.reviewed_by', backref='reviewer')
    reported_bugs = db.relationship('Bug', foreign_keys='Bug.reporter_id', backref='reporter')
    assigned_bugs = db.relationship('Bug', foreign_keys='Bug.assignee_id', backref='assignee')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def get_role_display(self):
        roles = {
            'super_admin': '超级管理员',
            'tech_1': '技术一级',
            'tech_2': '技术二级',
            'tech_3': '技术三级',
            'admin_staff': '行政'
        }
        return roles.get(self.role, self.role)

# ========== Customer 模型 ==========
class Customer(db.Model):
    __tablename__ = 'customer'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    contact = db.Column(db.String(64))
    phone = db.Column(db.String(32))
    email = db.Column(db.String(64))
    project_info = db.Column(db.Text)
    contract_amount = db.Column(db.Numeric(10, 2), default=0.0)
    payment_progress = db.Column(db.Integer, default=0)
    after_sale_notes = db.Column(db.Text)
    remarks = db.Column(db.Text)
    assigned_to = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)

    participants = db.relationship('User', secondary=customer_participants, back_populates='participating_customers')
    projects = db.relationship('Project', backref='customer', lazy='dynamic')

# ========== Project 模型（无 project_code）==========
class Project(db.Model):
    __tablename__ = 'project'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    customer_id = db.Column(db.Integer, db.ForeignKey('customer.id'), nullable=False)
    description = db.Column(db.Text)
    status = db.Column(db.String(20), default='pending')
    progress = db.Column(db.Integer, default=0)
    planned_start = db.Column(db.Date)
    planned_end = db.Column(db.Date)
    actual_progress_notes = db.Column(db.Text)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)

    participants = db.relationship('User', secondary=project_participants, back_populates='participating_projects')
    time_entries = db.relationship('TimeEntry', backref='project', lazy='dynamic')
    bugs = db.relationship('Bug', backref='project', lazy='dynamic')

# ========== Bug 模型 ==========
class Bug(db.Model):
    __tablename__ = 'bug'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(128), nullable=False)
    description = db.Column(db.Text)
    priority = db.Column(db.String(20), default='medium')
    status = db.Column(db.String(20), default='open')
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    reporter_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    assignee_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    resolution_note = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)

# ========== TimeEntry 模型 ==========
class TimeEntry(db.Model):
    __tablename__ = 'time_entry'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    hours = db.Column(db.Numeric(5, 1), nullable=False)
    description = db.Column(db.Text)
    status = db.Column(db.String(20), default='pending')
    submitted_at = db.Column(db.DateTime, default=datetime.now)
    reviewed_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    review_comment = db.Column(db.Text)

# ========== 行政模块模型 ==========
# ... 以下为行政模块模型（不变）...
class Tech3ManagementRequest(db.Model):
    __tablename__ = 'tech3_management_request'
    id = db.Column(db.Integer, primary_key=True)
    requester_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    target_user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    action = db.Column(db.String(20), nullable=False)
    new_data = db.Column(db.Text)
    status = db.Column(db.String(20), default='pending')
    reason = db.Column(db.Text)
    reviewed_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    reviewed_at = db.Column(db.DateTime)
    review_comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.now)

    requester = db.relationship('User', foreign_keys=[requester_id], backref='tech3_requests')
    target_user = db.relationship('User', foreign_keys=[target_user_id], backref='tech3_management')
    reviewer = db.relationship('User', foreign_keys=[reviewed_by])

class Attendance(db.Model):
    __tablename__ = 'attendance'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    check_in = db.Column(db.DateTime)
    check_out = db.Column(db.DateTime)
    status = db.Column(db.String(20), default='present')
    note = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)

    user = db.relationship('User', backref='attendances')

class ApprovalRequest(db.Model):
    __tablename__ = 'approval_request'
    id = db.Column(db.Integer, primary_key=True)
    requester_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    request_type = db.Column(db.String(20), nullable=False)
    title = db.Column(db.String(128), nullable=False)
    content = db.Column(db.Text)
    amount = db.Column(db.Numeric(10, 2), default=0.0)
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    status = db.Column(db.String(20), default='pending')
    approver_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    approved_at = db.Column(db.DateTime)
    rejection_reason = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.now)

    requester = db.relationship('User', foreign_keys=[requester_id], backref='approvals')
    approver = db.relationship('User', foreign_keys=[approver_id])

class CustomerRequest(db.Model):
    __tablename__ = 'customer_request'
    id = db.Column(db.Integer, primary_key=True)
    requester_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    name = db.Column(db.String(128), nullable=False)
    contact = db.Column(db.String(64))
    phone = db.Column(db.String(32))
    email = db.Column(db.String(64))
    project_info = db.Column(db.Text)
    after_sale_notes = db.Column(db.Text)
    remarks = db.Column(db.Text)
    assigned_to = db.Column(db.Integer, db.ForeignKey('user.id'))
    status = db.Column(db.String(20), default='pending')
    reviewed_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    reviewed_at = db.Column(db.DateTime)
    review_comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.now)

    requester = db.relationship('User', foreign_keys=[requester_id], backref='customer_requests')
    reviewer = db.relationship('User', foreign_keys=[reviewed_by])

class ProjectRequest(db.Model):
    __tablename__ = 'project_request'
    id = db.Column(db.Integer, primary_key=True)
    requester_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    name = db.Column(db.String(128), nullable=False)
    customer_id = db.Column(db.Integer, db.ForeignKey('customer.id'), nullable=False)
    description = db.Column(db.Text)
    planned_start = db.Column(db.Date)
    planned_end = db.Column(db.Date)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    participants = db.Column(db.Text)
    status = db.Column(db.String(20), default='pending')
    reviewed_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    reviewed_at = db.Column(db.DateTime)
    review_comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.now)

    requester = db.relationship('User', foreign_keys=[requester_id], backref='project_requests')
    reviewer = db.relationship('User', foreign_keys=[reviewed_by])
    customer = db.relationship('Customer')