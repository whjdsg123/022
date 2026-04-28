import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from datetime import datetime, timedelta

def test_imports():
    print("测试导入模块...")
    try:
        from app import create_app, db
        print("  ✓ 成功导入 create_app 和 db")
        
        from app.models import (
            User, Role, Competition, Facility, Referee,
            Budget, Expense, Claim, Result, Booking,
            Notification, Todo, CompetitionSchedule
        )
        print("  ✓ 成功导入所有模型")
        
        return True
    except Exception as e:
        print(f"  ✗ 导入失败: {e}")
        return False

def test_app_creation():
    print("\n测试应用创建...")
    try:
        from app import create_app
        app = create_app('testing')
        
        with app.app_context():
            print(f"  ✓ 应用创建成功")
            print(f"  ✓ 调试模式: {app.debug}")
            print(f"  ✓ 数据库URI: {app.config['SQLALCHEMY_DATABASE_URI']}")
        
        return True
    except Exception as e:
        print(f"  ✗ 应用创建失败: {e}")
        return False

def test_database_models():
    print("\n测试数据库模型...")
    try:
        from app import create_app, db
        from app.models import (
            User, Role, Competition, Facility, Referee,
            Budget, Expense, Claim, Result, Booking,
            Notification, Todo, CompetitionSchedule
        )
        from werkzeug.security import generate_password_hash
        
        app = create_app('testing')
        
        with app.app_context():
            db.create_all()
            print("  ✓ 数据库表创建成功")
            
            admin_role = Role(name='admin', description='管理员')
            user_role = Role(name='user', description='普通用户')
            db.session.add_all([admin_role, user_role])
            db.session.commit()
            print("  ✓ 角色创建成功")
            
            user = User(
                username='testuser',
                email='test@example.com',
                password_hash=generate_password_hash('test123'),
                name='测试用户',
                phone='13800000000',
                level='regular'
            )
            user.roles.append(user_role)
            db.session.add(user)
            db.session.commit()
            print("  ✓ 用户创建成功")
            
            assert user.check_password('test123') == True
            assert user.check_password('wrong') == False
            print("  ✓ 密码验证成功")
            
            facility = Facility(
                name='测试篮球场 1号',
                facility_type='basketball',
                capacity=20,
                hourly_rate=150.0,
                description='测试场地',
                is_active=True
            )
            db.session.add(facility)
            db.session.commit()
            print("  ✓ 场地创建成功")
            
            start_time = datetime.utcnow() + timedelta(days=1)
            end_time = start_time + timedelta(hours=2)
            
            booking = Booking(
                user_id=user.id,
                facility_id=facility.id,
                purpose='测试预约',
                start_time=start_time,
                end_time=end_time,
                status='confirmed'
            )
            booking.calculate_amount()
            db.session.add(booking)
            db.session.commit()
            print("  ✓ 预约创建成功")
            print(f"  ✓ 预约金额计算: ¥{booking.total_amount:.2f}")
            
            competition = Competition(
                name='测试比赛',
                sport_type='basketball',
                description='这是一场测试比赛',
                organizer='测试组委会',
                start_date=datetime.utcnow().date(),
                end_date=(datetime.utcnow() + timedelta(days=2)).date(),
                status='draft',
                created_by=user.id
            )
            db.session.add(competition)
            db.session.commit()
            print("  ✓ 赛事创建成功")
            
            budget = Budget(
                competition_id=competition.id,
                budget_type='venue',
                name='场地费用预算',
                total_amount=10000.0,
                remaining_amount=10000.0,
                status='approved'
            )
            db.session.add(budget)
            db.session.commit()
            print("  ✓ 预算创建成功")
            
            success, message = budget.freeze(2000.0)
            assert success == True
            assert budget.frozen_amount == 2000.0
            assert budget.remaining_amount == 8000.0
            print("  ✓ 预算冻结成功")
            
            claim = Claim(
                athlete_id=user.id,
                event_name='男子100米',
                achievement_type='跑步',
                time_result='10.5',
                is_record_breaking=True,
                record_type='national',
                status='pending'
            )
            db.session.add(claim)
            db.session.flush()
            
            is_duplicate, duplicate = claim.check_duplicate()
            assert is_duplicate == False
            print("  ✓ 查重功能正常")
            
            todo = Todo(
                user_id=user.id,
                todo_type='task',
                title='测试待办',
                description='这是一个测试待办事项',
                priority='high',
                due_date=datetime.utcnow() + timedelta(days=3)
            )
            db.session.add(todo)
            db.session.commit()
            print("  ✓ 待办事项创建成功")
            
            notification = Notification(
                user_id=user.id,
                notification_type='system',
                title='测试通知',
                content='这是一条测试通知消息'
            )
            db.session.add(notification)
            db.session.commit()
            print("  ✓ 通知创建成功")
            
            notification.mark_as_read()
            assert notification.is_read == True
            print("  ✓ 通知标记已读成功")
            
            db.drop_all()
            print("  ✓ 测试数据清理完成")
        
        print("\n所有数据库模型测试通过！")
        return True
        
    except Exception as e:
        print(f"  ✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_blueprints():
    print("\n测试蓝图注册...")
    try:
        from app import create_app
        app = create_app('testing')
        
        expected_blueprints = ['auth', 'competition', 'budget', 'athlete', 'facility', 'notification', 'main']
        
        for bp_name in expected_blueprints:
            if bp_name in app.blueprints:
                print(f"  ✓ 蓝图 '{bp_name}' 已注册")
            else:
                print(f"  ✗ 蓝图 '{bp_name}' 未注册")
                return False
        
        print("\n所有蓝图测试通过！")
        return True
        
    except Exception as e:
        print(f"  ✗ 测试失败: {e}")
        return False

def test_config():
    print("\n测试配置...")
    try:
        from config import config, Config
        
        for env in ['development', 'testing', 'production']:
            cfg = config[env]
            print(f"  ✓ {env} 配置可用")
        
        required_configs = [
            'SECRET_KEY', 'SQLALCHEMY_DATABASE_URI', 
            'USER_LEVELS', 'ROLES', 'COMPETITION_STATUSES',
            'BUDGET_STATUSES', 'FACILITY_TYPES', 'REFEREE_LEVELS'
        ]
        
        for cfg_key in required_configs:
            if hasattr(Config, cfg_key):
                print(f"  ✓ 配置项 '{cfg_key}' 存在")
            else:
                print(f"  ✗ 配置项 '{cfg_key}' 缺失")
                return False
        
        print("\n配置测试通过！")
        return True
        
    except Exception as e:
        print(f"  ✗ 测试失败: {e}")
        return False

def run_all_tests():
    print("=" * 60)
    print("体育场馆管理系统 - 功能测试")
    print("=" * 60)
    
    all_passed = True
    
    tests = [
        ("配置测试", test_config),
        ("模块导入测试", test_imports),
        ("应用创建测试", test_app_creation),
        ("蓝图注册测试", test_blueprints),
        ("数据库模型测试", test_database_models),
    ]
    
    for name, test_func in tests:
        if not test_func():
            all_passed = False
    
    print("\n" + "=" * 60)
    if all_passed:
        print("✓ 所有测试通过！")
        print("\n系统说明:")
        print("1. 运行 'pip install -r requirements.txt' 安装依赖")
        print("2. 运行 'python run.py' 启动服务器")
        print("3. 默认管理员账户: admin / admin123")
        print("4. 访问 http://localhost:5000 查看系统")
    else:
        print("✗ 部分测试失败，请检查错误信息")
    print("=" * 60)
    
    return all_passed

if __name__ == '__main__':
    run_all_tests()
