from flask import Flask, render_template, redirect, url_for, flash, request
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from config import Config
from models import db, User, Student, Company, PlacementDrive, Application
from functools import wraps
import os
 
app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)
 
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
 
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))
 
# Role decorators
def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('Admin access only.', 'danger')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated
 
def company_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'company':
            flash('Company access only.', 'danger')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated
 
def student_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'student':
            flash('Student access only.', 'danger')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated
 
# Admin seed
def seed_admin():
    if not User.query.filter_by(role='admin').first():
        admin = User(
            username='admin',
            email='admin@portal.com',
            password=generate_password_hash('admin123'),
            role='admin'
        )
        db.session.add(admin)
        db.session.commit()
        print('Admin seeded: admin@portal.com / admin123')
 
with app.app_context():
    db.create_all()
    seed_admin()
 
if __name__ == '__main__':
    app.run(debug=True)
