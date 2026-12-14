from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, Response
from flask_login import login_required, current_user
from extensions import db
from models import User, Customer, CustomerRequest
from datetime import datetime
from sqlalchemy import func
from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side

customer_bp = Blueprint('customer', __name__, url_prefix='/customers')

# ---------- 辅助权限函数 ----------
def can_view_customer(customer):
    role = current_user.role
    if role == 'super_admin':
        return True
    if role == 'tech_1':
        return True
    if role == 'tech_2':
        return True
    if role == 'tech_3':
        return customer in current_user.participating_customers
    return False

def can_edit_customer_basic(customer):
    role = current_user.role
    if role == 'super_admin':
        return True
    if role == 'tech_1':
        return True
    if role == 'tech_2':
        return customer.assigned_to == current_user.id
    return False

def can_edit_financial(customer):
    return current_user.role == 'super_admin'

def can_delete_customer(customer):
    return current_user.role == 'super_admin'

# ---------- 客户列表 ----------
@customer_bp.route('/')
@login_required
def list_customers():
    role = current_user.role
    if role in ['super_admin', 'tech_1', 'tech_2']:
        customers = Customer.query.all()
    elif role == 'tech_3':
        customers = current_user.participating_customers
    else:
        customers = []
    return render_template('customer_list.html', customers=customers)

# ---------- 客户详情 ----------
@customer_bp.route('/<int:customer_id>')
@login_required
def view_customer(customer_id):
    customer = Customer.query.get_or_404(customer_id)
    if not can_view_customer(customer):
        abort(403)
    return render_template('customer_view.html', customer=customer)

# ---------- 新增客户（仅超级管理员和技术一级可直接新增）----------
@customer_bp.route('/add', methods=['GET', 'POST'])
@login_required
def add_customer():
    if current_user.role not in ['super_admin', 'tech_1']:
        abort(403)
    if request.method == 'POST':
        name = request.form.get('name')
        contact = request.form.get('contact')
        phone = request.form.get('phone')
        email = request.form.get('email')
        project_info = request.form.get('project_info')
        assigned_to = request.form.get('assigned_to')
        after_sale_notes = request.form.get('after_sale_notes')
        remarks = request.form.get('remarks')
        
        contract_amount = 0
        payment_progress = 0
        if current_user.role == 'super_admin':
            contract_amount = float(request.form.get('contract_amount') or 0)
            payment_progress = int(request.form.get('payment_progress') or 0)
        
        new_customer = Customer(
            name=name, contact=contact, phone=phone, email=email,
            project_info=project_info, after_sale_notes=after_sale_notes,
            remarks=remarks, assigned_to=int(assigned_to) if assigned_to else None,
            contract_amount=contract_amount, payment_progress=payment_progress
        )
        db.session.add(new_customer)
        db.session.commit()
        
        participant_ids = request.form.getlist('participants')
        if participant_ids:
            participants = User.query.filter(User.id.in_(participant_ids), User.role=='tech_3').all()
            new_customer.participants = participants
            db.session.commit()
        
        flash('客户添加成功', 'success')
        return redirect(url_for('customer.list_customers'))
    
    users = User.query.filter(User.role.in_(['tech_1', 'tech_2', 'tech_3'])).all()
    tech3_users = User.query.filter_by(role='tech_3').all()
    return render_template('customer_form.html', customer=None, users=users, tech3_users=tech3_users)

