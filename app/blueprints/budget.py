from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_required, current_user
from datetime import datetime
from app import db
from app.models import Budget, Expense, Competition, Referee, Facility

budget = Blueprint('budget', __name__)

@budget.route('/')
@login_required
def list():
    status = request.args.get('status')
    query = Budget.query
    
    if status:
        query = query.filter_by(status=status)
    
    if not current_user.has_role('admin'):
        query = query.join(Competition).filter(
            Competition.created_by == current_user.id
        )
    
    budgets = query.order_by(Budget.created_at.desc()).all()
    
    return render_template('budget/list.html', budgets=budgets)

@budget.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    if request.method == 'POST':
        competition_id = request.form.get('competition_id', type=int)
        budget_type = request.form.get('budget_type')
        name = request.form.get('name')
        total_amount = request.form.get('total_amount', type=float)
        
        if total_amount <= 0:
            flash('预算金额必须大于0', 'danger')
            return redirect(url_for('budget.create'))
        
        budget = Budget(
            competition_id=competition_id,
            budget_type=budget_type,
            name=name,
            description=request.form.get('description'),
            total_amount=total_amount,
            remaining_amount=total_amount,
            status='pending',
            created_by=current_user.id
        )
        
        db.session.add(budget)
        db.session.commit()
        
        flash('预算创建成功！', 'success')
        return redirect(url_for('budget.detail', id=budget.id))
    
    competitions = Competition.query.filter(
        Competition.status.in_(['approved', 'scheduled', 'ongoing'])
    ).all()
    
    return render_template('budget/form.html', 
                           budget=None, 
                           competitions=competitions,
                           action='create')

@budget.route('/<int:id>')
@login_required
def detail(id):
    budget = Budget.query.get_or_404(id)
    expenses = Expense.query.filter_by(budget_id=id).order_by(Expense.created_at.desc()).all()
    
    return render_template('budget/detail.html', budget=budget, expenses=expenses)

