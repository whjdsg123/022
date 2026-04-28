from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_mail import Mail
from flask_apscheduler import APScheduler
from datetime import datetime, timedelta
from config import config

db = SQLAlchemy()
login_manager = LoginManager()
mail = Mail()
scheduler = APScheduler()

login_manager.login_view = 'auth.login'
login_manager.login_message = '请先登录以访问此页面。'
login_manager.login_message_category = 'warning'

def schedule_booking_reminders(app):
    from app.models import Booking, Notification, User
    from flask_mail import Message
    
    with app.app_context():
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
                notif = Notification(
                    user_id=booking.user_id,
                    notification_type='booking_reminder',
                    title='预约提醒',
                    content=f'您预约的 {booking.facility.name} 将于 {booking.start_time.strftime("%Y-%m-%d %H:%M")} 开始，请准时到场。',
                    related_type='booking',
                    related_id=booking.id
                )
                db.session.add(notif)
                
                user = User.query.get(booking.user_id)
                if user and user.email:
                    try:
                        msg = Message(
                            subject='体育场馆管理系统 - 预约提醒',
                            recipients=[user.email],
                            body=f'尊敬的{user.name}：\n\n您预约的 {booking.facility.name} 将于 {booking.start_time.strftime("%Y-%m-%d %H:%M")} 开始。\n\n请准时到场使用。\n\n此邮件由系统自动发送，请勿回复。'
                        )
                        mail.send(msg)
                        notif.is_email_sent = True
                        notif.email_sent_at = datetime.utcnow()
                    except Exception as e:
                        print(f"发送邮件失败: {e}")
                
                db.session.commit()

def schedule_competition_reminders(app):
    from app.models import Competition, Notification, User
    from flask_mail import Message
    
    with app.app_context():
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
                    notif = Notification(
                        user_id=athlete.id,
                        notification_type='competition_reminder',
                        title='赛事提醒',
                        content=f'您参加的赛事"{comp.name}"将于 {comp.start_date.strftime("%Y-%m-%d")} 开始，请做好准备。',
                        related_type='competition',
                        related_id=comp.id
                    )
                    db.session.add(notif)
                    
                    if athlete.email:
                        try:
                            msg = Message(
                                subject='体育场馆管理系统 - 赛事提醒',
                                recipients=[athlete.email],
                                body=f'尊敬的{athlete.name}：\n\n您参加的赛事"{comp.name}"将于 {comp.start_date.strftime("%Y-%m-%d")} 开始。\n\n请做好参赛准备。\n\n此邮件由系统自动发送，请勿回复。'
                            )
                            mail.send(msg)
                            notif.is_email_sent = True
                            notif.email_sent_at = datetime.utcnow()
                        except Exception as e:
                            print(f"发送邮件失败: {e}")
                    
                    db.session.commit()

def schedule_todo_reminders(app):
    from app.models import Todo, Notification, User
    from flask_mail import Message
    
    with app.app_context():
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
                notif = Notification(
                    user_id=todo.user_id,
                    notification_type='todo_reminder',
                    title='待办提醒',
                    content=f'您的待办事项"{todo.title}"将于 {todo.due_date.strftime("%Y-%m-%d %H:%M")} 到期，请及时处理。',
                    related_type='todo',
                    related_id=todo.id
                )
                db.session.add(notif)
                
                user = User.query.get(todo.user_id)
                if user and user.email:
                    try:
                        msg = Message(
                            subject='体育场馆管理系统 - 待办提醒',
                            recipients=[user.email],
                            body=f'尊敬的{user.name}：\n\n您的待办事项"{todo.title}"将于 {todo.due_date.strftime("%Y-%m-%d %H:%M")} 到期。\n\n请及时处理。\n\n此邮件由系统自动发送，请勿回复。'
                        )
                        mail.send(msg)
                        notif.is_email_sent = True
                        notif.email_sent_at = datetime.utcnow()
                    except Exception as e:
                        print(f"发送邮件失败: {e}")
                
                db.session.commit()

