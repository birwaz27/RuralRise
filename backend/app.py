"""RuralRise: simple Flask routes grouped by role.
Frontend templates are in ../frontend. MongoDB stores users and events.
"""
import os
import re
import secrets
from datetime import date, datetime, time, timedelta, timezone
from functools import wraps
from pathlib import Path
from urllib.parse import urlsplit

from bson import ObjectId
from bson.errors import InvalidId
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from pymongo.errors import DuplicateKeyError, PyMongoError
from werkzeug.security import generate_password_hash, check_password_hash
from db import connect_db

# 1. SETTINGS: read secrets from the backend .env file only.
BACKEND = Path(__file__).resolve().parent
FRONTEND = BACKEND.parent / 'frontend'
load_dotenv(BACKEND / '.env')
SPORTS = ['Athletics', 'Badminton', 'Basketball', 'Cricket', 'Football',
          'Kabaddi', 'Kho-Kho', 'Swimming', 'Volleyball', 'Other']
EVENT_FIELDS = ['title', 'sport', 'event_date', 'event_time', 'venue', 'district',
                'organizer', 'eligibility', 'deadline', 'description',
                'registration_details', 'registration_url', 'source_url']
LIMITS = {'title':150, 'sport':60, 'venue':200, 'district':100, 'organizer':150,
          'eligibility':300, 'description':3000, 'registration_details':3000,
          'registration_url':500, 'source_url':500}
OPTIONAL_FIELDS = ('registration_url', 'source_url')


def today():
    # ISO dates are stored as YYYY-MM-DD strings, so MongoDB can sort them.
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).date().isoformat()


def valid_email(email):
    return len(email) <= 254 and bool(re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email))


def account_error(name, email, password, admin_email, institution=''):
    if not name or len(name) > 100:
        return 'Enter a name of up to 100 characters.'
    if not valid_email(email):
        return 'Enter a valid email address (up to 254 characters).'
    if email == admin_email:
        return 'This email address is reserved.'
    if not 8 <= len(password) <= 128:
        return 'Password must contain 8–128 characters.'
    if len(institution) > 150:
        return 'Institution name is too long.'
    return None


def validate_event(data):
    for key in EVENT_FIELDS:
        if key not in OPTIONAL_FIELDS and not data[key]:
            return 'Complete all required fields.'
        if len(data[key]) > LIMITS.get(key, 10):
            return f'{key.replace("_", " ").title()} is too long.'
    if data['sport'] not in SPORTS:
        return 'Choose a valid sport.'
    try:
        for key in ('event_date', 'deadline'):
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', data[key]):
                raise ValueError()
            date.fromisoformat(data[key])
        if not re.fullmatch(r'\d{2}:\d{2}', data['event_time']):
            raise ValueError()
        time.fromisoformat(data['event_time'])
    except ValueError:
        return 'Enter a valid date and time.'
    if data['event_date'] < today() or not today() <= data['deadline'] <= data['event_date']:
        return 'Choose an upcoming event and a deadline between today and the event date.'
    for key in ('registration_url', 'source_url'):
        if data[key]:
            try:
                link = urlsplit(data[key])
                if (link.scheme not in ('http','https') or not link.hostname or link.username
                        or link.password or any(c.isspace() for c in data[key])):
                    return 'Enter valid HTTP or HTTPS official links.'
            except ValueError:
                return 'Enter a valid official link.'
    return None