@budget.route('/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit(id):
    budget = Budget.query.get_or_404(id)
    
    if budget.status not in ['pending', 'approved']:
        flash('当前状态不允许编辑预算', 'danger')
        return redirect(url_for('budget.detail', id=id))
    
    if request.method == 'POST':
        budget.name = request.form.get('name')
        budget.budget_type = request.form.get('budget_type')
        budget.description = request.form.get('description')
        
        new_total = request.form.get('total_amount', type=float)
        if new_total != budget.total_amount:
            used = budget.used_amount + budget.frozen_amount
            if new_total < used:
                flash(f'新预算金额不能小于已使用金额 {used}', 'danger')
                return redirect(url_for('budget.edit', id=id))
            
            budget.remaining_amount = new_total - used
            budget.total_amount = new_total
        
        db.session.commit()
        flash('预算更新成功！', 'success')
        return redirect(url_for('budget.detail', id=id))
    
    competitions = Competition.query.filter(
        Competition.status.in_(['approved', 'scheduled', 'ongoing'])
    ).all()
    
    return render_template('budget/form.html', 
                           budget=budget, 
                           competitions=competitions,
                           action='edit')

@budget.route('/<int:id>/approve', methods=['POST'])
@login_required
def approve(id):
    if not current_user.has_role('admin'):
        flash('只有管理员可以审批预算', 'danger')
        return redirect(url_for('budget.list'))
    
    budget = Budget.query.get_or_404(id)
    
    if budget.status != 'pending':
        flash('只能审批待审批的预算', 'danger')
        return redirect(url_for('budget.detail', id=id))
    
    budget.status = 'approved'
    budget.approved_by = current_user.id
    budget.approved_at = datetime.utcnow()
    
    db.session.commit()
    
    flash('预算已批准！', 'success')
    return redirect(url_for('budget.detail', id=id))

@budget.route('/<int:id>/freeze-venue', methods=['POST'])
@login_required
def freeze_venue(id):
    budget = Budget.query.get_or_404(id)
    
    if budget.status not in ['approved', 'frozen', 'partially_used']:
        flash('当前预算状态不允许冻结费用', 'danger')
        return redirect(url_for('budget.detail', id=id))
    
    facility_id = request.form.get('facility_id', type=int)
    hours = request.form.get('hours', type=float)
    
    facility = Facility.query.get(facility_id)
    if not facility:
        flash('场地不存在', 'danger')
        return redirect(url_for('budget.detail', id=id))
    
    amount = facility.hourly_rate * hours
    
    success, message = budget.freeze(amount)
    if not success:
        flash(message, 'danger')
        return redirect(url_for('budget.detail', id=id))
    
    flash(f'场地费用已冻结：¥{amount:.2f}', 'success')
    return redirect(url_for('budget.detail', id=id))

@budget.route('/<int:id>/freeze-referee', methods=['POST'])
@login_required
def freeze_referee(id):
    budget = Budget.query.get_or_404(id)
    
    if budget.status not in ['approved', 'frozen', 'partially_used']:
        flash('当前预算状态不允许冻结费用', 'danger')
        return redirect(url_for('budget.detail', id=id))
    
    referee_id = request.form.get('referee_id', type=int)
    days = request.form.get('days', type=float)
    
    referee = Referee.query.get(referee_id)
    if not referee:
        flash('裁判不存在', 'danger')
        return redirect(url_for('budget.detail', id=id))
    
    amount = referee.daily_rate * days
    
    success, message = budget.freeze(amount)
    if not success:
        flash(message, 'danger')
        return redirect(url_for('budget.detail', id=id))
    
    flash(f'裁判费用已冻结：¥{amount:.2f}', 'success')
    return redirect(url_for('budget.detail', id=id))

@budget.route('/<int:id>/unfreeze', methods=['POST'])
@login_required
def unfreeze(id):
    budget = Budget.query.get_or_404(id)
    
    amount = request.form.get('amount', type=float)
    if amount <= 0:
        flash('解冻金额必须大于0', 'danger')
        return redirect(url_for('budget.detail', id=id))
    
    success, message = budget.unfreeze(amount)
    if not success:
        flash(message, 'danger')
        return redirect(url_for('budget.detail', id=id))
    
    flash(f'已解冻：¥{amount:.2f}', 'success')
    return redirect(url_for('budget.detail', id=id))

@budget.route('/expense/create', methods=['GET', 'POST'])
@login_required
def create_expense():
    if request.method == 'POST':
        budget_id = request.form.get('budget_id', type=int)
        amount = request.form.get('amount', type=float)
        
        budget = Budget.query.get(budget_id)
        if not budget:
            flash('预算不存在', 'danger')
            return redirect(url_for('budget.create_expense'))
        
        if budget.frozen_amount < amount:
            flash(f'冻结金额不足。当前冻结：¥{budget.frozen_amount:.2f}，申请金额：¥{amount:.2f}', 'danger')
            return redirect(url_for('budget.create_expense'))
        
        expense = Expense(
            budget_id=budget_id,
            expense_type=request.form.get('expense_type'),
            description=request.form.get('description'),
            amount=amount,
            applicant_id=current_user.id,
            status='pending'
        )
        
        db.session.add(expense)
        db.session.commit()
        
        flash('报销申请已提交！', 'success')
        return redirect(url_for('budget.expense_detail', id=expense.id))
    
    budgets = Budget.query.filter(
        Budget.status.in_(['approved', 'frozen', 'partially_used']),
        Budget.frozen_amount > 0
    ).all()
    
    return render_template('budget/expense_form.html', 
                           expense=None, 
                           budgets=budgets,
                           action='create')

@budget.route('/expense/<int:id>')
@login_required
def expense_detail(id):
    expense = Expense.query.get_or_404(id)
    return render_template('budget/expense_detail.html', expense=expense)

@budget.route('/expense/<int:id>/approve', methods=['POST'])
@login_required
def approve_expense(id):
    if not current_user.has_role('admin'):
        flash('只有管理员可以审批报销', 'danger')
        return redirect(url_for('budget.list'))
    
    expense = Expense.query.get_or_404(id)
    
    if expense.status != 'pending':
        flash('只能审批待审批的报销申请', 'danger')
        return redirect(url_for('budget.expense_detail', id=id))
    
    budget = expense.budget
    if budget.frozen_amount < expense.amount:
        flash(f'冻结金额不足。当前冻结：¥{budget.frozen_amount:.2f}，申请金额：¥{expense.amount:.2f}', 'danger')
        return redirect(url_for('budget.expense_detail', id=id))
    
    success, message = budget.use(expense.amount)
    if not success:
        flash(message, 'danger')
        return redirect(url_for('budget.expense_detail', id=id))
    
    expense.status = 'approved'
    expense.approved_by = current_user.id
    expense.approved_at = datetime.utcnow()
    
    db.session.commit()
    
    flash('报销已批准！', 'success')
    return redirect(url_for('budget.expense_detail', id=id))

@budget.route('/expense/<int:id>/reject', methods=['POST'])
@login_required
def reject_expense(id):
    if not current_user.has_role('admin'):
        flash('只有管理员可以驳回报销', 'danger')
        return redirect(url_for('budget.list'))
    
    expense = Expense.query.get_or_404(id)
    
    if expense.status != 'pending':
        flash('只能驳回待审批的报销申请', 'danger')
        return redirect(url_for('budget.expense_detail', id=id))
    
    expense.status = 'rejected'
    expense.approved_by = current_user.id
    expense.approved_at = datetime.utcnow()
    
    db.session.commit()
    
    flash('报销已驳回', 'warning')
    return redirect(url_for('budget.expense_detail', id=id))

@budget.route('/api/list')
@login_required
def api_list():
    status = request.args.get('status')
    query = Budget.query
    
    if status:
        query = query.filter_by(status=status)
    
    if not current_user.has_role('admin'):
        query = query.join(Competition).filter(
            Competition.created_by == current_user.id
        )
    
    budgets = query.order_by(Budget.created_at.desc()).all()
    
    result = []
    for b in budgets:
        result.append({
            'id': b.id,
            'name': b.name,
            'budget_type': b.budget_type,
            'status': b.status,
            'total_amount': b.total_amount,
            'frozen_amount': b.frozen_amount,
            'used_amount': b.used_amount,
            'remaining_amount': b.remaining_amount,
            'competition_id': b.competition_id
        })
    
    return jsonify({'success': True, 'budgets': result})

@budget.route('/api/<int:id>')
@login_required
def api_detail(id):
    budget = Budget.query.get_or_404(id)
    
    expenses = Expense.query.filter_by(budget_id=id).order_by(Expense.created_at.desc()).all()
    expense_list = []
    for e in expenses:
        expense_list.append({
            'id': e.id,
            'description': e.description,
            'amount': e.amount,
            'status': e.status,
            'created_at': e.created_at.isoformat()
        })
    
    return jsonify({
        'success': True,
        'budget': {
            'id': budget.id,
            'name': budget.name,
            'budget_type': budget.budget_type,
            'status': budget.status,
            'total_amount': budget.total_amount,
            'frozen_amount': budget.frozen_amount,
            'used_amount': budget.used_amount,
            'remaining_amount': budget.remaining_amount,
            'expenses': expense_list
        }
    })
