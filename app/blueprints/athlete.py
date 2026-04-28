from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_required, current_user
from datetime import datetime
from app import db
from app.models import Claim, Result, Competition, User

athlete = Blueprint('athlete', __name__)

@athlete.route('/')
@login_required
def list():
    status = request.args.get('status')
    query = Claim.query.filter_by(athlete_id=current_user.id)
    
    if status:
        query = query.filter_by(status=status)
    
    claims = query.order_by(Claim.created_at.desc()).all()
    
    return render_template('athlete/list.html', claims=claims)

@athlete.route('/all')
@login_required
def all_claims():
    if not current_user.has_role('referee_chief') and not current_user.has_role('admin'):
        flash('只有裁判长和管理员可以查看所有申请', 'danger')
        return redirect(url_for('athlete.list'))
    
    status = request.args.get('status')
    query = Claim.query
    
    if status:
        query = query.filter_by(status=status)
    
    claims = query.order_by(Claim.created_at.desc()).all()
    
    return render_template('athlete/all_claims.html', claims=claims)

@athlete.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    if request.method == 'POST':
        competition_id = request.form.get('competition_id', type=int)
        result_id = request.form.get('result_id', type=int)
        
        claim = Claim(
            athlete_id=current_user.id,
            competition_id=competition_id,
            result_id=result_id,
            claim_type=request.form.get('claim_type', 'performance'),
            event_name=request.form.get('event_name'),
            achievement_type=request.form.get('achievement_type'),
            score=request.form.get('score', type=float),
            time_result=request.form.get('time_result'),
            is_record_breaking=request.form.get('is_record_breaking') == 'on',
            record_type=request.form.get('record_type'),
            record_value=request.form.get('record_value', type=float),
            status='pending'
        )
        
        db.session.add(claim)
        db.session.flush()
        
        is_duplicate, duplicates = claim.check_duplicate(global_check=True)
        if is_duplicate:
            duplicate_messages = [f'{d["reason"]}' for d in duplicates]
            flash('检测到重复申请：' + '; '.join(duplicate_messages), 'warning')
        
        db.session.commit()
        
        flash('成绩认领申请已提交！', 'success')
        return redirect(url_for('athlete.detail', id=claim.id))
    
    competitions = Competition.query.filter(
        Competition.status.in_(['ongoing', 'completed']),
        Competition.athletes.any(id=current_user.id)
    ).all()
    
    results = Result.query.filter_by(athlete_id=current_user.id).all()
    
    return render_template('athlete/form.html', 
                           claim=None, 
                           competitions=competitions,
                           results=results,
                           action='create')

@athlete.route('/<int:id>')
@login_required
def detail(id):
    claim = Claim.query.get_or_404(id)
    
    if claim.athlete_id != current_user.id and \
       not current_user.has_role('referee_chief') and \
       not current_user.has_role('admin'):
        flash('您没有权限查看此申请', 'danger')
        return redirect(url_for('athlete.list'))
    
    return render_template('athlete/detail.html', claim=claim)