# ---------- 编辑客户 ----------
@customer_bp.route('/edit/<int:customer_id>', methods=['GET', 'POST'])
@login_required
def edit_customer(customer_id):
    customer = Customer.query.get_or_404(customer_id)
    if not can_edit_customer_basic(customer):
        abort(403)
    if request.method == 'POST':
        customer.name = request.form.get('name')
        customer.contact = request.form.get('contact')
        customer.phone = request.form.get('phone')
        customer.email = request.form.get('email')
        customer.project_info = request.form.get('project_info')
        customer.after_sale_notes = request.form.get('after_sale_notes')
        if current_user.role in ['super_admin', 'tech_1', 'tech_2']:
            customer.remarks = request.form.get('remarks')
        if current_user.role in ['super_admin', 'tech_1']:
            assigned_to = request.form.get('assigned_to')
            customer.assigned_to = int(assigned_to) if assigned_to else None
        if current_user.role == 'super_admin':
            customer.contract_amount = float(request.form.get('contract_amount') or 0)
            customer.payment_progress = int(request.form.get('payment_progress') or 0)
        if current_user.role in ['super_admin', 'tech_1']:
            participant_ids = request.form.getlist('participants')
            participants = User.query.filter(User.id.in_(participant_ids), User.role=='tech_3').all()
            customer.participants = participants
        db.session.commit()
        flash('客户信息已更新', 'success')
        return redirect(url_for('customer.list_customers'))
    
    users = User.query.filter(User.role.in_(['tech_1', 'tech_2', 'tech_3'])).all()
    tech3_users = User.query.filter_by(role='tech_3').all()
    return render_template('customer_form.html', customer=customer, users=users, tech3_users=tech3_users)

# ---------- 删除客户 ----------
@customer_bp.route('/delete/<int:customer_id>', methods=['POST'])
@login_required
def delete_customer(customer_id):
    customer = Customer.query.get_or_404(customer_id)
    if not can_delete_customer(customer):
        abort(403)
    db.session.delete(customer)
    db.session.commit()
    flash('客户已删除', 'success')
    return redirect(url_for('customer.list_customers'))

# ---------- 财务统计 ----------
@customer_bp.route('/finance/stats')
@login_required
def finance_stats():
    if current_user.role not in ['super_admin', 'tech_1']:
        abort(403)
    customers = Customer.query.all()
    total_contract = sum(float(c.contract_amount or 0) for c in customers)
    total_received = sum(float(c.contract_amount or 0) * (c.payment_progress or 0) / 100 for c in customers)
    total_unreceived = total_contract - total_received
    progress_groups = {'未开始 (0%)': 0, '进行中 (1%-99%)': 0, '已完成 (100%)': 0}
    for c in customers:
        prog = c.payment_progress or 0
        if prog == 0: progress_groups['未开始 (0%)'] += 1
        elif prog == 100: progress_groups['已完成 (100%)'] += 1
        else: progress_groups['进行中 (1%-99%)'] += 1
    return render_template('finance_stats.html', customers=customers,
                           total_contract=total_contract, total_received=total_received,
                           total_unreceived=total_unreceived, progress_groups=progress_groups)

@customer_bp.route('/finance/export')
@login_required
def export_finance_excel():
    if current_user.role not in ['super_admin', 'tech_1']:
        abort(403)
    customers = Customer.query.all()
    wb = Workbook()
    ws = wb.active
    ws.title = "客户台账及回款跟踪"
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="4F46E5", end_color="4F46E5", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center")
    thin_border = Border(left=Side(style='thin'), right=Side(style='thin'),
                         top=Side(style='thin'), bottom=Side(style='thin'))
    headers = ["ID", "客户名称", "联系人", "联系电话", "项目信息",
               "合同金额(元)", "付款进度(%)", "已回款金额(元)", "未回款金额(元)", "售后记录", "备注"]
    for col_idx, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.font = header_font; cell.fill = header_fill; cell.alignment = header_alignment; cell.border = thin_border
    for row_idx, c in enumerate(customers, 2):
        contract = float(c.contract_amount or 0); progress = c.payment_progress or 0
        received = contract * progress / 100; unreceived = contract - received
        row_data = [c.id, c.name, c.contact or '', c.phone or '', c.project_info or '',
                    contract, progress, received, unreceived, c.after_sale_notes or '', c.remarks or '']
        for col_idx, value in enumerate(row_data, 1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value); cell.border = thin_border
            if col_idx in [6,7,8,9]: cell.alignment = Alignment(horizontal='right')
    column_widths = [8,25,12,15,35,15,12,15,15,30,20]
    for i, w in enumerate(column_widths,1): ws.column_dimensions[chr(64+i)].width = w
    ws_sum = wb.create_sheet("汇总统计")
    ws_sum.merge_cells('A1:E1'); ws_sum['A1'] = "客户合同及回款汇总统计"
    ws_sum['A1'].font = Font(size=14,bold=True); ws_sum['A1'].alignment = Alignment(horizontal='center')
    total_contract = sum(float(c.contract_amount or 0) for c in customers)
    total_received = sum(float(c.contract_amount or 0) * (c.payment_progress or 0) / 100 for c in customers)
    total_unreceived = total_contract - total_received
    summary_data = [["总合同金额(元)", total_contract], ["已回款金额(元)", total_received],
                    ["未回款金额(元)", total_unreceived],
                    ["回款完成率(%)", round(total_received/total_contract*100,2) if total_contract else 0],
                    ["客户总数", len(customers)]]
    for idx, (label, val) in enumerate(summary_data, start=3):
        ws_sum.cell(row=idx, column=1, value=label).font = Font(bold=True)
        ws_sum.cell(row=idx, column=2, value=val)
    ws_sum.column_dimensions['A'].width = 20; ws_sum.column_dimensions['B'].width = 20
    output = BytesIO(); wb.save(output); output.seek(0)
    return Response(output, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                    headers={'Content-Disposition': 'attachment; filename=客户台账及回款跟踪.xlsx'})

