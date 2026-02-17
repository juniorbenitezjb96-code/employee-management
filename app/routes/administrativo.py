from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.models import Employee, Shift, Attendance
from app.forms import AttendanceForm
from app.utils import administrativo_required
from app import db
from datetime import datetime, date

bp = Blueprint('administrativo', __name__, url_prefix='/administrativo')

@bp.route('/dashboard')
@login_required
@administrativo_required
def dashboard():
    """Vista del usuario administrativo: solo empleados con cargo 'administrativo'"""
    today = date.today()
    return redirect(url_for('administrativo.empleados_administrativos', fecha=today.isoformat()))

@bp.route('/empleados-administrativos')
@login_required
@administrativo_required
def empleados_administrativos():
    """
    Usuario administrativo ve SOLO empleados con cargo = 'administrativo'
    que tienen turno en la fecha seleccionada
    """
    fecha_str = request.args.get('fecha', date.today().isoformat())
    ciudad = request.args.get('ciudad', '')
    nombre = request.args.get('nombre', '')
    
    try:
        fecha = datetime.strptime(fecha_str, '%Y-%m-%d').date()
    except:
        fecha = date.today()
    
    # SOLO empleados con cargo 'administrativo' que tienen turno
    query = Shift.query.join(Employee).filter(
        Shift.fecha == fecha,
        Employee.cargo == 'administrativo'  # FILTRO CLAVE
    )
    
    if ciudad:
        query = query.filter(Employee.ciudad.ilike(f'%{ciudad}%'))
    if nombre:
        query = query.filter(Employee.nombre_completo.ilike(f'%{nombre}%'))
    
    shifts = query.order_by(Employee.nombre_completo).all()
    
    empleados_data = []
    for shift in shifts:
        attendance = Attendance.query.filter_by(shift_id=shift.id).first()
        empleados_data.append({
            'employee': shift.employee,
            'shift': shift,
            'attendance': attendance
        })
    
    ciudades = db.session.query(Employee.ciudad).filter(
        Employee.cargo == 'administrativo'
    ).distinct().all()
    
    return render_template('administrativo/empleados_administrativos.html',
                         empleados_data=empleados_data,
                         fecha=fecha,
                         ciudades=[c[0] for c in ciudades],
                         selected_ciudad=ciudad,
                         selected_nombre=nombre,
                         total_empleados=len(empleados_data))

@bp.route('/register-attendance/<int:shift_id>', methods=['GET', 'POST'])
@login_required
@administrativo_required
def register_attendance(shift_id):
    """Registrar asistencia de empleado administrativo"""
    shift = Shift.query.join(Employee).filter(
        Shift.id == shift_id,
        Employee.cargo == 'administrativo'
    ).first_or_404()
    
    existing = Attendance.query.filter_by(shift_id=shift_id).first()
    form = AttendanceForm(obj=existing)
    
    if form.validate_on_submit():
        if existing:
            existing.asistio = form.asistio.data == 'true'
            existing.hora_extra = form.hora_extra.data
            existing.hora_inicio_extra = form.hora_inicio_extra.data
            existing.hora_fin_extra = form.hora_fin_extra.data
            existing.novedad = form.novedad.data
            existing.supervisor_id = current_user.id
            flash('Asistencia actualizada correctamente.', 'success')
        else:
            attendance = Attendance(
                shift_id=shift_id,
                employee_id=shift.employee_id,
                supervisor_id=current_user.id,
                asistio=form.asistio.data == 'true',
                hora_extra=form.hora_extra.data,
                hora_inicio_extra=form.hora_inicio_extra.data,
                hora_fin_extra=form.hora_fin_extra.data,
                novedad=form.novedad.data
            )
            db.session.add(attendance)
            flash('Asistencia registrada correctamente.', 'success')
        
        db.session.commit()
        return redirect(url_for('administrativo.empleados_administrativos', fecha=shift.fecha.isoformat()))
    
    return render_template('administrativo/attendance.html', 
                         form=form, 
                         shift=shift, 
                         employee=shift.employee,
                         existing=existing)