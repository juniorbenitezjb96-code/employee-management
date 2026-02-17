from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from app.models import User
from app.forms import LoginForm
from app.models import db

bp = Blueprint('auth', __name__)

@bp.route('/')
def index():
    if current_user.is_authenticated:
        if current_user.is_admin():
            return redirect(url_for('admin.dashboard'))
        elif current_user.role == 'administrativo':
            return redirect(url_for('administrativo.empleados_administrativos'))
        elif current_user.role == 'supervisor':
            return redirect(url_for('supervisor.empleados_con_turno'))
        else:
            return redirect(url_for('supervisor.empleados_con_turno'))
    return redirect(url_for('auth.login'))

@bp.route('/login', methods=['GET', 'POST'])
def login():
    # Si ya está autenticado, redirigir según su rol
    if current_user.is_authenticated:
        if current_user.is_admin():
            return redirect(url_for('admin.dashboard'))
        elif current_user.role == 'administrativo':
            return redirect(url_for('administrativo.empleados_administrativos'))
        else:
            return redirect(url_for('supervisor.empleados_con_turno'))
    
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        
        if user and user.check_password(form.password.data) and user.is_active:
            login_user(user, remember=True)
            next_page = request.args.get('next')
            
            flash(f'Bienvenido, {user.nombre_completo}!', 'success')
            
            # Redirigir según el rol del usuario
            if user.is_admin():
                return redirect(next_page or url_for('admin.dashboard'))
            elif user.role == 'administrativo':
                return redirect(next_page or url_for('administrativo.empleados_administrativos'))
            else:
                return redirect(next_page or url_for('supervisor.empleados_con_turno'))
        else:
            flash('Usuario o contraseña incorrectos.', 'danger')
    
    return render_template('login.html', form=form)

@bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Sesión cerrada correctamente.', 'info')
    return redirect(url_for('auth.login'))