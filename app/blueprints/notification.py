from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_required, current_user
from datetime import datetime, timedelta
from app import db, mail, scheduler
from app.models import Notification, Todo, User, Booking, Competition
from flask_mail import Message

notification = Blueprint('notification', __name__)

@notification.route('/')
@login_required
def list():
    unread = request.args.get('unread')
    query = Notification.query.filter_by(user_id=current_user.id)
    
    if unread:
        query = query.filter_by(is_read=False)
    
    notifications = query.order_by(Notification.created_at.desc()).limit(50).all()
    
    return render_template('notification/list.html', notifications=notifications)

@notification.route('/todos')
@login_required
def todos():
    completed = request.args.get('completed')
    query = Todo.query.filter_by(user_id=current_user.id)
    
    if completed:
        query = query.filter_by(is_completed=True)
    else:
        query = query.filter_by(is_completed=False)
    
    todos = query.order_by(Todo.due_date.asc().nullslast(), Todo.created_at.desc()).all()
    
    return render_template('notification/todos.html', todos=todos)

@notification.route('/todos/create', methods=['GET', 'POST'])
@login_required
def create_todo():
    if request.method == 'POST':
        due_date = request.form.get('due_date')
        if due_date:
            due_date = datetime.strptime(due_date, '%Y-%m-%dT%H:%M')
        
        todo = Todo(
            user_id=current_user.id,
            todo_type=request.form.get('todo_type', 'general'),
            title=request.form.get('title'),
            description=request.form.get('description'),
            priority=request.form.get('priority', 'medium'),
            due_date=due_date
        )
        
        db.session.add(todo)
        db.session.commit()
        
        flash('待办事项创建成功！', 'success')
        return redirect(url_for('notification.todos'))
    
    return render_template('notification/todo_form.html', todo=None, action='create')

@notification.route('/todos/<int:id>/complete', methods=['POST'])
@login_required
def complete_todo(id):
    todo = Todo.query.get_or_404(id)
    
    if todo.user_id != current_user.id:
        flash('您没有权限操作此待办事项', 'danger')
        return redirect(url_for('notification.todos'))
    
    todo.complete()
    flash('待办事项已完成！', 'success')
    
    return redirect(url_for('notification.todos'))

@notification.route('/todos/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_todo(id):
    todo = Todo.query.get_or_404(id)
    
    if todo.user_id != current_user.id:
        flash('您没有权限编辑此待办事项', 'danger')
        return redirect(url_for('notification.todos'))
    
    if request.method == 'POST':
        todo.title = request.form.get('title')
        todo.description = request.form.get('description')
        todo.priority = request.form.get('priority', 'medium')
        todo.todo_type = request.form.get('todo_type', 'general')
        
        due_date = request.form.get('due_date')
        if due_date:
            todo.due_date = datetime.strptime(due_date, '%Y-%m-%dT%H:%M')
        else:
            todo.due_date = None
        
        db.session.commit()
        flash('待办事项更新成功！', 'success')
        return redirect(url_for('notification.todos'))
    
    return render_template('notification/todo_form.html', todo=todo, action='edit')

@notification.route('/<int:id>/read', methods=['POST'])
@login_required
def mark_read(id):
    notif = Notification.query.get_or_404(id)
    
    if notif.user_id != current_user.id:
        flash('您没有权限操作此通知', 'danger')
        return redirect(url_for('notification.list'))
    
    notif.mark_as_read()
    
    return redirect(url_for('notification.list'))

@notification.route('/read-all', methods=['POST'])
@login_required
def mark_all_read():
    Notification.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).update({
        'is_read': True,
        'read_at': datetime.utcnow()
    })
    
    db.session.commit()
    
    flash('所有通知已标记为已读', 'success')
    return redirect(url_for('notification.list'))

def send_email(recipient, subject, body, html_body=None):
    try:
        msg = Message(
            subject=subject,
            recipients=[recipient],
            body=body,
            html=html_body
        )
        mail.send(msg)
        return True
    except Exception as e:
        print(f"发送邮件失败: {e}")
        return False

def create_notification(user_id, notification_type, title, content, 
                        related_type=None, related_id=None, send_email=False):
    notif = Notification(
        user_id=user_id,
        notification_type=notification_type,
        title=title,
        content=content,
        related_type=related_type,
        related_id=related_id
    )
    
    db.session.add(notif)
    db.session.commit()
    
    if send_email:
        user = User.query.get(user_id)
        if user and user.email:
            send_email(
                recipient=user.email,
                subject=f"体育场馆管理系统 - {title}",
                body=content
            )
            notif.is_email_sent = True
            notif.email_sent_at = datetime.utcnow()
            db.session.commit()
    
    return notif

