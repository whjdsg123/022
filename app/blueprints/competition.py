from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_required, current_user
from datetime import datetime, date
from app import db
from app.models import (
    Competition, CompetitionSchedule, CompetitionDocument,
    Referee, Facility, Budget, User, Result
)

competition = Blueprint('competition', __name__)

@competition.route('/')
@login_required
def list():
    status = request.args.get('status')
    query = Competition.query
    
    if status:
        query = query.filter_by(status=status)
    
    if not current_user.has_role('admin'):
        query = query.filter(
            (Competition.created_by == current_user.id) |
            (Competition.status.in_(['approved', 'scheduled', 'ongoing', 'completed']))
        )
    
    competitions = query.order_by(Competition.created_at.desc()).all()
    
    return render_template('competition/list.html', competitions=competitions)

@competition.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    if request.method == 'POST':
        start_date = datetime.strptime(request.form.get('start_date'), '%Y-%m-%d').date()
        end_date = datetime.strptime(request.form.get('end_date'), '%Y-%m-%d').date()
        
        if end_date < start_date:
            flash('结束日期不能早于开始日期', 'danger')
            return redirect(url_for('competition.create'))
        
        comp = Competition(
            name=request.form.get('name'),
            sport_type=request.form.get('sport_type'),
            description=request.form.get('description'),
            organizer=request.form.get('organizer'),
            start_date=start_date,
            end_date=end_date,
            registration_deadline=datetime.strptime(request.form.get('registration_deadline'), '%Y-%m-%d').date() if request.form.get('registration_deadline') else None,
            venue=request.form.get('venue'),
            max_participants=request.form.get('max_participants', type=int),
            status='draft',
            created_by=current_user.id
        )
        
        db.session.add(comp)
        db.session.commit()
        
        flash('赛事创建成功！', 'success')
        return redirect(url_for('competition.detail', id=comp.id))
    
    referees = Referee.query.filter_by(is_active=True).all()
    facilities = Facility.query.filter_by(is_active=True).all()
    
    return render_template('competition/form.html', 
                           competition=None, 
                           referees=referees,
                           facilities=facilities,
                           action='create')

@competition.route('/<int:id>')
@login_required
def detail(id):
    comp = Competition.query.get_or_404(id)
    schedules = CompetitionSchedule.query.filter_by(competition_id=id).order_by(CompetitionSchedule.start_time).all()
    documents = CompetitionDocument.query.filter_by(competition_id=id).all()
    budgets = Budget.query.filter_by(competition_id=id).all()
    results = Result.query.filter_by(competition_id=id).order_by(Result.rank).all()
    
    return render_template('competition/detail.html', 
                           competition=comp,
                           schedules=schedules,
                           documents=documents,
                           budgets=budgets,
                           results=results)

