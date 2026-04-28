from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_required, current_user
from datetime import datetime, timedelta
from app import db
from app.models import Equipment, Borrowing, User

equipment = Blueprint('equipment', __name__)

@equipment.route('/')
@login_required
def list():
    equipment_type = request.args.get('type')
    query = Equipment.query.filter_by(is_active=True)
    
    if equipment_type:
        query = query.filter_by(equipment_type=equipment_type)
    
    equipment_list = query.order_by(Equipment.equipment_type, Equipment.name).all()
    
    return render_template('equipment/list.html', equipment_list=equipment_list)

@equipment.route('/<int:id>')
@login_required
def detail(id):
    item = Equipment.query.get_or_404(id)
    
    active_borrowings = Borrowing.query.filter(
        Borrowing.equipment_items.any(id=item.id),
        Borrowing.status.in_(['pending', 'approved', 'borrowed'])
    ).order_by(Borrowing.created_at.desc()).all()
    
    return render_template('equipment/detail.html', 
                           item=item,
                           active_borrowings=active_borrowings)

@equipment.route('/<int:id>/borrow', methods=['GET', 'POST'])
@login_required
def borrow(id):
    item = Equipment.query.get_or_404(id)
    
    if request.method == 'POST':
        quantity = request.form.get('quantity', type=int, default=1)
        
        if quantity <= 0:
            flash('借用数量必须大于0', 'danger')
            return redirect(url_for('equipment.borrow', id=id))
        
        if not item.can_borrow(quantity):
            flash(f'库存不足。当前可用: {item.available_quantity}，请求: {quantity}', 'danger')
            return redirect(url_for('equipment.borrow', id=id))
        
        scheduled_borrow_date = datetime.strptime(request.form.get('scheduled_borrow_date'), '%Y-%m-%dT%H:%M')
        scheduled_return_date = datetime.strptime(request.form.get('scheduled_return_date'), '%Y-%m-%dT%H:%M')
        
        if scheduled_return_date <= scheduled_borrow_date:
            flash('归还时间必须晚于借用时间', 'danger')
            return redirect(url_for('equipment.borrow', id=id))
        
        borrowing = Borrowing(
            user_id=current_user.id,
            borrowing_type=request.form.get('borrowing_type', 'personal'),
            purpose=request.form.get('purpose'),
            scheduled_borrow_date=scheduled_borrow_date,
            scheduled_return_date=scheduled_return_date,
            quantity=quantity,
            status='pending'
        )
        
        borrowing.equipment_items.append(item)
        
        db.session.add(borrowing)
        db.session.commit()
        
        flash('借用申请已提交！', 'success')
        return redirect(url_for('equipment.borrowing_detail', id=borrowing.id))
    
    today = datetime.now()
    default_borrow = today + timedelta(hours=1)
    default_return = today + timedelta(days=1)
    
    return render_template('equipment/borrow.html',
                           item=item,
                           default_borrow=default_borrow,
                           default_return=default_return)

@equipment.route('/borrowings')
@login_required
def my_borrowings():
    status = request.args.get('status')
    query = Borrowing.query.filter_by(user_id=current_user.id)
    
    if status:
        query = query.filter_by(status=status)
    
    borrowings = query.order_by(Borrowing.created_at.desc()).all()
    
    return render_template('equipment/my_borrowings.html', borrowings=borrowings)

@equipment.route('/borrowings/all')
@login_required
def all_borrowings():
    if not current_user.has_role('admin'):
        flash('只有管理员可以查看所有借用记录', 'danger')
        return redirect(url_for('equipment.my_borrowings'))
    
    status = request.args.get('status')
    query = Borrowing.query
    
    if status:
        query = query.filter_by(status=status)
    
    borrowings = query.order_by(Borrowing.created_at.desc()).all()
    
    return render_template('equipment/all_borrowings.html', borrowings=borrowings)

@equipment.route('/borrowing/<int:id>')
@login_required
def borrowing_detail(id):
    borrowing = Borrowing.query.get_or_404(id)
    
    if borrowing.user_id != current_user.id and not current_user.has_role('admin'):
        flash('您没有权限查看此借用记录', 'danger')
        return redirect(url_for('equipment.my_borrowings'))
    
    is_overdue = borrowing.is_overdue()
    
    return render_template('equipment/borrowing_detail.html', 
                           borrowing=borrowing,
                           is_overdue=is_overdue)

