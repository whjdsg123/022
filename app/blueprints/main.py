from flask import Blueprint, render_template, jsonify
from flask_login import login_required, current_user
from datetime import datetime, timedelta
from app import db
from app.models import Competition, Booking, Todo, Notification, Budget, Claim

main = Blueprint('main', __name__)

@main.route('/')
@main.route('/index')
@login_required
def index():
    return render_template('index.html')

@main.route('/dashboard')
@login_required
def dashboard():
    today = datetime.utcnow().date()
    
    upcoming_competitions = Competition.query.filter(
        Competition.start_date >= today,
        Competition.status.in_(['approved', 'scheduled', 'ongoing'])
    ).order_by(Competition.start_date).limit(5).all()
    
    today_bookings = Booking.query.filter(
        Booking.user_id == current_user.id,
        db.func.date(Booking.start_time) == today,
        Booking.status.in_(['confirmed', 'checked_in'])
    ).order_by(Booking.start_time).all()
    
    pending_todos = Todo.query.filter(
        Todo.user_id == current_user.id,
        Todo.is_completed == False
    ).order_by(Todo.due_date.asc().nullslast()).limit(10).all()
    
    unread_notifications = Notification.query.filter(
        Notification.user_id == current_user.id,
        Notification.is_read == False
    ).order_by(Notification.created_at.desc()).limit(5).all()
    
    stats = {
        'total_competitions': Competition.query.count(),
        'active_competitions': Competition.query.filter(
            Competition.status.in_(['approved', 'scheduled', 'ongoing'])
        ).count(),
        'my_bookings': Booking.query.filter_by(user_id=current_user.id).count(),
        'pending_claims': Claim.query.filter_by(
            athlete_id=current_user.id,
            status='pending'
        ).count(),
        'active_budgets': Budget.query.filter(
            Budget.status.in_(['approved', 'frozen', 'partially_used'])
        ).count()
    }
    
    return render_template(
        'dashboard.html',
        upcoming_competitions=upcoming_competitions,
        today_bookings=today_bookings,
        pending_todos=pending_todos,
        unread_notifications=unread_notifications,
        stats=stats
    )

@main.route('/api/dashboard/stats')
@login_required
def api_dashboard_stats():
    today = datetime.utcnow().date()
    
    stats = {
        'total_competitions': Competition.query.count(),
        'active_competitions': Competition.query.filter(
            Competition.status.in_(['approved', 'scheduled', 'ongoing'])
        ).count(),
        'my_bookings': Booking.query.filter_by(user_id=current_user.id).count(),
        'today_bookings': Booking.query.filter(
            Booking.user_id == current_user.id,
            db.func.date(Booking.start_time) == today,
            Booking.status.in_(['confirmed', 'checked_in'])
        ).count(),
        'pending_todos': Todo.query.filter_by(
            user_id=current_user.id,
            is_completed=False
        ).count(),
        'unread_notifications': Notification.query.filter_by(
            user_id=current_user.id,
            is_read=False
        ).count(),
        'pending_claims': Claim.query.filter_by(
            athlete_id=current_user.id,
            status='pending'
        ).count()
    }
    
    return jsonify({'success': True, 'stats': stats})

@main.route('/api/upcoming-events')
@login_required
def api_upcoming_events():
    today = datetime.utcnow()
    next_week = today + timedelta(days=7)
    
    competitions = Competition.query.filter(
        Competition.start_date >= today.date(),
        Competition.start_date <= next_week.date(),
        Competition.status.in_(['approved', 'scheduled', 'ongoing'])
    ).order_by(Competition.start_date).all()
    
    bookings = Booking.query.filter(
        Booking.user_id == current_user.id,
        Booking.start_time >= today,
        Booking.start_time <= next_week,
        Booking.status.in_(['confirmed', 'checked_in'])
    ).order_by(Booking.start_time).all()
    
    events = []
    
    for comp in competitions:
        events.append({
            'id': comp.id,
            'type': 'competition',
            'title': comp.name,
            'start': comp.start_date.isoformat(),
            'end': comp.end_date.isoformat(),
            'status': comp.status
        })
    
    for booking in bookings:
        events.append({
            'id': booking.id,
            'type': 'booking',
            'title': f'{booking.facility.name} - {booking.purpose or "预约"}',
            'start': booking.start_time.isoformat(),
            'end': booking.end_time.isoformat(),
            'status': booking.status
        })
    
    return jsonify({'success': True, 'events': events})
