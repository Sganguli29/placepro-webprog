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
            flash('Your account has been deactivated or blacklisted.', 'danger')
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
        email    = request.form.get('email')
        username = request.form.get('username')

     
        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            if not existing_user.is_active:
                flash('This email has been blacklisted and cannot register again.', 'danger')
            else:
                flash('Email already registered.', 'danger')
            return redirect(url_for('register_student'))

       
        if User.query.filter_by(username=username).first():
            flash('Username already taken.', 'danger')
            return redirect(url_for('register_student'))

        user = User(username=username, email=email,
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
        email    = request.form.get('email')
        username = request.form.get('username')

        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            if not existing_user.is_active:
                flash('This email has been blacklisted and cannot register again.', 'danger')
            else:
                flash('Email already registered.', 'danger')
            return redirect(url_for('register_company'))

        
        if User.query.filter_by(username=username).first():
            flash('Username already taken.', 'danger')
            return redirect(url_for('register_company'))

        user = User(username=username, email=email,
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
    pending_companies = Company.query.filter_by(approval_status='Pending').count()
    pending_drives    = PlacementDrive.query.filter_by(status='Pending').count()
    return render_template('admin/dashboard.html',
        students=Student.query.count(),
        companies=Company.query.count(),
        drives=PlacementDrive.query.count(),
        applications=Application.query.count(),
        pending_companies=pending_companies,
        pending_drives=pending_drives)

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
    c.is_blacklisted  = True
    c.user.is_active  = False
    db.session.commit()
    flash('Company blacklisted.', 'danger')
    return redirect(url_for('admin_companies'))

@app.route('/admin/unblacklist_company/<int:id>')
@login_required
@admin_required
def unblacklist_company(id):
    c = Company.query.get_or_404(id)
    c.is_blacklisted  = False
    c.user.is_active  = True
    db.session.commit()
    flash('Company unblacklisted.', 'success')
    return redirect(url_for('admin_companies'))

@app.route('/admin/company/<int:id>/profile')
@login_required
@admin_required
def admin_view_company(id):
    company = Company.query.get_or_404(id)
    return render_template('admin/company_profile.html', company=company)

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
    s.is_blacklisted  = True
    s.user.is_active  = False
    db.session.commit()
    flash('Student blacklisted.', 'danger')
    return redirect(url_for('admin_students'))

@app.route('/admin/unblacklist_student/<int:id>')
@login_required
@admin_required
def unblacklist_student(id):
    s = Student.query.get_or_404(id)
    s.is_blacklisted  = False
    s.user.is_active  = True
    db.session.commit()
    flash('Student unblacklisted.', 'success')
    return redirect(url_for('admin_students'))

@app.route('/admin/student/<int:id>/profile')
@login_required
@admin_required
def admin_view_student(id):
    student = Student.query.get_or_404(id)
    return render_template('admin/student_profile.html', student=student)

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

@app.route('/company/dashboard')
@login_required
@company_required
def company_dashboard():
    company = Company.query.filter_by(user_id=current_user.id).first()
    drives  = PlacementDrive.query.filter_by(company_id=company.id).all()
    return render_template('company/dashboard.html', company=company, drives=drives)

@app.route('/company/drive/create', methods=['GET', 'POST'])
@login_required
@company_required
def create_drive():
    company = Company.query.filter_by(user_id=current_user.id).first()
    if company.approval_status != 'Approved':
        flash('You must be approved by admin to create drives.', 'warning')
        return redirect(url_for('company_dashboard'))
    if request.method == 'POST':
        from datetime import datetime as dt
        ds    = request.form.get('deadline')
        drive = PlacementDrive(
            company_id=company.id,
            job_title=request.form.get('job_title'),
            job_description=request.form.get('job_description'),
            eligibility_criteria=request.form.get('eligibility_criteria'),
            required_skills=request.form.get('required_skills'),
            experience_required=request.form.get('experience_required'),
            salary_range=request.form.get('salary_range'),
            deadline=dt.strptime(ds, '%Y-%m-%d') if ds else None
        )
        db.session.add(drive)
        db.session.commit()
        flash('Drive submitted for admin approval.', 'success')
        return redirect(url_for('company_dashboard'))
    return render_template('company/drive_form.html')

@app.route('/company/drive/edit/<int:id>', methods=['GET', 'POST'])
@login_required
@company_required
def edit_drive(id):
    drive = PlacementDrive.query.get_or_404(id)
    if drive.status != 'Pending':
        flash('You can only edit drives that are still pending approval.', 'warning')
        return redirect(url_for('company_dashboard'))
    if request.method == 'POST':
        from datetime import datetime as dt
        ds = request.form.get('deadline')
        drive.job_title            = request.form.get('job_title')
        drive.job_description      = request.form.get('job_description')
        drive.eligibility_criteria = request.form.get('eligibility_criteria')
        drive.required_skills      = request.form.get('required_skills')
        drive.experience_required  = request.form.get('experience_required')
        drive.salary_range         = request.form.get('salary_range')
        drive.deadline             = dt.strptime(ds, '%Y-%m-%d') if ds else None
        db.session.commit()
        flash('Drive updated successfully.', 'success')
        return redirect(url_for('company_dashboard'))
    return render_template('company/edit_drive.html', drive=drive)

@app.route('/company/drive/close/<int:id>')
@login_required
@company_required
def close_drive(id):
    drive        = PlacementDrive.query.get_or_404(id)
    drive.status = 'Closed'
    db.session.commit()
    flash('Drive closed.', 'info')
    return redirect(url_for('company_dashboard'))

@app.route('/company/drive/delete/<int:id>')
@login_required
@company_required
def delete_drive(id):
    drive = PlacementDrive.query.get_or_404(id)
    db.session.delete(drive)
    db.session.commit()
    flash('Drive deleted.', 'success')
    return redirect(url_for('company_dashboard'))

@app.route('/company/drive/<int:id>')
@login_required
@company_required
def drive_detail_company(id):
    drive = PlacementDrive.query.get_or_404(id)
    return render_template('company/drive_detail.html', drive=drive)

@app.route('/company/drive/<int:id>/applicants')
@login_required
@company_required
def view_applicants(id):
    drive = PlacementDrive.query.get_or_404(id)
    apps  = Application.query.filter_by(drive_id=id).all()
    return render_template('company/applicants.html', drive=drive, applications=apps)

@app.route('/company/student/<int:student_id>/profile')
@login_required
@company_required
def view_student_profile(student_id):
    student = Student.query.get_or_404(student_id)
    return render_template('company/student_profile.html', student=student)

@app.route('/company/application/<int:id>/status', methods=['POST'])
@login_required
@company_required
def update_status(id):
    application        = Application.query.get_or_404(id)
    application.status = request.form.get('status')
    db.session.commit()
    flash('Status updated.', 'success')
    return redirect(request.referrer or url_for('company_dashboard'))

@app.route('/student/dashboard')
@login_required
@student_required
def student_dashboard():
    student = Student.query.filter_by(user_id=current_user.id).first()
    search  = request.args.get('search', '')
    if search:
        drives = PlacementDrive.query.filter(
            PlacementDrive.status == 'Approved',
            (PlacementDrive.job_title.ilike(f'%{search}%')) |
            (PlacementDrive.required_skills.ilike(f'%{search}%'))
        ).all()
        company_drives = PlacementDrive.query.join(Company).filter(
            PlacementDrive.status == 'Approved',
            Company.company_name.ilike(f'%{search}%')
        ).all()
        drive_ids = {d.id for d in drives}
        for d in company_drives:
            if d.id not in drive_ids:
                drives.append(d)
                drive_ids.add(d.id)
    else:
        drives = PlacementDrive.query.filter_by(status='Approved').all()
    my_apps     = Application.query.filter_by(student_id=student.id).all()
    applied_ids = [a.drive_id for a in my_apps]
    return render_template('student/dashboard.html',
        student=student, drives=drives,
        my_apps=my_apps, applied_ids=applied_ids, search=search)

@app.route('/student/apply/<int:drive_id>')
@login_required
@student_required
def apply_drive(drive_id):
    student  = Student.query.filter_by(user_id=current_user.id).first()
    existing = Application.query.filter_by(
        student_id=student.id, drive_id=drive_id).first()
    if existing:
        flash('You have already applied for this drive.', 'warning')
        return redirect(url_for('student_dashboard'))
    db.session.add(Application(student_id=student.id, drive_id=drive_id))
    db.session.commit()
    flash('Application submitted successfully!', 'success')
    return redirect(url_for('student_dashboard'))

@app.route('/student/withdraw/<int:application_id>')
@login_required
@student_required
def withdraw_application(application_id):
    application = Application.query.get_or_404(application_id)
    student     = Student.query.filter_by(user_id=current_user.id).first()
    if application.student_id != student.id:
        flash('Unauthorized action.', 'danger')
        return redirect(url_for('student_dashboard'))
    if application.status != 'Applied':
        flash('You can only withdraw applications that are still pending.', 'warning')
        return redirect(url_for('student_dashboard'))
    db.session.delete(application)
    db.session.commit()
    flash('Application withdrawn successfully.', 'success')
    return redirect(url_for('student_dashboard'))

@app.route('/student/drive/<int:drive_id>')
@login_required
@student_required
def drive_detail_student(drive_id):
    drive = PlacementDrive.query.get_or_404(drive_id)
    return render_template('student/drive_detail.html', drive=drive)

@app.route('/student/profile', methods=['GET', 'POST'])
@login_required
@student_required
def student_profile():
    student = Student.query.filter_by(user_id=current_user.id).first()
    if request.method == 'POST':
        student.full_name  = request.form.get('full_name')
        student.phone      = request.form.get('phone')
        student.department = request.form.get('department')
        student.cgpa       = float(request.form.get('cgpa') or 0)
        student.skills     = request.form.get('skills')
        if 'resume' in request.files:
            file = request.files['resume']
            if file.filename != '':
                filename = secure_filename(file.filename)
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                student.resume_filename = filename
        db.session.commit()
        flash('Profile updated successfully!', 'success')
        return redirect(url_for('student_profile'))
    return render_template('student/profile.html', student=student)

@app.route('/student/history')
@login_required
@student_required
def student_history():
    student = Student.query.filter_by(user_id=current_user.id).first()
    apps    = Application.query.filter_by(student_id=student.id).all()
    return render_template('student/history.html', applications=apps)


@app.route('/admin/charts')
@login_required
@admin_required
def admin_charts():
    # Application status distribution
    statuses = ['Applied', 'Shortlisted', 'Interview', 'Selected', 'Rejected', 'Placed']
    status_counts = [Application.query.filter_by(status=s).count() for s in statuses]

    # Drives per company
    companies = Company.query.filter_by(approval_status='Approved').all()
    company_names = [c.company_name for c in companies]
    drive_counts = [len(c.drives) for c in companies]

    return render_template('admin/charts.html',
        statuses=statuses,
        status_counts=status_counts,
        company_names=company_names,
        drive_counts=drive_counts,
        total_students=Student.query.count(),
        total_companies=Company.query.count(),
        total_drives=PlacementDrive.query.count(),
        total_applications=Application.query.count()
    )

if __name__ == '__main__':
    app.run(debug=True)
