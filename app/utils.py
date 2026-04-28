import uuid
import os
from datetime import datetime
from flask import current_app
from werkzeug.utils import secure_filename
from app import db
from app.models import Notification, Todo

ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx', 'jpg', 'jpeg', 'png', 'gif', 'xls', 'xlsx'}

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def generate_unique_filename(filename):
    ext = filename.rsplit('.', 1)[1].lower() if '.' in filename else ''
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    unique_id = uuid.uuid4().hex[:8]
    if ext:
        return f"{timestamp}_{unique_id}.{ext}"
    return f"{timestamp}_{unique_id}"

def save_file(file, subfolder='uploads'):
    if not file or file.filename == '':
        return None, '没有选择文件'
    
    if not allowed_file(file.filename):
        return None, f'不支持的文件类型。支持的类型: {", ".join(ALLOWED_EXTENSIONS)}'
    
    original_filename = secure_filename(file.filename)
    unique_filename = generate_unique_filename(original_filename)
    
    upload_folder = os.path.join(current_app.config['UPLOAD_FOLDER'], subfolder)
    if not os.path.exists(upload_folder):
        os.makedirs(upload_folder)
    
    file_path = os.path.join(upload_folder, unique_filename)
    file.save(file_path)
    
    relative_path = f'/uploads/{subfolder}/{unique_filename}'
    
    return relative_path, None

def delete_file(file_path):
    if not file_path:
        return
    
    base_path = current_app.config.get('UPLOAD_FOLDER', '')
    if file_path.startswith('/uploads/'):
        file_path = file_path[len('/uploads/'):]
    
    full_path = os.path.join(base_path, file_path)
    
    if os.path.exists(full_path):
        os.remove(full_path)

def send_system_notification(user_id, title, content, notification_type='system',
                               related_type=None, related_id=None):
    from app.blueprints.notification import create_notification
    return create_notification(
        user_id=user_id,
        notification_type=notification_type,
        title=title,
        content=content,
        related_type=related_type,
        related_id=related_id,
        send_email=True
    )

def create_task_todo(user_id, title, description, due_date=None, priority='medium',
                      related_type=None, related_id=None):
    from app.blueprints.notification import create_todo_for_user
    return create_todo_for_user(
        user_id=user_id,
        todo_type='task',
        title=title,
        description=description,
        priority=priority,
        due_date=due_date,
        related_type=related_type,
        related_id=related_id
    )

def format_datetime(dt, format='%Y-%m-%d %H:%M'):
    if not dt:
        return ''
    return dt.strftime(format)

def format_date(date, format='%Y-%m-%d'):
    if not date:
        return ''
    return date.strftime(format)

def format_currency(amount):
    if amount is None:
        return '¥0.00'
    return f'¥{amount:,.2f}'

def get_status_badge_class(status):
    status_classes = {
        'draft': 'badge-secondary',
        'submitted': 'badge-info',
        'approved': 'badge-primary',
        'scheduled': 'badge-info',
        'ongoing': 'badge-warning',
        'completed': 'badge-success',
        'archived': 'badge-dark',
        'pending': 'badge-warning',
        'frozen': 'badge-info',
        'partially_used': 'badge-primary',
        'fully_used': 'badge-success',
        'cancelled': 'badge-danger',
        'checked_in': 'badge-warning',
        'no_show': 'badge-danger',
        'rejected': 'badge-danger'
    }
    return status_classes.get(status, 'badge-secondary')

def get_priority_badge_class(priority):
    priority_classes = {
        'high': 'badge-danger',
        'medium': 'badge-warning',
        'low': 'badge-success'
    }
    return priority_classes.get(priority, 'badge-secondary')

def calculate_age(birth_date):
    if not birth_date:
        return None
    today = datetime.now().date()
    age = today.year - birth_date.year
    if today.month < birth_date.month or (today.month == birth_date.month and today.day < birth_date.day):
        age -= 1
    return age

def generate_qr_code_content(booking):
    return f"BOOKING:{booking.id}:{booking.user_id}:{booking.start_time.strftime('%Y%m%d%H%M')}"

def validate_qr_code(content, booking):
    expected = generate_qr_code_content(booking)
    return content == expected

def paginate_query(query, page, per_page=20):
    return query.paginate(page=page, per_page=per_page, error_out=False)
