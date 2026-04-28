import os
from app import create_app, db
from app.models import User, Role, Competition, Facility, Referee

app = create_app(os.getenv('FLASK_ENV', 'development'))

@app.shell_context_processor
def make_shell_context():
    return {
        'db': db,
        'User': User,
        'Role': Role,
        'Competition': Competition,
        'Facility': Facility,
        'Referee': Referee
    }

@app.cli.command('init-db')
def init_db():
    with app.app_context():
        db.create_all()
        print('数据库初始化完成！')

@app.cli.command('create-admin')
def create_admin():
    from werkzeug.security import generate_password_hash
    with app.app_context():
        admin_role = Role.query.filter_by(name='admin').first()
        if not admin_role:
            admin_role = Role(name='admin', description='系统管理员')
            db.session.add(admin_role)
            db.session.commit()
        
        admin = User.query.filter_by(username='admin').first()
        if not admin:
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
            print('管理员账户创建成功！')
            print('用户名: admin')
            print('密码: admin123')
        else:
            print('管理员账户已存在！')

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