def schedule_equipment_return_reminders(app):
    from app.models import Borrowing, Notification, User, Equipment
    from flask_mail import Message
    
    with app.app_context():
        now = datetime.utcnow()
        return_window = now + timedelta(days=1)
        
        upcoming_returns = Borrowing.query.filter(
            Borrowing.status == 'borrowed',
            Borrowing.scheduled_return_date >= now,
            Borrowing.scheduled_return_date <= return_window
        ).all()
        
        for borrowing in upcoming_returns:
            existing_notif = Notification.query.filter(
                Notification.user_id == borrowing.user_id,
                Notification.related_type == 'borrowing',
                Notification.related_id == borrowing.id,
                Notification.notification_type == 'equipment_return_reminder'
            ).first()
            
            if not existing_notif:
                equipment_names = [item.name for item in borrowing.equipment_items]
                notif = Notification(
                    user_id=borrowing.user_id,
                    notification_type='equipment_return_reminder',
                    title='器材归还提醒',
                    content=f'您借用的器材 ({", ".join(equipment_names)}) 将于 {borrowing.scheduled_return_date.strftime("%Y-%m-%d %H:%M")} 到期，请及时归还。',
                    related_type='borrowing',
                    related_id=borrowing.id
                )
                db.session.add(notif)
                
                user = User.query.get(borrowing.user_id)
                if user and user.email:
                    try:
                        msg = Message(
                            subject='体育场馆管理系统 - 器材归还提醒',
                            recipients=[user.email],
                            body=f'尊敬的{user.name}：\n\n您借用的器材 ({", ".join(equipment_names)}) 将于 {borrowing.scheduled_return_date.strftime("%Y-%m-%d %H:%M")} 到期。\n\n请及时归还。\n\n此邮件由系统自动发送，请勿回复。'
                        )
                        mail.send(msg)
                        notif.is_email_sent = True
                        notif.email_sent_at = datetime.utcnow()
                    except Exception as e:
                        print(f"发送邮件失败: {e}")
                
                db.session.commit()

def schedule_overdue_reminders(app):
    from app.models import Borrowing, Notification, User
    from flask_mail import Message
    
    with app.app_context():
        now = datetime.utcnow()
        
        overdue_borrowings = Borrowing.query.filter(
            Borrowing.status == 'borrowed',
            Borrowing.scheduled_return_date < now
        ).all()
        
        for borrowing in overdue_borrowings:
            overdue_days = (now - borrowing.scheduled_return_date).days
            
            existing_notif = Notification.query.filter(
                Notification.user_id == borrowing.user_id,
                Notification.related_type == 'borrowing',
                Notification.related_id == borrowing.id,
                Notification.notification_type == 'equipment_overdue_reminder'
            ).first()
            
            if not existing_notif:
                equipment_names = [item.name for item in borrowing.equipment_items]
                notif = Notification(
                    user_id=borrowing.user_id,
                    notification_type='equipment_overdue_reminder',
                    title='器材逾期提醒',
                    content=f'您借用的器材 ({", ".join(equipment_names)}) 已逾期 {overdue_days} 天，请尽快归还。',
                    related_type='borrowing',
                    related_id=borrowing.id
                )
                db.session.add(notif)
                
                user = User.query.get(borrowing.user_id)
                if user and user.email:
                    try:
                        msg = Message(
                            subject='体育场馆管理系统 - 器材逾期提醒',
                            recipients=[user.email],
                            body=f'尊敬的{user.name}：\n\n您借用的器材 ({", ".join(equipment_names)}) 已逾期 {overdue_days} 天。\n\n请尽快归还。\n\n此邮件由系统自动发送，请勿回复。'
                        )
                        mail.send(msg)
                        notif.is_email_sent = True
                        notif.email_sent_at = datetime.utcnow()
                    except Exception as e:
                        print(f"发送邮件失败: {e}")
                
                db.session.commit()