@equipment.route('/borrowing/<int:id>/approve', methods=['POST'])
@login_required
def approve_borrowing(id):
    if not current_user.has_role('admin'):
        flash('只有管理员可以审批借用申请', 'danger')
        return redirect(url_for('equipment.my_borrowings'))
    
    borrowing = Borrowing.query.get_or_404(id)
    
    success, message = borrowing.approve(current_user.id)
    if success:
        flash(message, 'success')
    else:
        flash(message, 'danger')
    
    return redirect(url_for('equipment.borrowing_detail', id=id))

@equipment.route('/borrowing/<int:id>/borrow-out', methods=['POST'])
@login_required
def borrow_out(id):
    if not current_user.has_role('admin'):
        flash('只有管理员可以执行借出操作', 'danger')
        return redirect(url_for('equipment.my_borrowings'))
    
    borrowing = Borrowing.query.get_or_404(id)
    
    success, message = borrowing.borrow_out()
    if success:
        flash(message, 'success')
    else:
        flash(message, 'danger')
    
    return redirect(url_for('equipment.borrowing_detail', id=id))

@equipment.route('/borrowing/<int:id>/return', methods=['GET', 'POST'])
@login_required
def return_equipment(id):
    borrowing = Borrowing.query.get_or_404(id)
    
    if borrowing.user_id != current_user.id and not current_user.has_role('admin'):
        flash('您没有权限操作此借用记录', 'danger')
        return redirect(url_for('equipment.my_borrowings'))
    
    if request.method == 'POST':
        damage_report = request.form.get('damage_report')
        
        success, message = borrowing.return_item(damage_report)
        if success:
            flash(message, 'success')
        else:
            flash(message, 'danger')
        
        return redirect(url_for('equipment.borrowing_detail', id=id))
    
    return render_template('equipment/return_form.html', borrowing=borrowing)

@equipment.route('/borrowing/<int:id>/cancel', methods=['POST'])
@login_required
def cancel_borrowing(id):
    borrowing = Borrowing.query.get_or_404(id)
    
    if borrowing.user_id != current_user.id and not current_user.has_role('admin'):
        flash('您没有权限取消此申请', 'danger')
        return redirect(url_for('equipment.my_borrowings'))
    
    success, message = borrowing.cancel()
    if success:
        flash(message, 'info')
    else:
        flash(message, 'danger')
    
    return redirect(url_for('equipment.borrowing_detail', id=id))

@equipment.route('/api/list')
@login_required
def api_list():
    equipment_type = request.args.get('type')
    query = Equipment.query.filter_by(is_active=True)
    
    if equipment_type:
        query = query.filter_by(equipment_type=equipment_type)
    
    equipment_list = query.order_by(Equipment.equipment_type, Equipment.name).all()
    
    result = []
    for item in equipment_list:
        result.append({
            'id': item.id,
            'name': item.name,
            'equipment_type': item.equipment_type,
            'brand': item.brand,
            'model': item.model,
            'total_quantity': item.total_quantity,
            'available_quantity': item.available_quantity,
            'condition': item.condition,
            'location': item.location,
            'can_borrow': item.can_borrow()
        })
    
    return jsonify({'success': True, 'equipment': result})

@equipment.route('/api/<int:id>')
@login_required
def api_detail(id):
    item = Equipment.query.get_or_404(id)
    
    return jsonify({
        'success': True,
        'equipment': {
            'id': item.id,
            'name': item.name,
            'equipment_type': item.equipment_type,
            'brand': item.brand,
            'model': item.model,
            'serial_number': item.serial_number,
            'total_quantity': item.total_quantity,
            'available_quantity': item.available_quantity,
            'purchase_date': item.purchase_date.isoformat() if item.purchase_date else None,
            'purchase_price': item.purchase_price,
            'condition': item.condition,
            'location': item.location,
            'description': item.description,
            'can_borrow': item.can_borrow()
        }
    })

