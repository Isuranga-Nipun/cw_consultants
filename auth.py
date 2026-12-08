"""Authentication and user management (multi-user, admin-created accounts)."""
import re
from datetime import datetime
from functools import wraps
from urllib.parse import urlparse

import click
from bson.objectid import ObjectId
from bson.errors import InvalidId
from flask import (Blueprint, abort, current_app, flash, redirect, render_template,
                   request, url_for)
from flask_login import (LoginManager, UserMixin, current_user, login_required,
                         login_user, logout_user)
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import limiter

auth_bp = Blueprint('auth', __name__)
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Please log in to continue.'
login_manager.login_message_category = 'info'
login_manager.session_protection = 'strong'

USERNAME_RE = re.compile(r'^[A-Za-z0-9_.-]{3,40}$')
MIN_PASSWORD_LENGTH = 10
ROLES = ('admin', 'staff')

# A real hash so failed logins for unknown users take the same time as for known users
_DUMMY_HASH = generate_password_hash('timing-equaliser-not-a-password')


def _db():
    return current_app.extensions['mongo_db']


class User(UserMixin):
    def __init__(self, doc):
        self.doc = doc
        self.id = str(doc['_id'])
        self.username = doc['username']
        self.full_name = doc.get('full_name') or doc['username']
        self.role = doc.get('role', 'staff')
        self.active = doc.get('active', True)

    @property
    def is_active(self):
        return self.active

    @property
    def is_admin(self):
        return self.role == 'admin'

    def get_id(self):
        # Include a password "version" so changing a password logs out other sessions
        return f"{self.id}:{self.doc.get('pw_version', 0)}"


@login_manager.user_loader
def load_user(user_id):
    try:
        uid, pw_version = user_id.split(':', 1)
        doc = _db().users.find_one({'_id': ObjectId(uid)})
    except (ValueError, InvalidId):
        return None
    if not doc or str(doc.get('pw_version', 0)) != pw_version:
        return None
    return User(doc)


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def validate_password(password):
    if len(password) < MIN_PASSWORD_LENGTH:
        return f'Password must be at least {MIN_PASSWORD_LENGTH} characters.'
    if not re.search(r'[A-Za-z]', password) or not re.search(r'\d', password):
        return 'Password must contain both letters and numbers.'
    return None


def _safe_next(target):
    """Only allow redirects to paths on this site."""
    if not target:
        return None
    parsed = urlparse(target)
    if parsed.scheme or parsed.netloc or not target.startswith('/') or target.startswith('//'):
        return None
    return target


def create_user(username, password, role='staff', full_name=''):
    db = _db()
    username = username.strip()
    if not USERNAME_RE.match(username):
        raise ValueError('Username must be 3-40 characters: letters, numbers, dot, dash or underscore.')
    if role not in ROLES:
        raise ValueError('Invalid role.')
    error = validate_password(password)
    if error:
        raise ValueError(error)
    if db.users.find_one({'username_lower': username.lower()}):
        raise ValueError('That username is already taken.')
    db.users.insert_one({
        'username': username,
        'username_lower': username.lower(),
        'full_name': full_name.strip()[:100],
        'password_hash': generate_password_hash(password),
        'role': role,
        'active': True,
        'pw_version': 0,
        'created_at': datetime.now(),
        'last_login': None,
    })


# ==================== Routes ====================

