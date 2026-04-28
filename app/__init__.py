from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_mail import Mail
from flask_apscheduler import APScheduler
from config import config

db = SQLAlchemy()
login_manager = LoginManager()
mail = Mail()
scheduler = APScheduler()

login_manager.login_view = 'auth.login'
login_manager.login_message = '请先登录以访问此页面。'
login_manager.login_message_category = 'warning'

def create_app(config_name='default'):
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    
    db.init_app(app)
    login_manager.init_app(app)
    mail.init_app(app)
    
    with app.app_context():
        scheduler.init_app(app)
        scheduler.start()
    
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
    
    from app.blueprints.notification import notification as notification_blueprint
    app.register_blueprint(notification_blueprint, url_prefix='/notification')
    
    from app.blueprints.main import main as main_blueprint
    app.register_blueprint(main_blueprint)
    
    with app.app_context():
        db.create_all()
        init_default_data()
    
    return app

def init_default_data():
    from app.models import User, Role, Facility, Referee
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
