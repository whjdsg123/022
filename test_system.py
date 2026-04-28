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
            Notification, Todo, CompetitionSchedule,
            Equipment, Borrowing
        )
        print("  ✓ 成功导入所有模型（含新器材模型）")
        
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
        
        return True
    except Exception as e:
        print(f"  ✗ 应用创建失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_budget_auto_freeze():
    print("\n测试预算自动冻结功能...")
    try:
        from app import create_app, db
        from app.models import Competition, CompetitionSchedule, Budget, Facility, Referee
        from werkzeug.security import generate_password_hash
        
        app = create_app('testing')
        
        with app.app_context():
            db.create_all()
            
            facility = Facility(
                name='测试场地',
                facility_type='basketball',
                capacity=20,
                hourly_rate=150.0,
                is_active=True
            )
            db.session.add(facility)
            
            referee = Referee(
                name='测试裁判',
                phone='13800000000',
                level='national',
                daily_rate=1500.0,
                is_active=True
            )
            db.session.add(referee)
            db.session.commit()
            
            competition = Competition(
                name='测试比赛',
                sport_type='basketball',
                start_date=datetime.utcnow().date(),
                end_date=(datetime.utcnow() + timedelta(days=2)).date(),
                status='approved'
            )
            db.session.add(competition)
            db.session.commit()
            
            budget = Budget(
                competition_id=competition.id,
                budget_type='venue',
                name='场地预算',
                total_amount=10000.0,
                remaining_amount=10000.0,
                status='approved'
            )
            db.session.add(budget)
            db.session.commit()
            
            start_time = datetime.utcnow() + timedelta(days=1)
            end_time = start_time + timedelta(hours=3)
            
            schedule = CompetitionSchedule(
                competition_id=competition.id,
                event_name='测试赛程',
                facility_id=facility.id,
                referee_id=referee.id,
                start_time=start_time,
                end_time=end_time
            )
            db.session.add(schedule)
            db.session.flush()
            
            venue_cost = schedule.calculate_venue_cost()
            referee_cost = schedule.calculate_referee_cost()
            print(f"  ✓ 计算场地费用: ¥{venue_cost:.2f}")
            print(f"  ✓ 计算裁判费用: ¥{referee_cost:.2f}")
            
            success, message = schedule.freeze_budget()
            assert success == True, f"冻结失败: {message}"
            print(f"  ✓ {message}")
            
            assert schedule.is_budget_frozen == True
            assert schedule.frozen_amount == venue_cost + referee_cost
            print(f"  ✓ 赛程冻结状态: {schedule.is_budget_frozen}")
            print(f"  ✓ 冻结金额: ¥{schedule.frozen_amount:.2f}")
            
            db.session.refresh(budget)
            assert budget.frozen_amount == venue_cost + referee_cost
            assert budget.remaining_amount == 10000.0 - venue_cost - referee_cost
            print(f"  ✓ 预算冻结金额: ¥{budget.frozen_amount:.2f}")
            print(f"  ✓ 预算剩余金额: ¥{budget.remaining_amount:.2f}")
            
            success, message = schedule.unfreeze_budget()
            assert success == True, f"解冻失败: {message}"
            print(f"  ✓ {message}")
            
            db.session.refresh(budget)
            assert budget.frozen_amount == 0
            assert budget.remaining_amount == 10000.0
            print(f"  ✓ 解冻后预算冻结金额: ¥{budget.frozen_amount:.2f}")
            print(f"  ✓ 解冻后预算剩余金额: ¥{budget.remaining_amount:.2f}")
            
            db.drop_all()
            print("  ✓ 测试数据清理完成")
        
        return True
        
    except Exception as e:
        print(f"  ✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_enhanced_duplicate_check():
    print("\n测试增强的成绩查重功能...")
    try:
        from app import create_app, db
        from app.models import Claim, User, Competition, Role
        from werkzeug.security import generate_password_hash
        
        app = create_app('testing')
        
        with app.app_context():
            db.create_all()
            
            user_role = Role(name='user', description='普通用户')
            db.session.add(user_role)
            
            user1 = User(
                username='athlete1',
                email='athlete1@test.com',
                password_hash=generate_password_hash('test123'),
                name='运动员一'
            )
            user1.roles.append(user_role)
            db.session.add(user1)
            
            user2 = User(
                username='athlete2',
                email='athlete2@test.com',
                password_hash=generate_password_hash('test123'),
                name='运动员二'
            )
            user2.roles.append(user_role)
            db.session.add(user2)
            
            competition = Competition(
                name='测试比赛',
                sport_type='athletics',
                start_date=datetime.utcnow().date(),
                end_date=datetime.utcnow().date(),
                status='completed'
            )
            db.session.add(competition)
            db.session.commit()
            
            claim1 = Claim(
                athlete_id=user1.id,
                competition_id=competition.id,
                event_name='男子100米',
                achievement_type='跑步',
                time_result='10.5',
                is_record_breaking=True,
                record_type='national',
                record_value=10.5,
                status='pending'
            )
            db.session.add(claim1)
            db.session.flush()
            
            is_duplicate, duplicates = claim1.check_duplicate(global_check=True)
            assert is_duplicate == False
            print("  ✓ 首次申请无重复")
            
            claim2 = Claim(
                athlete_id=user1.id,
                competition_id=competition.id,
                event_name='男子100米',
                achievement_type='跑步',
                time_result='10.5',
                status='pending'
            )
            db.session.add(claim2)
            db.session.flush()
            
            is_duplicate, duplicates = claim2.check_duplicate(global_check=True)
            assert is_duplicate == True
            print("  ✓ 检测到同一运动员重复申请")
            print(f"  ✓ 重复原因: {claim2.duplicate_reason}")
            
            claim3 = Claim(
                athlete_id=user2.id,
                competition_id=competition.id,
                event_name='男子100米',
                achievement_type='跑步',
                time_result='10.3',
                is_record_breaking=True,
                record_type='national',
                record_value=10.5,
                status='pending'
            )
            db.session.add(claim3)
            db.session.flush()
            
            is_duplicate, duplicates = claim3.check_duplicate(global_check=True)
            assert is_duplicate == True
            print("  ✓ 检测到全局重复纪录申请（相同赛事相同纪录类型和值）")
            print(f"  ✓ 重复原因: {claim3.duplicate_reason}")
            
            db.drop_all()
            print("  ✓ 测试数据清理完成")
        
        return True
        
    except Exception as e:
        print(f"  ✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_qr_verification():
    print("\n测试二维码验证功能...")
    try:
        from app import create_app, db
        from app.models import Booking, User, Facility, Role
        from werkzeug.security import generate_password_hash
        import json
        
        app = create_app('testing')
        
        with app.app_context():
            db.create_all()
            
            user_role = Role(name='user', description='普通用户')
            db.session.add(user_role)
            
            user = User(
                username='testuser',
                email='test@test.com',
                password_hash=generate_password_hash('test123'),
                name='测试用户'
            )
            user.roles.append(user_role)
            db.session.add(user)
            
            facility = Facility(
                name='测试场地',
                facility_type='basketball',
                capacity=20,
                hourly_rate=150.0,
                is_active=True
            )
            db.session.add(facility)
            db.session.commit()
            
            start_time = datetime.utcnow() + timedelta(minutes=15)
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
            booking.generate_qr_token()
            db.session.add(booking)
            db.session.commit()
            
            qr_data = json.dumps({
                'type': 'booking',
                'id': booking.id,
                'user_id': booking.user_id,
                'token': booking.qr_token,
                'start_time': booking.start_time.strftime('%Y%m%d%H%M'),
                'facility_id': booking.facility_id
            })
            
            valid, verified_booking, message = Booking.verify_qr_code(qr_data)
            assert valid == True, f"验证失败: {message}"
            print(f"  ✓ 二维码验证成功: {message}")
            assert verified_booking.id == booking.id
            
            invalid_qr_data = json.dumps({
                'type': 'booking',
                'id': booking.id,
                'user_id': booking.user_id,
                'token': 'invalid_token',
                'start_time': booking.start_time.strftime('%Y%m%d%H%M'),
                'facility_id': booking.facility_id
            })
            
            valid, verified_booking, message = Booking.verify_qr_code(invalid_qr_data)
            assert valid == False
            print(f"  ✓ 无效令牌验证失败: {message}")
            
            expired_start = datetime.utcnow() - timedelta(hours=3)
            expired_end = datetime.utcnow() - timedelta(hours=1)
            
            expired_booking = Booking(
                user_id=user.id,
                facility_id=facility.id,
                purpose='过期预约',
                start_time=expired_start,
                end_time=expired_end,
                status='confirmed'
            )
            expired_booking.generate_qr_token()
            db.session.add(expired_booking)
            db.session.commit()
            
            expired_qr