def create_todo_for_user(user_id, todo_type, title, description=None, 
                          priority='medium', due_date=None,
                          related_type=None, related_id=None):
    todo = Todo(
        user_id=user_id,
        todo_type=todo_type,
        title=title,
        description=description,
        priority=priority,
        due_date=due_date,
        related_type=related_type,
        related_id=related_id
    )
    
    db.session.add(todo)
    db.session.commit()
    
    return todo

def schedule_booking_reminder():
    now = datetime.utcnow()
    reminder_window = now + timedelta(hours=24)
    
    upcoming_bookings = Booking.query.filter(
        Booking.start_time >= now,
        Booking.start_time <= reminder_window,
        Booking.status == 'confirmed'
    ).all()
    
    for booking in upcoming_bookings:
        existing_notif = Notification.query.filter(
            Notification.user_id == booking.user_id,
            Notification.related_type == 'booking',
            Notification.related_id == booking.id,
            Notification.notification_type == 'booking_reminder'
        ).first()
        
        if not existing_notif:
            create_notification(
                user_id=booking.user_id,
                notification_type='booking_reminder',
                title='预约提醒',
                content=f'您预约的 {booking.facility.name} 将于 {booking.start_time.strftime("%Y-%m-%d %H:%M")} 开始，请准时到场。预约二维码：{booking.qr_code}',
                related_type='booking',
                related_id=booking.id,
                send_email=True
            )

def schedule_competition_reminder():
    now = datetime.utcnow().date()
    reminder_window = now + timedelta(days=3)
    
    upcoming_competitions = Competition.query.filter(
        Competition.start_date >= now,
        Competition.start_date <= reminder_window,
        Competition.status.in_(['approved', 'scheduled'])
    ).all()
    
    for comp in upcoming_competitions:
        for athlete in comp.athletes:
            existing_notif = Notification.query.filter(
                Notification.user_id == athlete.id,
                Notification.related_type == 'competition',
                Notification.related_id == comp.id,
                Notification.notification_type == 'competition_reminder'
            ).first()
            
            if not existing_notif:
                create_notification(
                    user_id=athlete.id,
                    notification_type='competition_reminder',
                    title='赛事提醒',
                    content=f'您参加的赛事"{comp.name}"将于 {comp.start_date.strftime("%Y-%m-%d")} 开始，请做好准备。',
                    related_type='competition',
                    related_id=comp.id,
                    send_email=True
                )

def check_todo_due_dates():
    now = datetime.utcnow()
    due_window = now + timedelta(hours=24)
    
    due_todos = Todo.query.filter(
        Todo.is_completed == False,
        Todo.due_date >= now,
        Todo.due_date <= due_window
    ).all()
    
    for todo in due_todos:
        existing_notif = Notification.query.filter(
            Notification.user_id == todo.user_id,
            Notification.related_type == 'todo',
            Notification.related_id == todo.id,
            Notification.notification_type == 'todo_reminder'
        ).first()
        
        if not existing_notif:
            create_notification(
                user_id=todo.user_id,
                notification_type='todo_reminder',
                title='待办提醒',
                content=f'您的待办事项"{todo.title}"将于 {todo.due_date.strftime("%Y-%m-%d %H:%M")} 到期，请及时处理。',
                related_type='todo',
                related_id=todo.id,
                send_email=True
            )

@notification.route('/api/list')
@login_required
def api_list():
    unread = request.args.get('unread')
    query = Notification.query.filter_by(user_id=current_user.id)
    
    if unread:
        query = query.filter_by(is_read=False)
    
    notifications = query.order_by(Notification.created_at.desc()).limit(50).all()
    
    result = []
    for n in notifications:
        result.append({
            'id': n.id,
            'notification_type': n.notification_type,
            'title': n.title,
            'content': n.content,
            'is_read': n.is_read,
            'related_type': n.related_type,
            'related_id': n.related_id,
            'created_at': n.created_at.isoformat()
        })
    
    return jsonify({'success': True, 'notifications': result})

@notification.route('/api/todos')
@login_required
def api_todos():
    completed = request.args.get('completed')
    query = Todo.query.filter_by(user_id=current_user.id)
    
    if completed:
        query = query.filter_by(is_completed=True)
    else:
        query = query.filter_by(is_completed=False)
    
    todos = query.order_by(Todo.due_date.asc().nullslast(), Todo.created_at.desc()).all()
    
    result = []
    for t in todos:
        result.append({
            'id': t.id,
            'todo_type': t.todo_type,
            'title': t.title,
            'description': t.description,
            'priority': t.priority,
            'is_completed': t.is_completed,
            'due_date': t.due_date.isoformat() if t.due_date else None,
            'created_at': t.created_at.isoformat()
        })
    
    return jsonify({'success': True, 'todos': result})

@notification.route('/api/unread-count')
@login_required
def api_unread_count():
    count = Notification.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).count()
    
    return jsonify({'success': True, 'count': count})