def create_app(config_name='default'):
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    
    db.init_app(app)
    login_manager.init_app(app)
    mail.init_app(app)
    
    with app.app_context():
        scheduler.init_app(app)
        
        if not scheduler.running:
            scheduler.add_job(
                id='booking_reminders',
                func=schedule_booking_reminders,
                args=[app],
                trigger='cron',
                hour='8,12,18',
                minute='0'
            )
            
            scheduler.add_job(
                id='competition_reminders',
                func=schedule_competition_reminders,
                args=[app],
                trigger='cron',
                hour='9',
                minute='0'
            )
            
            scheduler.add_job(
                id='todo_reminders',
                func=schedule_todo_reminders,
                args=[app],
                trigger='cron',
                hour='8,17',
                minute='0'
            )
            
            scheduler.add_job(
                id='equipment_return_reminders',
                func=schedule_equipment_return_reminders,
                args=[app],
                trigger='cron',
                hour='10',
                minute='0'
            )
            
            scheduler.add_job(
                id='overdue_reminders',
                func=schedule_overdue_reminders,
                args=[app],
                trigger='cron',
                hour='9,15',
                minute='0'
            )
            
            scheduler.start()
            print("定时任务调度器已启动")
    
    from app.models import User
    
    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))
    
    from app.blueprints.auth import auth as auth_blueprint
    app.register_blueprint(auth_blueprint, url_prefix='/auth')
    
    from app.blueprints.competition import competition as competition_blueprint
    app.register_blueprint(competition_blueprint, url_prefix='/competition')
    
    from app.blueprints.budget import budget as budget_blueprint
    app.register_blueprint(budget_blueprint, url_prefix='/budget')
    
    from app.blueprints.athlete import athlete as athlete_blueprint
    app.register_blueprint(athlete_blueprint, url_prefix='/athlete')
    
    from app.blueprints.facility import facility as facility_blueprint
    app.register_blueprint(facility_blueprint, url_prefix='/facility')
    
    from app.blueprints.equipment import equipment as equipment_blueprint
    app.register_blueprint(equipment_blueprint, url_prefix='/equipment')
    
    from app.blueprints.notification import notification as notification_blueprint
    app.register_blueprint(notification_blueprint, url_prefix='/notification')
    
    from app.blueprints.main import main as main_blueprint
    app.register_blueprint(main_blueprint)
    
    with app.app_context():
        db.create_all()
        init_default_data()
    
    return app

def init_default_data():
    from app.models import User, Role, Facility, Referee, Equipment
    from werkzeug.security import generate_password_hash
    
    if Role.query.count() == 0:
        roles = [
            Role(name='admin', description='系统管理员'),
            Role(name='referee_chief', description='裁判长'),
            Role(name='referee', description='裁判'),
            Role(name='coach', description='教练'),
            Role(name='athlete', description='运动员'),
            Role(name='user', description='普通用户')
        ]
        for role in roles:
            db.session.add(role)
        db.session.commit()
    
    if User.query.filter_by(username='admin').first() is None:
        admin_role = Role.query.filter_by(name='admin').first()
        admin = User(
            username='admin',
            email='admin@stadium.com',
            password_hash=generate_password_hash('admin123'),
            name='系统管理员',
            phone='13800138000',
            level='vip',
            is_active=True
        )
        admin.roles.append(admin_role)
        db.session.add(admin)
        db.session.commit()
    
    if Facility.query.count() == 0:
        from config import Config
        for facility_type, info in Config.FACILITY_TYPES.items():
            for i in range(1, 4):
                facility = Facility(
                    name=f"{info['name']} {i}号",
                    facility_type=facility_type,
                    capacity=info['capacity'],
                    hourly_rate=info['hourly_rate'],
                    description=f"{info['name']} - 可容纳{info['capacity']}人",
                    is_active=True
                )
                db.session.add(facility)
        db.session.commit()
    
    if Referee.query.count() == 0:
        from config import Config
        for level, info in Config.REFEREE_LEVELS.items():
            referee = Referee(
                name=f"测试{info['name']}",
                phone=f'1380000000{list(Config.REFEREE_LEVELS.keys()).index(level) + 1}',
                level=level,
                daily_rate=info['daily_rate'],
                is_active=True
            )
            db.session.add(referee)
        db.session.commit()
    
    if Equipment.query.count() == 0:
        default_equipment = [
            {'name': '篮球', 'type': 'basketball', 'brand': '斯伯丁', 'model': 'TF-1000', 'quantity': 20},
            {'name': '羽毛球拍', 'type': 'badminton', 'brand': '尤尼克斯', 'model': 'VT-ZF2', 'quantity': 30},
            {'name': '乒乓球拍', 'type': 'table_tennis', 'brand': '红双喜', 'model': '狂飚龙5', 'quantity': 40},
            {'name': '游泳圈', 'type': 'swimming', 'brand': 'INTEX', 'model': '59251', 'quantity': 50},
            {'name': '哑铃', 'type': 'fitness', 'brand': '迪卡侬', 'model': '10kg', 'quantity': 30},
            {'name': '跑步机', 'type': 'fitness', 'brand': '乔山', 'model': 'T5.1', 'quantity': 5},
        ]
        
        for eq in default_equipment:
            equipment = Equipment(
                name=eq['name'],
                equipment_type=eq['type'],
                brand=eq['brand'],
                model=eq['model'],
                total_quantity=eq['quantity'],
                available_quantity=eq['quantity'],
                condition='good',
                is_active=True
            )
            db.session.add(equipment)
        db.session.commit()