def create_app(database=None, settings=None):
    """Create the application. Tests may pass a temporary mock database."""
    app = Flask(__name__, template_folder=str(FRONTEND / 'templates'),
                static_folder=str(FRONTEND / 'static'))
    app.config.update(SECRET_KEY=os.getenv('SECRET_KEY',''),
                      ADMIN_EMAIL=os.getenv('ADMIN_EMAIL','admin@example.com').strip().lower(),
                      ADMIN_PASSWORD=os.getenv('ADMIN_PASSWORD',''),
                      MONGODB_URI=os.getenv('MONGODB_URI',''),
                      MONGODB_DB=os.getenv('MONGODB_DB','ruralrise_premium'),
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
                      SESSION_COOKIE_SECURE=os.getenv('COOKIE_SECURE')=='1',
                      MAX_CONTENT_LENGTH=128*1024, TEMPLATES_AUTO_RELOAD=True)
    if settings:
        app.config.update(settings)
    admin_email = app.config['ADMIN_EMAIL']
    admin_password = app.config['ADMIN_PASSWORD']
    if (len(app.secret_key)<32 or str(app.secret_key).startswith('CHANGE_ME')
            or not 8<=len(admin_password)<=128 or admin_password.startswith('CHANGE_ME')
            or not valid_email(admin_email)):
        raise RuntimeError('Set ADMIN_PASSWORD, ADMIN_EMAIL and SECRET_KEY in backend/.env first.')
    if database is None:
        uri = app.config['MONGODB_URI']
        if not uri or 'YOUR_CLUSTER' in uri or 'USERNAME:PASSWORD' in uri:
            raise RuntimeError('Set MONGODB_URI in backend/.env first.')
        database = connect_db(uri, app.config['MONGODB_DB'])
    users = database['users']
    events = database['events']

    # 2. COMMON HELPERS AND SECURITY
    def field(name):
        return request.form.get(name, '').strip()

    def dashboard_url():
        return url_for({'admin':'admin_dashboard','teacher':'teacher_dashboard',
                        'player':'player_dashboard'}.get(session.get('role'),'home'))

    def role_required(*roles):
        def decorator(view):
            @wraps(view)
            def wrapper(*args, **kwargs):
                if 'role' not in session:
                    flash('Please log in first.', 'warning')
                    return redirect(url_for('login'))
                if session['role'] not in roles:
                    abort(403)
                return view(*args, **kwargs)
            return wrapper
        return decorator

    def csrf_token():
        if 'csrf_token' not in session:
            session['csrf_token'] = secrets.token_hex(24)
        return session['csrf_token']

    app.jinja_env.globals['csrf_token'] = csrf_token

    @app.before_request
    def check_csrf():
        if request.method == 'POST':
            expected = session.get('csrf_token','')
            supplied = request.form.get('csrf_token','')
            if not expected or not secrets.compare_digest(expected.encode(), supplied.encode()):
                abort(400)

    @app.template_filter('nice_date')
    def nice_date(value):
        return date.fromisoformat(value).strftime('%d %b %Y')

    @app.template_filter('nice_time')
    def nice_time(value):
        return time.fromisoformat(value).strftime('%I:%M %p').lstrip('0')

    def object_id(value):
        try:
            return ObjectId(value)
        except (InvalidId, TypeError):
            abort(404)

    def event_record(event_id, own=False):
        filters = {'_id': object_id(event_id)}
        if own:
            filters['teacher_id'] = object_id(session['user_id'])
        event = events.find_one(filters)
        if not event:
            abort(404)
        return event

    # 3. PLAYER REGISTRATION AND COMMON LOGIN
    @app.get('/')
    def home():
        return render_template('home.html')

    @app.route('/register', methods=['GET','POST'])
    def register():
        if session.get('role'):
            return redirect(dashboard_url())
        if request.method == 'POST':
            name, email = field('name'), field('email').lower()
            password = request.form.get('password','')
            error = account_error(name, email, password, admin_email)
            if not error and password != request.form.get('confirm_password',''):
                error = 'Passwords do not match.'
            if not error:
                try:
                    # The backend sets the role. The browser cannot choose it.
                    users.insert_one({'name':name,'email':email,'role':'player',
                        'password_hash':generate_password_hash(password), 'institution':'',
                        'created_at':datetime.now(timezone.utc)})
                except DuplicateKeyError:
                    error = 'This email address already exists.'
            if not error:
                flash('Player account created. Log in to continue.', 'success')
                return redirect(url_for('login'))
            flash(error,'danger')
        return render_template('register.html')

    @app.route('/login', methods=['GET','POST'])
    def login():
        if session.get('role'):
            return redirect(dashboard_url())
        if request.method == 'POST':
            email, password = field('email').lower(), request.form.get('password','')
            if valid_email(email) and len(password)<=128:
                if email == admin_email:
                    if secrets.compare_digest(password.encode(),admin_password.encode()):
                        session.clear()
                        session.update(role='admin',name='Admin')
                        return redirect(dashboard_url())
                else:
                    user = users.find_one({'email':email})
                    if user and user['role'] in ('player','teacher') and check_password_hash(user['password_hash'],password):
                        session.clear()
                        session.update(role=user['role'], name=user['name'], user_id=str(user['_id']))
                        return redirect(dashboard_url())
            flash('Incorrect email address or password.', 'danger')
        return render_template('login.html')

    @app.post('/logout')
    def logout():
        session.clear()
        return redirect(url_for('home'))

    @app.route('/account/password', methods=['GET','POST'])
    @role_required('teacher','player')
    def change_password():
        if request.method == 'POST':
            user = users.find_one({'_id':object_id(session['user_id'])})
            current = request.form.get('current_password','')
            new = request.form.get('password','')
            if not user or len(current)>128 or not check_password_hash(user['password_hash'],current):
                flash('Current password is incorrect.','danger')
            elif not 8<=len(new)<=128 or new != request.form.get('confirm_password',''):
                flash('Use 8–128 characters and matching new passwords.','danger')
            else:
                users.update_one({'_id':user['_id']},{'$set':{'password_hash':generate_password_hash(new)}})
                session.clear()
                flash('Password changed. Log in again.','success')
                return redirect(url_for('login'))
        return render_template('change_password.html')

    # 4. ADMIN: create separate contributor accounts, monitor events.
    @app.get('/admin')
    @role_required('admin')
    def admin_dashboard():
        teachers = list(users.find({'role':'teacher'},{'password_hash':0}).sort('name',1))
        all_events = list(events.find().sort('event_date',-1))
        names = {t['_id']:t['name'] for t in teachers}
        for event in all_events:
            event['contributor'] = names.get(event['teacher_id'],'Unknown publisher')
        return render_template('admin.html',teachers=teachers,events=all_events,today=today())

    @app.route('/admin/teachers/new', methods=['GET','POST'])
    @role_required('admin')
    def create_teacher():
        if request.method == 'POST':
            name, email, institution = field('name'), field('email').lower(), field('institution')
            password = request.form.get('password','')
            error = account_error(name,email,password,admin_email,institution)
            if not error:
                try:
                    users.insert_one({'name':name,'email':email,'role':'teacher',
                        'institution':institution,'password_hash':generate_password_hash(password),
                        'created_at':datetime.now(timezone.utc)})
                except DuplicateKeyError:
                    error = 'This email address already exists.'
            if not error:
                flash(f'Account {email} created. Share its email and chosen password privately.','success')
                return redirect(url_for('admin_dashboard'))
            flash(error,'danger')
        return render_template('teacher_account.html')

    # 5. TEACHER: publish, edit and delete their own events.
    @app.get('/teacher')
    @role_required('teacher')
    def teacher_dashboard():
        my_events = list(events.find({'teacher_id':object_id(session['user_id'])}).sort('event_date',-1))
        return render_template('teacher.html',events=my_events,today=today())

    @app.route('/teacher/events/new', methods=['GET','POST'])
    @role_required('teacher')
    def create_event():
        data = {}
        if request.method == 'POST':
            data = {key:field(key) for key in EVENT_FIELDS}
            error = validate_event(data)
            if not error:
                events.insert_one({**data,'teacher_id':object_id(session['user_id']),
                                   'created_at':datetime.now(timezone.utc)})
                flash('Event published successfully.','success')
                return redirect(url_for('teacher_dashboard'))
            flash(error,'danger')
        return render_template('event_form.html',event=data,sports=SPORTS,editing=False,today=today())

    @app.route('/teacher/events/<event_id>/edit', methods=['GET','POST'])
    @role_required('teacher')
    def edit_event(event_id):
        event = event_record(event_id,own=True)
        if request.method == 'POST':
            event = {key:field(key) for key in EVENT_FIELDS}
            error = validate_event(event)
            if not error:
                events.update_one({'_id':object_id(event_id),'teacher_id':object_id(session['user_id'])},
                                  {'$set':event})
                flash('Event updated.','success')
                return redirect(url_for('teacher_dashboard'))
            flash(error,'danger')
        return render_template('event_form.html',event=event,sports=SPORTS,editing=True,today=today())

    @app.post('/events/<event_id>/delete')
    @role_required('admin','teacher')
    def delete_event(event_id):
        filters = {'_id':object_id(event_id)}
        if session['role']=='teacher':
            filters['teacher_id'] = object_id(session['user_id'])
        if not events.delete_one(filters).deleted_count:
            abort(404)
        flash('Event removed.','success')
        return redirect(dashboard_url())

    # 6. PLAYER: discover upcoming events and read registration procedure.
    @app.get('/player')
    @role_required('player')
    def player_dashboard():
        search = request.args.get('q','').strip()[:100]
        district = request.args.get('district','').strip()[:100]
        sport = request.args.get('sport','')
        filters = {'event_date':{'$gte':today()}, 'deadline':{'$gte':today()}}
        if search:
            # Escape search text to treat it as plain text, not a regex pattern.
            filters['$or'] = [{key:{'$regex':re.escape(search),'$options':'i'}}
                              for key in ('title','venue','organizer')]
        if district:
            filters['district'] = {'$regex':re.escape(district),'$options':'i'}
        if sport in SPORTS:
            filters['sport'] = sport
        upcoming = list(events.find(filters).sort([('event_date',1),('event_time',1)]))
        return render_template('player.html',events=upcoming,sports=SPORTS,today=today(),
                               search=search,selected_sport=sport,district=district)

    @app.get('/events/<event_id>')
    @role_required('admin','teacher','player')
    def event_details(event_id):
        event = event_record(event_id)
        if session['role'] == 'player' and (event['deadline'] < today() or event['event_date'] < today()):
            abort(404)
        return render_template('event_details.html',event=event,today=today())

    # 7. ERROR HANDLING
    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(413)
    def error_page(error):
        messages = {400:'Invalid request. Return and try again.',403:'You do not have permission.',
                    404:'Page or event not found.',413:'The form is too large.'}
        return render_template('error.html',message=messages[error.code]),error.code

    @app.errorhandler(PyMongoError)
    def database_error(error):
        app.logger.error('MongoDB operation failed: %s',type(error).__name__)
        return render_template('error.html',message='Database unavailable. Check Atlas and .env.'),503

    return app


if __name__ == '__main__':
    try:
        app = create_app()
    except RuntimeError as error:
        raise SystemExit(str(error)) from None
    except PyMongoError as error:
        # Do not print a connection string or password in error messages.
        raise SystemExit('MongoDB connection failed. Check URI, Atlas database user, IP access list and internet. ('+type(error).__name__+')') from None
    app.run(host='127.0.0.1',port=5000,debug=False)
