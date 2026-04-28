from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app import db

user_roles = db.Table('user_roles',
    db.Column('user_id', db.Integer, db.ForeignKey('users.id'), primary_key=True),
    db.Column('role_id', db.Integer, db.ForeignKey('roles.id'), primary_key=True)
)

competition_referees = db.Table('competition_referees',
    db.Column('competition_id', db.Integer, db.ForeignKey('competitions.id'), primary_key=True),
    db.Column('referee_id', db.Integer, db.ForeignKey('referees.id'), primary_key=True)
)

competition_athletes = db.Table('competition_athletes',
    db.Column('competition_id', db.Integer, db.ForeignKey('competitions.id'), primary_key=True),
    db.Column('athlete_id', db.Integer, db.ForeignKey('users.id'), primary_key=True)
)

class Role(db.Model):
    __tablename__ = 'roles'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    description = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<Role {self.name}>'

class User(db.Model, UserMixin):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    name = db.Column(db.String(80), nullable=False)
    phone = db.Column(db.String(20))
    avatar = db.Column(db.String(200))
    level = db.Column(db.String(20), default='regular')
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    
    roles = db.relationship('Role', secondary=user_roles, backref=db.backref('users', lazy='dynamic'))
    claims = db.relationship('Claim', backref='athlete', lazy='dynamic', foreign_keys='Claim.athlete_id')
    bookings = db.relationship('Booking', backref='user', lazy='dynamic')
    notifications = db.relationship('Notification', backref='user', lazy='dynamic')
    todos = db.relationship('Todo', backref='user', lazy='dynamic')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def has_role(self, role_name):
        return any(role.name == role_name for role in self.roles)
    
    def get_level_info(self):
        from config import Config
        return Config.USER_LEVELS.get(self.level, Config.USER_LEVELS['guest'])
    
    def __repr__(self):
        return f'<User {self.username}>'

class Referee(db.Model):
    __tablename__ = 'referees'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    phone = db.Column(db.String(20))
    level = db.Column(db.String(20), nullable=False)
    daily_rate = db.Column(db.Float, nullable=False)
    specializations = db.Column(db.String(500))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def get_level_info(self):
        from config import Config
        return Config.REFEREE_LEVELS.get(self.level, {})
    
    def __repr__(self):
        return f'<Referee {self.name}>'

class Facility(db.Model):
    __tablename__ = 'facilities'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    facility_type = db.Column(db.String(50), nullable=False, index=True)
    capacity = db.Column(db.Integer, default=10)
    hourly_rate = db.Column(db.Float, nullable=False)
    description = db.Column(db.Text)
    equipment = db.Column(db.String(500))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    bookings = db.relationship('Booking', backref='facility', lazy='dynamic')
    
    def get_type_info(self):
        from config import Config
        return Config.FACILITY_TYPES.get(self.facility_type, {})
    
    def is_available(self, start_time, end_time, exclude_booking_id=None):
        query = Booking.query.filter(
            Booking.facility_id == self.id,
            Booking.status.in_(['confirmed', 'checked_in', 'ongoing']),
            Booking.start_time < end_time,
            Booking.end_time > start_time
        )
        if exclude_booking_id:
            query = query.filter(Booking.id != exclude_booking_id)
        return query.first() is None
    
    def __repr__(self):
        return f'<Facility {self.name}>'

class Competition(db.Model):
    __tablename__ = 'competitions'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    sport_type = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text)
    organizer = db.Column(db.String(200))
    status = db.Column(db.String(20), default='draft', index=True)
    
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    registration_deadline = db.Column(db.Date)
    
    venue = db.Column(db.String(200))
    max_participants = db.Column(db.Integer)
    
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    approved_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    approved_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    referees = db.relationship('Referee', secondary=competition_referees, backref=db.backref('competitions', lazy='dynamic'))
    athletes = db.relationship('User', secondary=competition_athletes, backref=db.backref('competitions_participated', lazy='dynamic'))
    budgets = db.relationship('Budget', backref='competition', lazy='dynamic')
    results = db.relationship('Result', backref='competition', lazy='dynamic')
    documents = db.relationship('CompetitionDocument', backref='competition', lazy='dynamic')
    schedules = db.relationship('CompetitionSchedule', backref='competition', lazy='dynamic')
    
    def get_status_info(self):
        from config import Config
        return Config.COMPETITION_STATUSES.get(self.status, {})
    
    def can_edit(self, user):
        if user.has_role('admin'):
            return True
        return self.created_by == user.id and self.status in ['draft', 'submitted']
    
    def __repr__(self):
        return f'<Competition {self.name}>'

class CompetitionSchedule(db.Model):
    __tablename__ = 'competition_schedules'
    
    id = db.Column(db.Integer, primary_key=True)
    competition_id = db.Column(db.Integer, db.ForeignKey('competitions.id'), nullable=False)
    schedule_type = db.Column(db.String(50))
    event_name = db.Column(db.String(200))
    facility_id = db.Column(db.Integer, db.ForeignKey('facilities.id'))
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime, nullable=False)
    referee_id = db.Column(db.Integer, db.ForeignKey('referees.id'))
    max_participants = db.Column(db.Integer)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<Schedule {self.event_name}>'

