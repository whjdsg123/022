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

equipment_borrowings = db.Table('equipment_borrowings',
    db.Column('equipment_id', db.Integer, db.ForeignKey('equipment.id'), primary_key=True),
    db.Column('borrowing_id', db.Integer, db.ForeignKey('borrowings.id'), primary_key=True)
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
    borrowings = db.relationship('Borrowing', backref='user', lazy='dynamic')
    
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
    schedules = db.relationship('CompetitionSchedule', backref='facility', lazy='dynamic')
    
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

class Equipment(db.Model):
    __tablename__ = 'equipment'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    equipment_type = db.Column(db.String(50), nullable=False, index=True)
    brand = db.Column(db.String(100))
    model = db.Column(db.String(100))
    serial_number = db.Column(db.String(100), unique=True)
    
    total_quantity = db.Column(db.Integer, default=1)
    available_quantity = db.Column(db.Integer, default=1)
    
    purchase_date = db.Column(db.Date)
    purchase_price = db.Column(db.Float)
    condition = db.Column(db.String(50), default='good')
    location = db.Column(db.String(100))
    
    description = db.Column(db.Text)
    image_path = db.Column(db.String(500))
    
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    borrowings = db.relationship('Borrowing', secondary=equipment_borrowings, 
                                  backref=db.backref('equipment_items', lazy='dynamic'))
    
    def can_borrow(self, quantity=1):
        return self.available_quantity >= quantity and self.is_active
    
    def borrow(self, quantity=1):
        if not self.can_borrow(quantity):
            return False, '库存不足或器材不可用'
        self.available_quantity -= quantity
        db.session.commit()
        return True, '借用成功'
    
    def return_equipment(self, quantity=1):
        self.available_quantity = min(self.available_quantity + quantity, self.total_quantity)
        db.session.commit()
        return True, '归还成功'
    
    def __repr__(self):
        return f'<Equipment {self.name}>'

class Borrowing(db.Model):
    __tablename__ = 'borrowings'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    borrowing_type = db.Column(db.String(50), default='personal')
    purpose = db.Column(db.String(200))
    
    scheduled_borrow_date = db.Column(db.DateTime, nullable=False)
    scheduled_return_date = db.Column(db.DateTime, nullable=False)
    
    actual_borrow_date = db.Column(db.DateTime)
    actual_return_date = db.Column(db.DateTime)
    
    status = db.Column(db.String(20), default='pending', index=True)
    quantity = db.Column(db.Integer, default=1)
    
    approved_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    approved_at = db.Column(db.DateTime)
    
    notes = db.Column(db.Text)
    damage_report = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def approve(self, approver_id):
        if self.status != 'pending':
            return False, '只能审批待审批的借用申请'
        self.status = 'approved'
        self.approved_by = approver_id
        self.approved_at = datetime.utcnow()
        db.session.commit()
        return True, '审批通过'
    
    def borrow_out(self):
        if self.status != 'approved':
            return False, '只有已审批的申请才能借出'
        for item in self.equipment_items:
            if not item.can_borrow(self.quantity):
                return False, f'器材 {item.name} 库存不足'
        for item in self.equipment_items:
            item.borrow(self.quantity)
        self.status = 'borrowed'
        self.actual_borrow_date = datetime.utcnow()
        db.session.commit()
        return True, '借出成功'
    
    def return_item(self, damage_report=None):
        if self.status != 'borrowed':
            return False, '只有已借出的器材才能归还'
        for item in self.equipment_items:
            item.return_equipment(self.quantity)
        self.status = 'returned'
        self.actual_return_date = datetime.utcnow()
        if damage_report:
            self.damage_report = damage_report
        db.session.commit()
        return True, '归还成功'
    
    def cancel(self):
        if self.status not in ['pending', 'approved']:
            return False, '当前状态不能取消'
        self.status = 'cancelled'
        db.session.commit()
        return True, '已取消'
    
    def is_overdue(self):
        if self.status != 'borrowed':
            return False
        return datetime.utcnow() > self.scheduled_return_date
    
    def __repr__(self):
        return f'<Borrowing {self.id}>'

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
    
    def get_active_budget(self, budget_type=None):
        query = Budget.query.filter_by(
            competition_id=self.id,
            status='approved'
        )
        if budget_type:
            query = query.filter_by(budget_type=budget_type)
        return query.first()
    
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
    
    frozen_budget_id = db.Column(db.Integer, db.ForeignKey('budgets.id'))
    frozen_amount = db.Column(db.Float, default=0)
    is_budget_frozen = db.Column(db.Boolean, default=False)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def calculate_venue_cost(self):
        if not self.facility:
            return 0
        duration_hours = (self.end_time - self.start_time).total_seconds() / 3600
        return self.facility.hourly_rate * duration_hours
    
    def calculate_referee_cost(self):
        if not self.referee:
            return 0
        duration_days = (self.end_time.date() - self.start_time.date()).days + 1
        return self.referee.daily_rate * duration_days
    
    def freeze_budget(self):
        if self.is_budget_frozen:
            return False, '预算已冻结'
        
        competition = self.competition
        venue_cost = self.calculate_venue_cost()
        referee_cost = self.calculate_referee_cost()
        total_cost = venue_cost + referee_cost
        
        if total_cost <= 0:
            return False, '无需冻结预算'
        
        budget = None
        if venue_cost > 0:
            budget = competition.get_active_budget('venue')
        if not budget and referee_cost > 0:
            budget = competition.get_active_budget('referee')
        if not budget:
            budget = competition.get_active_budget()
        
        if not budget:
            return False, '没有可用的预算'
        
        if budget.remaining_amount < total_cost:
            return False, f'预算不足。需要: ¥{total_cost:.2f}，剩余: ¥{budget.remaining_amount:.2f}'
        
        budget.remaining_amount -= total_cost
        budget.frozen_amount += total_cost
        
        if budget.status == 'approved':
            budget.status = 'frozen'
        
        self.frozen_budget_id = budget.id
        self.frozen_amount = total_cost
        self.is_budget_frozen = True
        
        db.session.commit()
        return True, f'预算冻结成功: ¥{total_cost:.2f}'
    
    def unfreeze_budget(self):
        if not self.is_budget_frozen or self.frozen_amount <= 0:
            return False, '没有冻结的预算'
        
        budget = Budget.query.get(self.frozen_budget_id)
        if not budget:
            return False, '预算不存在'
        
        amount_to_unfreeze = self.frozen_amount
        
        budget.frozen_amount -= amount_to_unfreeze
        budget.remaining_amount += amount_to_unfreeze
        
        if budget.frozen_amount == 0 and budget.used_amount > 0:
            budget.status = 'partially_used'
        elif budget.frozen_amount == 0 and budget.used_amount == 0:
            budget.status = 'approved'
        
        self.is_budget_frozen = False
        self.frozen_amount = 0
        self.frozen_budget_id = None
        
        db.session.commit()
        return True, f'预算解冻成功: ¥{amount_to_unfreeze:.2f}'
    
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
    frozen_schedules = db.relationship('CompetitionSchedule', backref='frozen_budget', lazy='dynamic')
    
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
        elif self.frozen_amount == 0 and self.used_amount == 0:
            self.status = 'approved'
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
    
    def get_utilization_rate(self):
        if self.total_amount <= 0:
            return 0
        return (self.used_amount + self.frozen_amount) / self.total_amount * 100
    
    def __repr__(self):
        return f'<Budget {self.name}>'

class Expense(db.Model):
    __tablename__ = 'expenses'
    
    id = db.Column(db.Integer, primary_key=True)
    budget_id = db.Column(db.Integer, db.ForeignKey('budgets.id'), nullable=False)
    expense_type = db.Column(db.String(50))
    description = db.Column(db.Text)
    amount = db.Column(db.Float, nullable=False)
    
    schedule_id = db.Column(db.Integer, db.ForeignKey('competition_schedules.id'))
    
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
    
    def check_duplicate(self, global_check=True):
        duplicates = []
        
        athlete_query = Claim.query.filter(
            Claim.athlete_id == self.athlete_id,
            Claim.event_name == self.event_name,
            Claim.id != self.id,
            Claim.status.in_(['approved', 'pending'])
        )
        
        if self.score:
            athlete_query = athlete_query.filter(Claim.score == self.score)
        if self.time_result:
            athlete_query = athlete_query.filter(Claim.time_result == self.time_result)
        
        athlete_duplicate = athlete_query.first()
        if athlete_duplicate:
            duplicates.append({
                'type': 'self_duplicate',
                'claim': athlete_duplicate,
                'reason': f'您已提交过相同成绩的申请（ID: {athlete_duplicate.id}）'
            })
        
        if global_check:
            if self.is_record_breaking and self.record_type and self.record_value:
                global_query = Claim.query.filter(
                    Claim.competition_id == self.competition_id,
                    Claim.event_name == self.event_name,
                    Claim.is_record_breaking == True,
                    Claim.record_type == self.record_type,
                    Claim.id != self.id,
                    Claim.status.in_(['approved', 'pending'])
                )
                
                if self.record_value:
                    global_query = global_query.filter(Claim.record_value == self.record_value)
                
                global_duplicates = global_query.all()
                for dup in global_duplicates:
                    duplicates.append({
                        'type': 'global_duplicate',
                        'claim': dup,
                        'reason': f'发现相同纪录申请：运动员 {dup.athlete.name} 已在同一赛事中申请相同的{dup.record_type}纪录（ID: {dup.id}）'
                    })
            
            if self.competition_id and self.result_id:
                result_query = Claim.query.filter(
                    Claim.result_id == self.result_id,
                    Claim.id != self.id,
                    Claim.status.in_(['approved', 'pending'])
                )
                result_duplicate = result_query.first()
                if result_duplicate:
                    duplicates.append({
                        'type': 'result_duplicate',
                        'claim': result_duplicate,
                        'reason': f'该成绩记录已被运动员 {result_duplicate.athlete.name} 认领（ID: {result_duplicate.id}）'
                    })
        
        if duplicates:
            self.is_duplicate = True
            self.duplicate_reason = '; '.join([d['reason'] for d in duplicates])
            db.session.commit()
            return True, duplicates
        
        return False, []
    
    def get_duplicate_details(self):
        if not self.is_duplicate:
            return None
        return self.duplicate_reason
    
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
    qr_token = db.Column(db.String(64), unique=True)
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
    
    def generate_qr_token(self):
        import secrets
        self.qr_token = secrets.token_hex(32)
        db.session.commit()
        return self.qr_token
    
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
        import json
        from flask import current_app
        
        if not self.qr_token:
            self.generate_qr_token()
        
        qr_data = json.dumps({
            'type': 'booking',
            'id': self.id,
            'user_id': self.user_id,
            'token': self.qr_token,
            'start_time': self.start_time.strftime('%Y%m%d%H%M'),
            'facility_id': self.facility_id
        })
        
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
    
    def validate_qr_token(self, token):
        return self.qr_token and self.qr_token == token
    
    @staticmethod
    def verify_qr_code(qr_content):
        import json
        try:
            data = json.loads(qr_content)
            if data.get('type') != 'booking':
                return False, None, '无效的二维码类型'
            
            booking = Booking.query.get(data.get('id'))
            if not booking:
                return False, None, '预约不存在'
            
            if not booking.validate_qr_token(data.get('token')):
                return False, None, '二维码验证失败'
            
            if booking.status not in ['confirmed', 'checked_in']:
                return False, booking, f'预约状态无效: {booking.get_status_info()}'
            
            now = datetime.utcnow()
            start_window = booking.start_time - timedelta(minutes=30)
            end_window = booking.end_time + timedelta(minutes=30)
            
            if now < start_window:
                return False, booking, '未到入场时间'
            
            if now > end_window:
                return False, booking, '预约已过期'
            
            return True, booking, '验证通过'
            
        except json.JSONDecodeError:
            return False, None, '无效的二维码格式'
        except Exception as e:
            return False, None, f'验证出错: {str(e)}'
    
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
    
    def is_overdue(self):
        if self.is_completed or not self.due_date:
            return False
        return datetime.utcnow() > self.due_date
    
    def __repr__(self):
        return f'<Todo {self.title}>'