@equipment.route('/api/borrowings')
@login_required
def api_my_borrowings():
    status = request.args.get('status')
    query = Borrowing.query.filter_by(user_id=current_user.id)
    
    if status:
        query = query.filter_by(status=status)
    
    borrowings = query.order_by(Borrowing.created_at.desc()).all()
    
    result = []
    for b in borrowings:
        equipment_names = [item.name for item in b.equipment_items]
        result.append({
            'id': b.id,
            'equipment_names': equipment_names,
            'purpose': b.purpose,
            'quantity': b.quantity,
            'status': b.status,
            'scheduled_borrow_date': b.scheduled_borrow_date.isoformat(),
            'scheduled_return_date': b.scheduled_return_date.isoformat(),
            'actual_borrow_date': b.actual_borrow_date.isoformat() if b.actual_borrow_date else None,
            'actual_return_date': b.actual_return_date.isoformat() if b.actual_return_date else None,
            'is_overdue': b.is_overdue()
        })
    
    return jsonify({'success': True, 'borrowings': result})

@equipment.route('/api/borrowing/<int:id>')
@login_required
def api_borrowing_detail(id):
    borrowing = Borrowing.query.get_or_404(id)
    
    if borrowing.user_id != current_user.id and not current_user.has_role('admin'):
        return jsonify({'success': False, 'message': '无权访问'}), 403
    
    equipment_list = []
    for item in borrowing.equipment_items:
        equipment_list.append({
            'id': item.id,
            'name': item.name,
            'equipment_type': item.equipment_type
        })
    
    return jsonify({
        'success': True,
        'borrowing': {
            'id': borrowing.id,
            'user_id': borrowing.user_id,
            'user_name': borrowing.user.name,
            'equipment': equipment_list,
            'purpose': borrowing.purpose,
            'quantity': borrowing.quantity,
            'status': borrowing.status,
            'scheduled_borrow_date': borrowing.scheduled_borrow_date.isoformat(),
            'scheduled_return_date': borrowing.scheduled_return_date.isoformat(),
            'actual_borrow_date': borrowing.actual_borrow_date.isoformat() if borrowing.actual_borrow_date else None,
            'actual_return_date': borrowing.actual_return_date.isoformat() if borrowing.actual_return_date else None,
            'damage_report': borrowing.damage_report,
            'is_overdue': borrowing.is_overdue()
        }
    })

@equipment.route('/api/borrow', methods=['POST'])
@login_required
def api_borrow():
    data = request.get_json()
    
    equipment_id = data.get('equipment_id')
    quantity = data.get('quantity', 1)
    scheduled_borrow_date = datetime.strptime(data.get('scheduled_borrow_date'), '%Y-%m-%dT%H:%M')
    scheduled_return_date = datetime.strptime(data.get('scheduled_return_date'), '%Y-%m-%dT%H:%M')
    
    item = Equipment.query.get(equipment_id)
    if not item:
        return jsonify({'success': False, 'message': '器材不存在'}), 404
    
    if not item.can_borrow(quantity):
        return jsonify({
            'success': False,
            'message': f'库存不足。当前可用: {item.available_quantity}，请求: {quantity}'
        }), 400
    
    if scheduled_return_date <= scheduled_borrow_date:
        return jsonify({'success': False, 'message': '归还时间必须晚于借用时间'}), 400
    
    borrowing = Borrowing(
        user_id=current_user.id,
        borrowing_type=data.get('borrowing_type', 'personal'),
        purpose=data.get('purpose'),
        scheduled_borrow_date=scheduled_borrow_date,
        scheduled_return_date=scheduled_return_date,
        quantity=quantity,
        status='pending'
    )
    
    borrowing.equipment_items.append(item)
    
    db.session.add(borrowing)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '借用申请已提交',
        'borrowing_id': borrowing.id
    })

@equipment.route('/api/overdue')
@login_required
def api_overdue():
    if not current_user.has_role('admin'):
        overdue = Borrowing.query.filter(
            Borrowing.user_id == current_user.id,
            Borrowing.status == 'borrowed',
            Borrowing.scheduled_return_date < datetime.utcnow()
        ).all()
    else:
        overdue = Borrowing.query.filter(
            Borrowing.status == 'borrowed',
            Borrowing.scheduled_return_date < datetime.utcnow()
        ).all()
    
    result = []
    for b in overdue:
        equipment_names = [item.name for item in b.equipment_items]
        overdue_days = (datetime.utcnow() - b.scheduled_return_date).days
        result.append({
            'id': b.id,
            'user_name': b.user.name,
            'equipment_names': equipment_names,
            'scheduled_return_date': b.scheduled_return_date.isoformat(),
            'overdue_days': overdue_days
        })
    
    return jsonify({
        'success': True,
        'overdue_count': len(result),
        'overdue_list': result
    })