@competition.route('/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit(id):
    comp = Competition.query.get_or_404(id)
    
    if not comp.can_edit(current_user):
        flash('您没有权限编辑此赛事', 'danger')
        return redirect(url_for('competition.detail', id=id))
    
    if request.method == 'POST':
        comp.name = request.form.get('name')
        comp.sport_type = request.form.get('sport_type')
        comp.description = request.form.get('description')
        comp.organizer = request.form.get('organizer')
        comp.start_date = datetime.strptime(request.form.get('start_date'), '%Y-%m-%d').date()
        comp.end_date = datetime.strptime(request.form.get('end_date'), '%Y-%m-%d').date()
        comp.registration_deadline = datetime.strptime(request.form.get('registration_deadline'), '%Y-%m-%d').date() if request.form.get('registration_deadline') else None
        comp.venue = request.form.get('venue')
        comp.max_participants = request.form.get('max_participants', type=int)
        
        db.session.commit()
        flash('赛事更新成功！', 'success')
        return redirect(url_for('competition.detail', id=id))
    
    referees = Referee.query.filter_by(is_active=True).all()
    facilities = Facility.query.filter_by(is_active=True).all()
    
    return render_template('competition/form.html', 
                           competition=comp, 
                           referees=referees,
                           facilities=facilities,
                           action='edit')

@competition.route('/<int:id>/submit', methods=['POST'])
@login_required
def submit(id):
    comp = Competition.query.get_or_404(id)
    
    if comp.status != 'draft':
        flash('只能提交草稿状态的赛事', 'danger')
        return redirect(url_for('competition.detail', id=id))
    
    comp.status = 'submitted'
    db.session.commit()
    
    flash('赛事已提交审核！', 'success')
    return redirect(url_for('competition.detail', id=id))

@competition.route('/<int:id>/approve', methods=['POST'])
@login_required
def approve(id):
    if not current_user.has_role('admin'):
        flash('只有管理员可以审批赛事', 'danger')
        return redirect(url_for('competition.list'))
    
    comp = Competition.query.get_or_404(id)
    
    if comp.status != 'submitted':
        flash('只能审批已提交的赛事', 'danger')
        return redirect(url_for('competition.detail', id=id))
    
    comp.status = 'approved'
    comp.approved_by = current_user.id
    comp.approved_at = datetime.utcnow()
    
    db.session.commit()
    
    flash('赛事已批准！', 'success')
    return redirect(url_for('competition.detail', id=id))

@competition.route('/<int:id>/schedule', methods=['GET', 'POST'])
@login_required
def schedule(id):
    comp = Competition.query.get_or_404(id)
    
    if comp.status not in ['approved', 'scheduled']:
        flash('只有已批准的赛事才能进行编排', 'danger')
        return redirect(url_for('competition.detail', id=id))
    
    if request.method == 'POST':
        start_time = datetime.strptime(request.form.get('start_time'), '%Y-%m-%dT%H:%M')
        end_time = datetime.strptime(request.form.get('end_time'), '%Y-%m-%dT%H:%M')
        
        if end_time <= start_time:
            flash('结束时间必须晚于开始时间', 'danger')
            return redirect(url_for('competition.schedule', id=id))
        
        auto_freeze = request.form.get('auto_freeze') == 'on'
        
        schedule = CompetitionSchedule(
            competition_id=comp.id,
            schedule_type=request.form.get('schedule_type'),
            event_name=request.form.get('event_name'),
            facility_id=request.form.get('facility_id', type=int),
            start_time=start_time,
            end_time=end_time,
            referee_id=request.form.get('referee_id', type=int),
            max_participants=request.form.get('max_participants', type=int),
            notes=request.form.get('notes')
        )
        
        db.session.add(schedule)
        db.session.flush()
        
        if auto_freeze:
            success, message = schedule.freeze_budget()
            if success:
                flash(f'赛程添加成功！{message}', 'success')
            else:
                db.session.rollback()
                flash(f'赛程创建失败：{message}', 'danger')
                return redirect(url_for('competition.schedule', id=id))
        else:
            flash('赛程添加成功！预算未自动冻结，请手动冻结预算。', 'warning')
        
        comp.status = 'scheduled'
        db.session.commit()
        
        return redirect(url_for('competition.schedule', id=id))
    
    schedules = CompetitionSchedule.query.filter_by(competition_id=id).order_by(CompetitionSchedule.start_time).all()
    referees = Referee.query.filter_by(is_active=True).all()
    facilities = Facility.query.filter_by(is_active=True).all()
    
    return render_template('competition/schedule.html',
                           competition=comp,
                           schedules=schedules,
                           referees=referees,
                           facilities=facilities)

@competition.route('/<int:id>/start', methods=['POST'])
@login_required
def start(id):
    comp = Competition.query.get_or_404(id)
    
    if comp.status != 'scheduled':
        flash('只有已编排的赛事才能开始', 'danger')
        return redirect(url_for('competition.detail', id=id))
    
    comp.status = 'ongoing'
    db.session.commit()
    
    flash('赛事已开始！', 'success')
    return redirect(url_for('competition.detail', id=id))

@competition.route('/<int:id>/complete', methods=['POST'])
@login_required
def complete(id):
    comp = Competition.query.get_or_404(id)
    
    if comp.status != 'ongoing':
        flash('只有进行中的赛事才能完成', 'danger')
        return redirect(url_for('competition.detail', id=id))
    
    comp.status = 'completed'
    db.session.commit()
    
    flash('赛事已完成！', 'success')
    return redirect(url_for('competition.detail', id=id))

@competition.route('/<int:id>/archive', methods=['POST'])
@login_required
def archive(id):
    if not current_user.has_role('admin'):
        flash('只有管理员可以归档赛事', 'danger')
        return redirect(url_for('competition.list'))
    
    comp = Competition.query.get_or_404(id)
    
    if comp.status != 'completed':
        flash('只有已完成的赛事才能归档', 'danger')
        return redirect(url_for('competition.detail', id=id))
    
    comp.status = 'archived'
    db.session.commit()
    
    flash('赛事已归档！', 'success')
    return redirect(url_for('competition.list'))

@competition.route('/<int:id>/add-athlete', methods=['POST'])
@login_required
def add_athlete(id):
    comp = Competition.query.get_or_404(id)
    
    if comp.status not in ['approved', 'scheduled']:
        flash('当前状态不允许添加运动员', 'danger')
        return redirect(url_for('competition.detail', id=id))
    
    athlete_id = request.form.get('athlete_id', type=int)
    athlete = User.query.get(athlete_id)
    
    if not athlete:
        flash('运动员不存在', 'danger')
        return redirect(url_for('competition.detail', id=id))
    
    if athlete in comp.athletes:
        flash('该运动员已在参赛名单中', 'warning')
        return redirect(url_for('competition.detail', id=id))
    
    comp.athletes.append(athlete)
    db.session.commit()
    
    flash('运动员添加成功！', 'success')
    return redirect(url_for('competition.detail', id=id))

@competition.route('/api/list')
@login_required
def api_list():
    status = request.args.get('status')
    query = Competition.query
    
    if status:
        query = query.filter_by(status=status)
    
    if not current_user.has_role('admin'):
        query = query.filter(
            (Competition.created_by == current_user.id) |
            (Competition.status.in_(['approved', 'scheduled', 'ongoing', 'completed']))
        )
    
    competitions = query.order_by(Competition.created_at.desc()).all()
    
    result = []
    for comp in competitions:
        result.append({
            'id': comp.id,
            'name': comp.name,
            'sport_type': comp.sport_type,
            'status': comp.status,
            'start_date': comp.start_date.isoformat(),
            'end_date': comp.end_date.isoformat(),
            'venue': comp.venue
        })
    
    return jsonify({'success': True, 'competitions': result})

@competition.route('/<int:id>/schedule/<int:schedule_id>/freeze-budget', methods=['POST'])
@login_required
def freeze_schedule_budget(id, schedule_id):
    schedule = CompetitionSchedule.query.get_or_404(schedule_id)
    
    if schedule.competition_id != id:
        flash('赛程不属于该赛事', 'danger')
        return redirect(url_for('competition.schedule', id=id))
    
    success, message = schedule.freeze_budget()
    if success:
        flash(message, 'success')
    else:
        flash(message, 'danger')
    
    return redirect(url_for('competition.schedule', id=id))

@competition.route('/<int:id>/schedule/<int:schedule_id>/unfreeze-budget', methods=['POST'])
@login_required
def unfreeze_schedule_budget(id, schedule_id):
    schedule = CompetitionSchedule.query.get_or_404(schedule_id)
    
    if schedule.competition_id != id:
        flash('赛程不属于该赛事', 'danger')
        return redirect(url_for('competition.schedule', id=id))
    
    success, message = schedule.unfreeze_budget()
    if success:
        flash(message, 'success')
    else:
        flash(message, 'danger')
    
    return redirect(url_for('competition.schedule', id=id))

@competition.route('/api/<int:id>')
@login_required
def api_detail(id):
    comp = Competition.query.get_or_404(id)
    
    schedules = CompetitionSchedule.query.filter_by(competition_id=id).order_by(CompetitionSchedule.start_time).all()
    schedule_list = []
    for s in schedules:
        schedule_list.append({
            'id': s.id,
            'event_name': s.event_name,
            'start_time': s.start_time.isoformat(),
            'end_time': s.end_time.isoformat(),
            'facility_id': s.facility_id,
            'referee_id': s.referee_id,
            'venue_cost': s.calculate_venue_cost(),
            'referee_cost': s.calculate_referee_cost(),
            'is_budget_frozen': s.is_budget_frozen,
            'frozen_amount': s.frozen_amount
        })
    
    return jsonify({
        'success': True,
        'competition': {
            'id': comp.id,
            'name': comp.name,
            'sport_type': comp.sport_type,
            'description': comp.description,
            'organizer': comp.organizer,
            'status': comp.status,
            'start_date': comp.start_date.isoformat(),
            'end_date': comp.end_date.isoformat(),
            'venue': comp.venue,
            'max_participants': comp.max_participants,
            'schedules': schedule_list
        }
    })

@competition.route('/api/schedule/<int:schedule_id>/freeze-budget', methods=['POST'])
@login_required
def api_freeze_schedule_budget(schedule_id):
    schedule = CompetitionSchedule.query.get_or_404(schedule_id)
    
    success, message = schedule.freeze_budget()
    if success:
        return jsonify({
            'success': True,
            'message': message,
            'frozen_amount': schedule.frozen_amount
        })
    else:
        return jsonify({
            'success': False,
            'message': message
        }), 400

@competition.route('/api/schedule/<int:schedule_id>/unfreeze-budget', methods=['POST'])
@login_required
def api_unfreeze_schedule_budget(schedule_id):
    schedule = CompetitionSchedule.query.get_or_404(schedule_id)
    
    success, message = schedule.unfreeze_budget()
    if success:
        return jsonify({
            'success': True,
            'message': message
        })
    else:
        return jsonify({
            'success': False,
            'message': message
        }), 400
