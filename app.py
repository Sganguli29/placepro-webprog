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

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email    = request.form.get('email')
        password = request.form.get('password')
        user     = User.query.filter_by(email=email).first()

        if not user or not check_password_hash(user.password, password):
            flash('Invalid email or password.', 'danger')
            return redirect(url_for('login'))

        if not user.is_active:
            flash('Your account has been deactivated.', 'danger')
            return redirect(url_for('login'))

        login_user(user)
        if user.role == 'admin':
            return redirect(url_for('admin_dashboard'))
        elif user.role == 'company':
            return redirect(url_for('company_dashboard'))
        else:
            return redirect(url_for('student_dashboard'))

    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))
 
@app.route('/register/student', methods=['GET', 'POST'])
def register_student():
    if request.method == 'POST':
        email = request.form.get('email')
        if User.query.filter_by(email=email).first():
            flash('Email already registered.', 'danger')
            return redirect(url_for('register_student'))

        user = User(username=request.form.get('username'), email=email,
                    password=generate_password_hash(request.form.get('password')),
                    role='student')
        db.session.add(user)
        db.session.flush()

        resume_filename = None
        if 'resume' in request.files:
            file = request.files['resume']
            if file.filename != '':
                resume_filename = secure_filename(file.filename)
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], resume_filename))

        student = Student(
            user_id=user.id,
            full_name=request.form.get('full_name'),
            phone=request.form.get('phone'),
            department=request.form.get('department'),
            cgpa=float(request.form.get('cgpa') or 0),
            skills=request.form.get('skills'),
            resume_filename=resume_filename
        )
        db.session.add(student)
        db.session.commit()
        flash('Registered successfully! Please login.', 'success')
        return redirect(url_for('login'))
    return render_template('register_student.html')

@app.route('/register/company', methods=['GET', 'POST'])
def register_company():
    if request.method == 'POST':
        email = request.form.get('email')
        if User.query.filter_by(email=email).first():
            flash('Email already registered.', 'danger')
            return redirect(url_for('register_company'))

        user = User(username=request.form.get('username'), email=email,
                    password=generate_password_hash(request.form.get('password')),
                    role='company')
        db.session.add(user)
        db.session.flush()

        company = Company(
            user_id=user.id,
            company_name=request.form.get('company_name'),
            industry=request.form.get('industry'),
            hr_contact=request.form.get('hr_contact'),
            website=request.form.get('website')
        )
        db.session.add(company)
        db.session.commit()
        flash('Registration submitted! Awaiting admin approval.', 'info')
        return redirect(url_for('login'))
    return render_template('register_company.html')

@app.route('/admin/dashboard')
@login_required
@admin_required
def admin_dashboard():
    return render_template('admin/dashboard.html',
        students=Student.query.count(),
        companies=Company.query.count(),
        drives=PlacementDrive.query.count(),
        applications=Application.query.count())

@app.route('/admin/companies')
@login_required
@admin_required
def admin_companies():
    search = request.args.get('search', '')
    if search:
        companies = Company.query.filter(
            (Company.company_name.ilike(f'%{search}%')) |
            (Company.industry.ilike(f'%{search}%'))
        ).all()
    else:
        companies = Company.query.all()
    return render_template('admin/companies.html', companies=companies, search=search)

@app.route('/admin/approve_company/<int:id>')
@login_required
@admin_required
def approve_company(id):
    c = Company.query.get_or_404(id)
    c.approval_status = 'Approved'
    db.session.commit()
    flash('Company approved.', 'success')
    return redirect(url_for('admin_companies'))

@app.route('/admin/reject_company/<int:id>')
@login_required
@admin_required
def reject_company(id):
    c = Company.query.get_or_404(id)
    c.approval_status = 'Rejected'
    db.session.commit()
    flash('Company rejected.', 'warning')
    return redirect(url_for('admin_companies'))

@app.route('/admin/blacklist_company/<int:id>')
@login_required
@admin_required
def blacklist_company(id):
    c = Company.query.get_or_404(id)
    c.is_blacklisted = True
    c.user.is_active = False
    db.session.commit()
    flash('Company blacklisted.', 'danger')
    return redirect(url_for('admin_companies'))

@app.route('/admin/students')
@login_required
@admin_required
def admin_students():
    search = request.args.get('search', '')
    if search:
        students = Student.query.join(User).filter(
            (User.username.ilike(f'%{search}%')) |
            (Student.full_name.ilike(f'%{search}%')) |
            (User.email.ilike(f'%{search}%'))
        ).all()
    else:
        students = Student.query.all()
    return render_template('admin/students.html', students=students, search=search)

@app.route('/admin/blacklist_student/<int:id>')
@login_required
@admin_required
def blacklist_student(id):
    s = Student.query.get_or_404(id)
    s.is_blacklisted = True
    s.user.is_active = False
    db.session.commit()
    flash('Student blacklisted.', 'danger')
    return redirect(url_for('admin_students'))

@app.route('/admin/drives')
@login_required
@admin_required
def admin_drives():
    return render_template('admin/drives.html', drives=PlacementDrive.query.all())

@app.route('/admin/approve_drive/<int:id>')
@login_required
@admin_required
def approve_drive(id):
    d = PlacementDrive.query.get_or_404(id)
    d.status = 'Approved'
    db.session.commit()
    flash('Drive approved.', 'success')
    return redirect(url_for('admin_drives'))

@app.route('/admin/reject_drive/<int:id>')
@login_required
@admin_required
def reject_drive(id):
    d = PlacementDrive.query.get_or_404(id)
    d.status = 'Rejected'
    db.session.commit()
    flash('Drive rejected.', 'warning')
    return redirect(url_for('admin_drives'))

@app.route('/admin/applications')
@login_required
@admin_required
def admin_applications():
    return render_template('admin/all_applications.html',
        applications=Application.query.all())


if __name__ == '__main__':
    app.run(debug=True)
