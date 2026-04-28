from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_required, current_user
from datetime import datetime, timedelta, time
from app import db
from app.models import Facility, Booking, Competition

facility = Blueprint('facility', __name__)

@facility.route('/')
@login_required
def list():
    facility_type = request.args.get('type')
    query = Facility.query.filter_by(is_active=True)
    
    if facility_type:
        query = query.filter_by(facility_type=facility_type)
    
    facilities = query.order_by(Facility.facility_type, Facility.name).all()
    
    return render_template('facility/list.html', facilities=facilities)

@facility.route('/<int:id>')
@login_required
def detail(id):
    facility = Facility.query.get_or_404(id)
    
    today = datetime.utcnow().date()
    tomorrow = today + timedelta(days=1)
    
    today_bookings = Booking.query.filter(
        Booking.facility_id == id,
        db.func.date(Booking.start_time) == today,
        Booking.status.in_(['confirmed', 'checked_in'])
    ).order_by(Booking.start_time).all()
    
    tomorrow_bookings = Booking.query.filter(
        Booking.facility_id == id,
        db.func.date(Booking.start_time) == tomorrow,
        Booking.status.in_(['confirmed', 'checked_in'])
    ).order_by(Booking.start_time).all()
    
    return render_template('facility/detail.html',
                           facility=facility,
                           today_bookings=today_bookings,
                           tomorrow_bookings=tomorrow_bookings)

@facility.route('/<int:id>/book', methods=['GET', 'POST'])
@login_required
def book(id):
    facility = Facility.query.get_or_404(id)
    user_level = current_user.get_level_info()
    
    allowed_facilities = user_level.get('facilities', [])
    if 'all' not in allowed_facilities and facility.facility_type not in allowed_facilities:
        flash(f'您的会员等级不允许预约{facility.get_type_info()["name"]}', 'danger')
        return redirect(url_for('facility.detail', id=id))
    
    if request.method == 'POST':
        start_time = datetime.strptime(request.form.get('start_time'), '%Y-%m-%dT%H:%M')
        end_time = datetime.strptime(request.form.get('end_time'), '%Y-%m-%dT%H:%M')
        
        now = datetime.utcnow()
        max_advance_days = user_level.get('advance_booking_days', 3)
        if start_time > now + timedelta(days=max_advance_days):
            flash(f'您最多只能提前{max_advance_days}天预约', 'danger')
            return redirect(url_for('facility.book', id=id))
        
        type_info = facility.get_type_info()
        min_hours = type_info.get('min_booking_hours', 1)
        max_hours = type_info.get('max_booking_hours', 4)
        
        duration_hours = (end_time - start_time).total_seconds() / 3600
        
        if duration_hours < min_hours:
            flash(f'最少预约时长为{min_hours}小时', 'danger')
            return redirect(url_for('facility.book', id=id))
        
        if duration_hours > max_hours:
            flash(f'最多预约时长为{max_hours}小时', 'danger')
            return redirect(url_for('facility.book', id=id))
        
        if not facility.is_available(start_time, end_time):
            flash('该时间段已被预约，请选择其他时间', 'danger')
            return redirect(url_for('facility.book', id=id))
        
        week_start = now.date() - timedelta(days=now.weekday())
        week_end = week_start + timedelta(days=6)
        
        weekly_bookings = Booking.query.filter(
            Booking.user_id == current_user.id,
            Booking.start_time >= week_start,
            Booking.start_time <= week_end,
            Booking.status.in_(['confirmed', 'checked_in', 'pending'])
        ).count()
        
        max_bookings = user_level.get('max_bookings_per_week', 2)
        if weekly_bookings >= max_bookings:
            flash(f'您本周已预约{weekly_bookings}次，达到本周上限{max_bookings}次', 'danger')
            return redirect(url_for('facility.book', id=id))
        
        booking = Booking(
            user_id=current_user.id,
            facility_id=id,
            purpose=request.form.get('purpose'),
            participants_count=request.form.get('participants_count', type=int, default=1),
            start_time=start_time,
            end_time=end_time,
            status='confirmed'
        )
        
        booking.calculate_amount()
        
        db.session.add(booking)
        db.session.flush()
        
        booking.generate_qr_code()
        
        db.session.commit()
        
        flash(f'预约成功！预约金额：¥{booking.total_amount:.2f}', 'success')
        return redirect(url_for('facility.booking_detail', id=booking.id))
    
    today = datetime.utcnow().date()
    default_start = datetime.combine(today, time(hour=10))
    default_end = datetime.combine(today, time(hour=12))
    
    if default_start < datetime.utcnow():
        default_start = default_start + timedelta(days=1)
        default_end = default_end + timedelta(days=1)
    
    return render_template('facility/book.html',
                           facility=facility,
                           user_level=user_level,
                           default_start=default_start,
                           default_end=default_end)