@athlete.route('/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit(id):
    claim = Claim.query.get_or_404(id)
    
    if claim.athlete_id != current_user.id:
        flash('您没有权限编辑此申请', 'danger')
        return redirect(url_for('athlete.list'))
    
    if claim.status != 'pending':
        flash('只有待审核的申请才能编辑', 'danger')
        return redirect(url_for('athlete.detail', id=id))
    
    if request.method == 'POST':
        claim.competition_id = request.form.get('competition_id', type=int)
        claim.result_id = request.form.get('result_id', type=int)
        claim.claim_type = request.form.get('claim_type', 'performance')
        claim.event_name = request.form.get('event_name')
        claim.achievement_type = request.form.get('achievement_type')
        claim.score = request.form.get('score', type=float)
        claim.time_result = request.form.get('time_result')
        claim.is_record_breaking = request.form.get('is_record_breaking') == 'on'
        claim.record_type = request.form.get('record_type')
        claim.record_value = request.form.get('record_value', type=float)
        claim.is_duplicate = False
        claim.duplicate_reason = None
        
        is_duplicate, duplicates = claim.check_duplicate(global_check=True)
        if is_duplicate:
            duplicate_messages = [f'{d["reason"]}' for d in duplicates]
            flash('检测到重复申请：' + '; '.join(duplicate_messages), 'warning')
        
        db.session.commit()
        flash('申请更新成功！', 'success')
        return redirect(url_for('athlete.detail', id=id))
    
    competitions = Competition.query.filter(
        Competition.status.in_(['ongoing', 'completed']),
        Competition.athletes.any(id=current_user.id)
    ).all()
    
    results = Result.query.filter_by(athlete_id=current_user.id).all()
    
    return render_template('athlete/form.html', 
                           claim=claim, 
                           competitions=competitions,
                           results=results,
                           action='edit')

@athlete.route('/<int:id>/review', methods=['GET', 'POST'])
@login_required
def review(id):
    if not current_user.has_role('referee_chief') and not current_user.has_role('admin'):
        flash('只有裁判长和管理员可以审核申请', 'danger')
        return redirect(url_for('athlete.list'))
    
    claim = Claim.query.get_or_404(id)
    
    if claim.status != 'pending':
        flash('只能审核待审核的申请', 'danger')
        return redirect(url_for('athlete.detail', id=id))
    
    if request.method == 'POST':
        action = request.form.get('action')
        review_comment = request.form.get('review_comment')
        
        claim.review_comment = review_comment
        claim.reviewed_by = current_user.id
        claim.reviewed_at = datetime.utcnow()
        
        if action == 'approve':
            claim.status = 'approved'
            
            if claim.result_id:
                result = Result.query.get(claim.result_id)
                if result:
                    result.verified_by = current_user.id
                    result.verified_at = datetime.utcnow()
                    if claim.is_record_breaking:
                        result.is_record_breaking = True
                        result.record_type = claim.record_type
            
            flash('申请已通过！', 'success')
        else:
            claim.status = 'rejected'
            flash('申请已驳回', 'warning')
        
        db.session.commit()
        return redirect(url_for('athlete.detail', id=id))
    
    return render_template('athlete/review.html', claim=claim)

@athlete.route('/results')
@login_required
def results():
    query = Result.query
    
    if not current_user.has_role('admin') and not current_user.has_role('referee_chief'):
        query = query.filter_by(athlete_id=current_user.id)
    
    results = query.order_by(Result.created_at.desc()).all()
    
    return render_template('athlete/results.html', results=results)

@athlete.route('/api/list')
@login_required
def api_list():
    status = request.args.get('status')
    query = Claim.query.filter_by(athlete_id=current_user.id)
    
    if status:
        query = query.filter_by(status=status)
    
    claims = query.order_by(Claim.created_at.desc()).all()
    
    result = []
    for c in claims:
        result.append({
            'id': c.id,
            'event_name': c.event_name,
            'achievement_type': c.achievement_type,
            'score': c.score,
            'time_result': c.time_result,
            'is_record_breaking': c.is_record_breaking,
            'status': c.status,
            'is_duplicate': c.is_duplicate,
            'created_at': c.created_at.isoformat()
        })
    
    return jsonify({'success': True, 'claims': result})

@athlete.route('/api/<int:id>')
@login_required
def api_detail(id):
    claim = Claim.query.get_or_404(id)
    
    if claim.athlete_id != current_user.id and \
       not current_user.has_role('referee_chief') and \
       not current_user.has_role('admin'):
        return jsonify({'success': False, 'message': '无权访问'}), 403
    
    return jsonify({
        'success': True,
        'claim': {
            'id': claim.id,
            'athlete_id': claim.athlete_id,
            'competition_id': claim.competition_id,
            'event_name': claim.event_name,
            'achievement_type': claim.achievement_type,
            'score': claim.score,
            'time_result': claim.time_result,
            'is_record_breaking': claim.is_record_breaking,
            'record_type': claim.record_type,
            'record_value': claim.record_value,
            'status': claim.status,
            'is_duplicate': claim.is_duplicate,
            'duplicate_reason': claim.duplicate_reason,
            'review_comment': claim.review_comment,
            'created_at': claim.created_at.isoformat(),
            'reviewed_at': claim.reviewed_at.isoformat() if claim.reviewed_at else None
        }
    })

@athlete.route('/api/<int:id>/check-duplicate', methods=['POST'])
@login_required
def api_check_duplicate(id):
    claim = Claim.query.get_or_404(id)
    
    if claim.athlete_id != current_user.id:
        return jsonify({'success': False, 'message': '无权访问'}), 403
    
    is_duplicate, duplicates = claim.check_duplicate(global_check=True)
    
    duplicate_list = []
    if is_duplicate:
        for dup in duplicates:
            duplicate_list.append({
                'id': dup['claim'].id,
                'type': dup['type'],
                'reason': dup['reason'],
                'athlete_name': dup['claim'].athlete.name
            })
    
    return jsonify({
        'success': True,
        'is_duplicate': is_duplicate,
        'duplicates': duplicate_list,
        'message': claim.duplicate_reason
    })

@athlete.route('/api/global-check', methods=['POST'])
@login_required
def api_global_check():
    data = request.get_json()
    
    event_name = data.get('event_name')
    competition_id = data.get('competition_id')
    is_record_breaking = data.get('is_record_breaking', False)
    record_type = data.get('record_type')
    record_value = data.get('record_value')
    score = data.get('score')
    time_result = data.get('time_result')
    
    query = Claim.query.filter(
        Claim.event_name == event_name,
        Claim.status.in_(['approved', 'pending'])
    )
    
    if competition_id:
        query = query.filter(Claim.competition_id == competition_id)
    
    if is_record_breaking and record_type:
        query = query.filter(
            Claim.is_record_breaking == True,
            Claim.record_type == record_type
        )
        if record_value:
            query = query.filter(Claim.record_value == record_value)
    
    if score:
        query = query.filter(Claim.score == score)
    if time_result:
        query = query.filter(Claim.time_result == time_result)
    
    existing_claims = query.all()
    
    if existing_claims:
        duplicates = []
        for claim in existing_claims:
            duplicates.append({
                'id': claim.id,
                'athlete_id': claim.athlete_id,
                'athlete_name': claim.athlete.name,
                'event_name': claim.event_name,
                'is_record_breaking': claim.is_record_breaking,
                'record_type': claim.record_type,
                'record_value': claim.record_value,
                'score': claim.score,
                'time_result': claim.time_result,
                'status': claim.status
            })
        
        return jsonify({
            'success': True,
            'has_duplicates': True,
            'duplicates': duplicates,
            'message': f'发现 {len(duplicates)} 条可能重复的记录'
        })
    
    return jsonify({
        'success': True,
        'has_duplicates': False,
        'message': '未发现重复记录'
    })