# ========== 客户新增申请（行政/技术二级提交）==========
@customer_bp.route('/request/add', methods=['GET', 'POST'])
@login_required
def request_add_customer():
    if current_user.role not in ['admin_staff', 'tech_2']:
        abort(403)
    if request.method == 'POST':
        name = request.form.get('name')
        contact = request.form.get('contact')
        phone = request.form.get('phone')
        email = request.form.get('email')
        project_info = request.form.get('project_info')
        assigned_to = request.form.get('assigned_to')
        after_sale_notes = request.form.get('after_sale_notes')
        remarks = request.form.get('remarks')
        if not name:
            flash('客户名称不能为空', 'danger')
            return redirect(url_for('customer.request_add_customer'))
        req = CustomerRequest(
            requester_id=current_user.id,
            name=name, contact=contact, phone=phone, email=email,
            project_info=project_info, after_sale_notes=after_sale_notes,
            remarks=remarks,
            assigned_to=int(assigned_to) if assigned_to else None,
            status='pending'
        )
        db.session.add(req)
        db.session.commit()
        flash('客户新增申请已提交，等待审批', 'success')
        return redirect(url_for('customer.list_customers'))
    potential_owners = User.query.filter(User.role.in_(['tech_1', 'tech_2'])).all()
    return render_template('customer_request_form.html', owners=potential_owners)

@customer_bp.route('/request/pending')
@login_required
def pending_customer_requests():
    if current_user.role not in ['super_admin', 'tech_1']:
        abort(403)
    requests = CustomerRequest.query.filter_by(status='pending').order_by(CustomerRequest.created_at.desc()).all()
    return render_template('customer_pending_requests.html', requests=requests)

@customer_bp.route('/request/review/<int:req_id>', methods=['POST'])
@login_required
def review_customer_request(req_id):
    if current_user.role not in ['super_admin', 'tech_1']:
        abort(403)
    req = CustomerRequest.query.get_or_404(req_id)
    action = request.form.get('action')
    comment = request.form.get('review_comment')
    if action == 'approve':
        new_customer = Customer(
            name=req.name, contact=req.contact, phone=req.phone, email=req.email,
            project_info=req.project_info, after_sale_notes=req.after_sale_notes,
            remarks=req.remarks, assigned_to=req.assigned_to,
            contract_amount=0, payment_progress=0
        )
        db.session.add(new_customer)
        db.session.commit()
        req.status = 'approved'
        flash(f'客户 {req.name} 已创建', 'success')
    else:
        req.status = 'rejected'
        flash('申请已拒绝', 'danger')
    req.reviewed_by = current_user.id
    req.reviewed_at = datetime.now()
    req.review_comment = comment
    db.session.commit()
    return redirect(url_for('customer.pending_customer_requests'))