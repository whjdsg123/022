import os
from datetime import timedelta

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'stadium-management-secret-key-2024'
    
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(os.path.abspath(os.path.dirname(__file__)), 'stadium.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ECHO = False
    
    MAIL_SERVER = os.environ.get('MAIL_SERVER') or 'smtp.example.com'
    MAIL_PORT = int(os.environ.get('MAIL_PORT') or 587)
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'true').lower() in ['true', 'on', '1']
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME') or 'admin@stadium.com'
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD') or 'password'
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER') or 'admin@stadium.com'
    
    PERMANENT_SESSION_LIFETIME = timedelta(hours=2)
    
    UPLOAD_FOLDER = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'uploads')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024
    
    USER_LEVELS = {
        'vip': {
            'name': 'VIP会员',
            'max_bookings_per_week': 10,
            'advance_booking_days': 14,
            'facilities': ['all']
        },
        'regular': {
            'name': '普通会员',
            'max_bookings_per_week': 5,
            'advance_booking_days': 7,
            'facilities': ['basketball', 'badminton', 'table_tennis']
        },
        'guest': {
            'name': '游客',
            'max_bookings_per_week': 2,
            'advance_booking_days': 3,
            'facilities': ['basketball', 'badminton']
        }
    }
    
    ROLES = {
        'admin': '系统管理员',
        'referee_chief': '裁判长',
        'referee': '裁判',
        'coach': '教练',
        'athlete': '运动员',
        'user': '普通用户'
    }
    
    COMPETITION_STATUSES = {
        'draft': '草稿',
        'submitted': '已申报',
        'approved': '已批准',
        'scheduled': '已编排',
        'ongoing': '进行中',
        'completed': '已完成',
        'archived': '已归档'
    }
    
    BUDGET_STATUSES = {
        'pending': '待审批',
        'approved': '已审批',
        'frozen': '已冻结',
        'partially_used': '部分使用',
        'fully_used': '已用完',
        'cancelled': '已取消'
    }
    
    CLAIM_STATUSES = {
        'pending': '待审核',
        'approved': '已通过',
        'rejected': '已驳回'
    }
    
    BOOKING_STATUSES = {
        'pending': '待确认',
        'confirmed': '已确认',
        'checked_in': '已入场',
        'completed': '已完成',
        'cancelled': '已取消',
        'no_show': '未到场'
    }
    
    FACILITY_TYPES = {
        'basketball': {
            'name': '篮球场',
            'hourly_rate': 150,
            'capacity': 20,
            'min_booking_hours': 1,
            'max_booking_hours': 4
        },
        'swimming': {
            'name': '游泳馆',
            'hourly_rate': 200,
            'capacity': 50,
            'min_booking_hours': 1,
            'max_booking_hours': 3
        },
        'badminton': {
            'name': '羽毛球场',
            'hourly_rate': 80,
            'capacity': 8,
            'min_booking_hours': 1,
            'max_booking_hours': 2
        },
        'table_tennis': {
            'name': '乒乓球室',
            'hourly_rate': 50,
            'capacity': 10,
            'min_booking_hours': 1,
            'max_booking_hours': 2
        },
        'gymnasium': {
            'name': '体育馆主馆',
            'hourly_rate': 500,
            'capacity': 500,
            'min_booking_hours': 2,
            'max_booking_hours': 8
        }
    }
    
    REFEREE_LEVELS = {
        'national': {
            'name': '国家级裁判',
            'daily_rate': 1500
        },
        'provincial': {
            'name': '省级裁判',
            'daily_rate': 1000
        },
        'municipal': {
            'name': '市级裁判',
            'daily_rate': 600
        },
        'assistant': {
            'name': '助理裁判',
            'daily_rate': 300
        }
    }

class DevelopmentConfig(Config):
    DEBUG = True
    SQLALCHEMY_ECHO = True

class ProductionConfig(Config):
    DEBUG = False
    SQLALCHEMY_ECHO = False

class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    WTF_CSRF_ENABLED = False

config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}
