"""Local development server.

Usage (PowerShell):
    .venv\\Scripts\\python dev_server.py

With MONGO_URI=mongomock:// (in-memory DB) a test admin is created on every
start from DEV_ADMIN_USER / DEV_ADMIN_PASSWORD in your local .env file.
Never use this file in production.
"""
import os

os.environ.setdefault('APP_ENV', 'development')

from app import app, mongo, Config  # noqa: E402
from auth import create_user  # noqa: E402

if __name__ == '__main__':
    if Config.MONGO_URI.startswith('mongomock://'):
        user = os.environ.get('DEV_ADMIN_USER', 'admin')
        password = os.environ.get('DEV_ADMIN_PASSWORD')
        if password and not mongo.db.users.find_one({'username_lower': user.lower()}):
            with app.app_context():
                create_user(user, password, role='admin', full_name='Dev Admin')
            print(f'Seeded test admin "{user}" (password from .env)')
    app.config['TEMPLATES_AUTO_RELOAD'] = True  # pick up template edits without restarting
    app.jinja_env.auto_reload = True
    app.run(host='127.0.0.1', port=int(os.environ.get('PORT', '5000')), debug=False)