@facility.route('/bookings')
@login_required
def my_bookings():
    status = request.args.get('status')
    query = Booking.query.filter_by(user_id=current_user.id)
    
    if status:
        query = query.filter_by(status=status)
    
    bookings = query.order_by(Booking.start_time.desc()).all()
    
    return render_template('facility/my_bookings.html', bookings=bookings)

@facility.route('/booking/<int:id>')
@login_required
def booking_detail(id):
    booking = Booking.query.get_or_404(id)
    
    if booking.user_id != current_user.id and \
       not current_user.has_role('admin'):
        flash('您没有权限查看此预约', 'danger')
        return redirect(url_for('facility.my_bookings'))
    
    return render_template('facility/booking_detail.html', booking=booking)

@facility.route('/booking/<int:id>/check-in', methods=['POST'])
@login_required
def check_in(id):
    booking = Booking.query.get_or_404(id)
    
    if booking.user_id != current_user.id and \
       not current_user.has_role('admin'):
        flash('您没有权限操作此预约', 'danger')
        return redirect(url_for('facility.my_bookings'))
    
    success, message = booking.check_in()
    if success:
        flash(message, 'success')
    else:
        flash(message, 'danger')
    
    return redirect(url_for('facility.booking_detail', id=id))

@facility.route('/booking/<int:id>/check-out', methods=['POST'])
@login_required
def check_out(id):
    booking = Booking.query.get_or_404(id)
    
    if booking.user_id != current_user.id and \
       not current_user.has_role('admin'):
        flash('您没有权限操作此预约', 'danger')
        return redirect(url_for('facility.my_bookings'))
    
    success, message = booking.check_out()
    if success:
        flash(message, 'success')
    else:
        flash(message, 'danger')
    
    return redirect(url_for('facility.booking_detail', id=id))

@facility.route('/booking/<int:id>/cancel', methods=['POST'])
@login_required
def cancel_booking(id):
    booking = Booking.query.get_or_404(id)
    
    if booking.user_id != current_user.id and \
       not current_user.has_role('admin'):
        flash('您没有权限取消此预约', 'danger')
        return redirect(url_for('facility.my_bookings'))
    
    if booking.status not in ['pending', 'confirmed']:
        flash('当前状态不允许取消预约', 'danger')
        return redirect(url_for('facility.booking_detail', id=id))
    
    booking.status = 'cancelled'
    booking.cancelled_by = current_user.id
    booking.cancelled_at = datetime.utcnow()
    booking.cancel_reason = request.form.get('cancel_reason', '用户取消')
    
    db.session.commit()
    
    flash('预约已取消', 'info')
    return redirect(url_for('facility.my_bookings'))

@facility.route('/api/list')
@login_required
def api_list():
    facility_type = request.args.get('type')
    query = Facility.query.filter_by(is_active=True)
    
    if facility_type:
        query = query.filter_by(facility_type=facility_type)
    
    facilities = query.order_by(Facility.facility_type, Facility.name).all()
    
    result = []
    for f in facilities:
        type_info = f.get_type_info()
        result.append({
            'id': f.id,
            'name': f.name,
            'facility_type': f.facility_type,
            'type_name': type_info.get('name', f.facility_type),
            'capacity': f.capacity,
            'hourly_rate': f.hourly_rate,
            'description': f.description
        })
    
    return jsonify({'success': True, 'facilities': result})

@facility.route('/api/<int:id>/availability', methods=['GET'])
@login_required
def api_availability(id):
    facility = Facility.query.get_or_404(id)
    
    date_str = request.args.get('date')
    if date_str:
        date = datetime.strptime(date_str, '%Y-%m-%d').date()
    else:
        date = datetime.utcnow().date()
    
    day_start = datetime.combine(date, time.min)
    day_end = datetime.combine(date, time.max)
    
    bookings = Booking.query.filter(
        Booking.facility_id == id,
        Booking.start_time <= day_end,
        Booking.end_time >= day_start,
        Booking.status.in_(['confirmed', 'checked_in'])
    ).order_by(Booking.start_time).all()
    
    booked_slots = []
    for b in bookings:
        booked_slots.append({
            'start': b.start_time.isoformat(),
            'end': b.end_time.isoformat()
        })
    
    return jsonify({
        'success': True,
        'facility_id': id,
        'date': date.isoformat(),
        'booked_slots': booked_slots
    })