class CompetitionDocument(db.Model):
    __tablename__ = 'competition_documents'
    
    id = db.Column(db.Integer, primary_key=True)
    competition_id = db.Column(db.Integer, db.ForeignKey('competitions.id'), nullable=False)
    document_type = db.Column(db.String(50))
    file_name = db.Column(db.String(200), nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    file_size = db.Column(db.Integer)
    uploaded_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<Document {self.file_name}>'

class Budget(db.Model):
    __tablename__ = 'budgets'
    
    id = db.Column(db.Integer, primary_key=True)
    competition_id = db.Column(db.Integer, db.ForeignKey('competitions.id'), nullable=False)
    budget_type = db.Column(db.String(50), nullable=False)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    
    total_amount = db.Column(db.Float, nullable=False)
    frozen_amount = db.Column(db.Float, default=0)
    used_amount = db.Column(db.Float, default=0)
    remaining_amount = db.Column(db.Float, default=0)
    
    status = db.Column(db.String(20), default='pending', index=True)
    approved_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    approved_at = db.Column(db.DateTime)
    
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    expenses = db.relationship('Expense', backref='budget', lazy='dynamic')
    
    def get_status_info(self):
        from config import Config
        return Config.BUDGET_STATUSES.get(self.status, {})
    
    def freeze(self, amount):
        if self.remaining_amount < amount:
            return False, '剩余预算不足'
        self.remaining_amount -= amount
        self.frozen_amount += amount
        if self.status == 'approved':
            self.status = 'frozen'
        db.session.commit()
        return True, '冻结成功'
    
    def unfreeze(self, amount):
        if self.frozen_amount < amount:
            return False, '冻结金额不足'
        self.frozen_amount -= amount
        self.remaining_amount += amount
        if self.frozen_amount == 0 and self.used_amount > 0:
            self.status = 'partially_used'
        db.session.commit()
        return True, '解冻成功'
    
    def use(self, amount):
        if self.frozen_amount < amount:
            return False, '冻结金额不足'
        self.frozen_amount -= amount
        self.used_amount += amount
        if self.remaining_amount + self.frozen_amount == 0:
            self.status = 'fully_used'
        elif self.used_amount > 0:
            self.status = 'partially_used'
        db.session.commit()
        return True, '使用成功'
    
    def __repr__(self):
        return f'<Budget {self.name}>'

class Expense(db.Model):
    __tablename__ = 'expenses'
    
    id = db.Column(db.Integer, primary_key=True)
    budget_id = db.Column(db.Integer, db.ForeignKey('budgets.id'), nullable=False)
    expense_type = db.Column(db.String(50))
    description = db.Column(db.Text)
    amount = db.Column(db.Float, nullable=False)
    
    applicant_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    approved_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    approved_at = db.Column(db.DateTime)
    
    status = db.Column(db.String(20), default='pending', index=True)
    receipt_path = db.Column(db.String(500))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<Expense {self.amount}>'

class Claim(db.Model):
    __tablename__ = 'claims'
    
    id = db.Column(db.Integer, primary_key=True)
    athlete_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    competition_id = db.Column(db.Integer, db.ForeignKey('competitions.id'))
    result_id = db.Column(db.Integer, db.ForeignKey('results.id'))
    
    claim_type = db.Column(db.String(50), default='performance')
    event_name = db.Column(db.String(200))
    achievement_type = db.Column(db.String(100))
    score = db.Column(db.Float)
    time_result = db.Column(db.String(50))
    is_record_breaking = db.Column(db.Boolean, default=False)
    record_type = db.Column(db.String(50))
    record_value = db.Column(db.Float)
    
    evidence_path = db.Column(db.String(500))
    status = db.Column(db.String(20), default='pending', index=True)
    review_comment = db.Column(db.Text)
    reviewed_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    reviewed_at = db.Column(db.DateTime)
    
    is_duplicate = db.Column(db.Boolean, default=False)
    duplicate_reason = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def get_status_info(self):
        from config import Config
        return Config.CLAIM_STATUSES.get(self.status, {})
    
    def check_duplicate(self):
        query = Claim.query.filter(
            Claim.athlete_id == self.athlete_id,
            Claim.event_name == self.event_name,
            Claim.achievement_type == self.achievement_type,
            Claim.id != self.id,
            Claim.status.in_(['approved', 'pending'])
        )
        
        if self.score:
            query = query.filter(Claim.score == self.score)
        if self.time_result:
            query = query.filter(Claim.time_result == self.time_result)
        
        duplicate = query.first()
        if duplicate:
            self.is_duplicate = True
            self.duplicate_reason = f'发现重复申请：ID {duplicate.id}'
            db.session.commit()
            return True, duplicate
        return False, None
    
    def __repr__(self):
        return f'<Claim {self.event_name}>'

class Result(db.Model):
    __tablename__ = 'results'
    
    id = db.Column(db.Integer, primary_key=True)
    competition_id = db.Column(db.Integer, db.ForeignKey('competitions.id'), nullable=False)
    event_name = db.Column(db.String(200), nullable=False)
    
    athlete_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    athlete_name = db.Column(db.String(100))
    team_name = db.Column(db.String(100))
    
    rank = db.Column(db.Integer)
    score = db.Column(db.Float)
    time_result = db.Column(db.String(50))
    is_record_breaking = db.Column(db.Boolean, default=False)
    record_type = db.Column(db.String(50))
    
    notes = db.Column(db.Text)
    verified_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    verified_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    claims = db.relationship('Claim', backref='result', lazy='dynamic')
    
    def __repr__(self):
        return f'<Result {self.event_name} - {self.athlete_name}>'

class Booking(db.Model):
    __tablename__ = 'bookings'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    facility_id = db.Column(db.Integer, db.ForeignKey('facilities.id'), nullable=False)
    competition_id = db.Column(db.Integer, db.ForeignKey('competitions.id'))
    
    purpose = db.Column(db.String(200))
    participants_count = db.Column(db.Integer, default=1)
    
    start_time = db.Column(db.DateTime, nullable=False, index=True)
    end_time = db.Column(db.DateTime, nullable=False)
    
    status = db.Column(db.String(20), default='pending', index=True)
    total_amount = db.Column(db.Float, default=0)
    actual_amount = db.Column(db.Float)
    
    qr_code = db.Column(db.String(200))
    check_in_time = db.Column(db.DateTime)
    check_out_time = db.Column(db.DateTime)
    actual_duration = db.Column(db.Float)
    
    cancelled_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    cancelled_at = db.Column(db.DateTime)
    cancel_reason = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def get_status_info(self):
        from config import Config
        return Config.BOOKING_STATUSES.get(self.status, {})
    
    def calculate_amount(self):
        facility = self.facility
        duration_hours = (self.end_time - self.start_time).total_seconds() / 3600
        self.total_amount = facility.hourly_rate * duration_hours
        return self.total_amount
    
    def check_in(self):
        if self.status != 'confirmed':
            return False, '只有已确认的预约才能入场'
        self.status = 'checked_in'
        self.check_in_time = datetime.utcnow()
        db.session.commit()
        return True, '入场成功'
    
    def check_out(self):
        if self.status != 'checked_in':
            return False, '只有已入场的预约才能退场'
        self.status = 'completed'
        self.check_out_time = datetime.utcnow()
        if self.check_in_time:
            self.actual_duration = (self.check_out_time - self.check_in_time).total_seconds() / 3600
        db.session.commit()
        return True, '退场成功'
    
    def generate_qr_code(self):
        import qrcode
        import os
        from flask import current_app
        
        qr_data = f"BOOKING:{self.id}:{self.user_id}:{self.start_time.strftime('%Y%m%d%H%M')}"
        
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(qr_data)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        
        qr_folder = os.path.join(current_app.config['UPLOAD_FOLDER'], 'qrcodes')
        if not os.path.exists(qr_folder):
            os.makedirs(qr_folder)
        
        qr_filename = f"booking_{self.id}.png"
        qr_path = os.path.join(qr_folder, qr_filename)
        img.save(qr_path)
        
        self.qr_code = f"/uploads/qrcodes/{qr_filename}"
        db.session.commit()
        
        return self.qr_code
    
    def __repr__(self):
        return f'<Booking {self.id}>'

class Notification(db.Model):
    __tablename__ = 'notifications'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    notification_type = db.Column(db.String(50), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text)
    
    is_read = db.Column(db.Boolean, default=False)
    read_at = db.Column(db.DateTime)
    
    is_email_sent = db.Column(db.Boolean, default=False)
    email_sent_at = db.Column(db.DateTime)
    
    related_type = db.Column(db.String(50))
    related_id = db.Column(db.Integer)
    
    scheduled_send_time = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def mark_as_read(self):
        if not self.is_read:
            self.is_read = True
            self.read_at = datetime.utcnow()
            db.session.commit()
    
    def __repr__(self):
        return f'<Notification {self.title}>'

class Todo(db.Model):
    __tablename__ = 'todos'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    todo_type = db.Column(db.String(50), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    
    priority = db.Column(db.String(20), default='medium')
    due_date = db.Column(db.DateTime)
    
    is_completed = db.Column(db.Boolean, default=False)
    completed_at = db.Column(db.DateTime)
    
    related_type = db.Column(db.String(50))
    related_id = db.Column(db.Integer)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def complete(self):
        if not self.is_completed:
            self.is_completed = True
            self.completed_at = datetime.utcnow()
            db.session.commit()
    
    def __repr__(self):
        return f'<Todo {self.title}>'