@auth_bp.route('/login', methods=['GET', 'POST'])
@limiter.limit('10 per minute; 50 per hour', methods=['POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))

    if request.method == 'POST':
        username = (request.form.get('username') or '').strip()
        password = request.form.get('password') or ''
        doc = _db().users.find_one({'username_lower': username.lower()}) if username else None

        if doc and check_password_hash(doc['password_hash'], password) and doc.get('active', True):
            login_user(User(doc), remember=bool(request.form.get('remember')))
            _db().users.update_one({'_id': doc['_id']}, {'$set': {'last_login': datetime.now()}})
            current_app.logger.info('Login success for user %s', doc['username'])
            return redirect(_safe_next(request.args.get('next')) or url_for('index'))

        if not doc:
            check_password_hash(_DUMMY_HASH, password)
        current_app.logger.warning('Failed login for username %r from %s', username[:40], request.remote_addr)
        flash('Invalid username or password.', 'danger')

    return render_template('login.html')


@auth_bp.route('/logout', methods=['POST'])
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('auth.login'))


@auth_bp.route('/account/password', methods=['GET', 'POST'])
@login_required
def change_password():
    if request.method == 'POST':
        current = request.form.get('current_password') or ''
        new = request.form.get('new_password') or ''
        confirm = request.form.get('confirm_password') or ''
        doc = _db().users.find_one({'_id': ObjectId(current_user.id)})
        if not check_password_hash(doc['password_hash'], current):
            flash('Current password is incorrect.', 'danger')
        elif new != confirm:
            flash('New passwords do not match.', 'danger')
        elif validate_password(new):
            flash(validate_password(new), 'danger')
        else:
            _db().users.update_one({'_id': doc['_id']}, {
                '$set': {'password_hash': generate_password_hash(new)},
                '$inc': {'pw_version': 1},
            })
            doc = _db().users.find_one({'_id': doc['_id']})
            login_user(User(doc))  # keep this session, invalidate others
            flash('Password changed successfully.', 'success')
            return redirect(url_for('index'))
    return render_template('change_password.html')


@auth_bp.route('/users', methods=['GET', 'POST'])
@admin_required
def users():
    if request.method == 'POST':
        try:
            create_user(request.form.get('username', ''), request.form.get('password', ''),
                        request.form.get('role', 'staff'), request.form.get('full_name', ''))
            flash('User created.', 'success')
        except ValueError as e:
            flash(str(e), 'danger')
        return redirect(url_for('auth.users'))
    all_users = list(_db().users.find({}, {'password_hash': 0}).sort('username_lower', 1))
    return render_template('users.html', users=all_users, roles=ROLES)


@auth_bp.route('/users/<user_id>/toggle', methods=['POST'])
@admin_required
def toggle_user(user_id):
    try:
        oid = ObjectId(user_id)
    except InvalidId:
        abort(404)
    if str(oid) == current_user.id:
        flash('You cannot deactivate your own account.', 'warning')
        return redirect(url_for('auth.users'))
    doc = _db().users.find_one({'_id': oid}) or abort(404)
    _db().users.update_one({'_id': oid}, {'$set': {'active': not doc.get('active', True)},
                                          '$inc': {'pw_version': 1}})
    flash(f"User {doc['username']} {'deactivated' if doc.get('active', True) else 'activated'}.", 'success')
    return redirect(url_for('auth.users'))


@auth_bp.route('/users/<user_id>/reset', methods=['POST'])
@admin_required
def reset_user_password(user_id):
    try:
        oid = ObjectId(user_id)
    except InvalidId:
        abort(404)
    new = request.form.get('new_password') or ''
    error = validate_password(new)
    if error:
        flash(error, 'danger')
    else:
        doc = _db().users.find_one({'_id': oid}) or abort(404)
        _db().users.update_one({'_id': oid}, {'$set': {'password_hash': generate_password_hash(new)},
                                              '$inc': {'pw_version': 1}})
        flash(f"Password reset for {doc['username']}.", 'success')
    return redirect(url_for('auth.users'))


# ==================== CLI ====================

@auth_bp.cli.command('create-admin')
@click.argument('username')
@click.option('--name', default='', help='Full name')
@click.password_option(help='Password (prompted if omitted)')
def create_admin_command(username, name, password):
    """Create an admin user:  flask --app app auth create-admin <username>"""
    try:
        create_user(username, password, role='admin', full_name=name)
        click.echo(f'Admin user "{username}" created.')
    except ValueError as e:
        raise click.ClickException(str(e))