@facility.route('/api/booking/<int:id>')
@login_required
def api_booking_detail(id):
    booking = Booking.query.get_or_404(id)
    
    if booking.user_id != current_user.id and \
       not current_user.has_role('admin'):
        return jsonify({'success': False, 'message': '无权访问'}), 403
    
    return jsonify({
        'success': True,
        'booking': {
            'id': booking.id,
            'facility_id': booking.facility_id,
            'facility_name': booking.facility.name,
            'purpose': booking.purpose,
            'start_time': booking.start_time.isoformat(),
            'end_time': booking.end_time.isoformat(),
            'status': booking.status,
            'total_amount': booking.total_amount,
            'qr_code': booking.qr_code,
            'check_in_time': booking.check_in_time.isoformat() if booking.check_in_time else None,
            'check_out_time': booking.check_out_time.isoformat() if booking.check_out_time else None,
            'actual_duration': booking.actual_duration
        }
    })

@facility.route('/api/qr/verify', methods=['POST'])
@login_required
def api_verify_qr():
    if not current_user.has_role('admin') and not current_user.has_role('referee'):
        return jsonify({
            'success': False,
            'message': '只有管理员和裁判可以验证二维码'
        }), 403
    
    data = request.get_json()
    qr_content = data.get('qr_content')
    
    if not qr_content:
        return jsonify({
            'success': False,
            'message': '缺少二维码内容'
        }), 400
    
    valid, booking, message = Booking.verify_qr_code(qr_content)
    
    if not valid:
        return jsonify({
            'success': False,
            'message': message,
            'booking': {
                'id': booking.id if booking else None,
                'status': booking.get_status_info() if booking else None
            } if booking else None
        }), 400
    
    return jsonify({
        'success': True,
        'message': message,
        'booking': {
            'id': booking.id,
            'user_id': booking.user_id,
            'user_name': booking.user.name,
            'facility_id': booking.facility_id,
            'facility_name': booking.facility.name,
            'purpose': booking.purpose,
            'start_time': booking.start_time.isoformat(),
            'end_time': booking.end_time.isoformat(),
            'status': booking.status,
            'status_name': booking.get_status_info()
        }
    })

@facility.route('/api/qr/verify-and-checkin', methods=['POST'])
@login_required
def api_verify_and_checkin():
    if not current_user.has_role('admin') and not current_user.has_role('referee'):
        return jsonify({
            'success': False,
            'message': '只有管理员和裁判可以验证二维码'
        }), 403
    
    data = request.get_json()
    qr_content = data.get('qr_content')
    
    if not qr_content:
        return jsonify({
            'success': False,
            'message': '缺少二维码内容'
        }), 400
    
    valid, booking, message = Booking.verify_qr_code(qr_content)
    
    if not valid:
        return jsonify({
            'success': False,
            'message': message,
            'booking': {
                'id': booking.id if booking else None
            } if booking else None
        }), 400
    
    if booking.status == 'checked_in':
        return jsonify({
            'success': False,
            'message': '该预约已入场',
            'booking': {
                'id': booking.id,
                'check_in_time': booking.check_in_time.isoformat()
            }
        }), 400
    
    success, checkin_message = booking.check_in()
    
    if success:
        return jsonify({
            'success': True,
            'message': f'验证成功，{checkin_message}',
            'booking': {
                'id': booking.id,
                'user_name': booking.user.name,
                'facility_name': booking.facility.name,
                'check_in_time': booking.check_in_time.isoformat(),
                'status': booking.status
            }
        })
    else:
        return jsonify({
            'success': False,
            'message': checkin_message
        }), 400

@facility.route('/api/booking/<int:id>/checkout', methods=['POST'])
@login_required
def api_checkout(id):
    booking = Booking.query.get_or_404(id)
    
    if not current_user.has_role('admin') and not current_user.has_role('referee'):
        if booking.user_id != current_user.id:
            return jsonify({
                'success': False,
                'message': '无权操作此预约'
            }), 403
    
    success, message = booking.check_out()
    
    if success:
        return jsonify({
            'success': True,
            'message': message,
            'booking': {
                'id': booking.id,
                'check_out_time': booking.check_out_time.isoformat(),
                'actual_duration': booking.actual_duration,
                'status': booking.status
            }
        })
    else:
        return jsonify({
            'success': False,
            'message': message
        }), 400

@facility.route('/api/booking/<int:id>/regenerate-qr', methods=['POST'])
@login_required
def api_regenerate_qr(id):
    booking = Booking.query.get_or_404(id)
    
    if booking.user_id != current_user.id and not current_user.has_role('admin'):
        return jsonify({
            'success': False,
            'message': '无权操作此预约'
        }), 403
    
    if booking.status not in ['confirmed', 'checked_in']:
        return jsonify({
            'success': False,
            'message': '只有已确认或已入场的预约才能重新生成二维码'
        }), 400
    
    booking.generate_qr_token()
    booking.generate_qr_code()
    
    return jsonify({
        'success': True,
        'message': '二维码已重新生成',
        'qr_code': booking.qr_code
    })
