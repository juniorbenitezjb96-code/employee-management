from flask import Blueprint, render_template, redirect, url_for, flash, request, send_file
from flask_login import login_required, current_user
from app.models import User, Employee, Shift, Attendance
from app.forms import UserForm, UploadShiftsForm, ReportFilterForm
from app.utils import admin_required, process_excel_shifts, generate_report_excel
from app import db
from datetime import datetime, date, time, timedelta
import os
import pandas as pd

bp = Blueprint('admin', __name__)

@bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    total_employees = Employee.query.count()
    total_supervisors = User.query.filter_by(role='supervisor').count()
    today_shifts = Shift.query.filter_by(fecha=date.today()).count()
    today_attendances = Attendance.query.filter_by(fecha_registro=date.today()).count()
    
    return render_template('admin/dashboard.html',
                         total_employees=total_employees,
                         total_supervisors=total_supervisors,
                         today_shifts=today_shifts,
                         today_attendances=today_attendances)

@bp.route('/users', methods=['GET', 'POST'])
@login_required
@admin_required
def users():
    form = UserForm()
    users_list = User.query.all()
    
    if form.validate_on_submit():
        user = User(
            username=form.username.data,
            email=form.email.data,
            nombre_completo=form.nombre_completo.data,
            role=form.role.data
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash('Usuario creado exitosamente.', 'success')
        return redirect(url_for('admin.users'))
    
    return render_template('admin/users.html', form=form, users=users_list)

@bp.route('/upload-shifts', methods=['GET', 'POST'])
@login_required
@admin_required
def upload_shifts():
    form = UploadShiftsForm()
    
    if form.validate_on_submit():
        file = request.files['file']
        if file and file.filename.endswith(('.xlsx', '.xls')):
            filename = f"shifts_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
            filepath = os.path.join('uploads', filename)
            file.save(filepath)
            
            success, result = process_excel_shifts(filepath)
            
            if success:
                # Insertar turnos
                for shift_data in result:
                    # Verificar si ya existe turno para ese empleado y fecha
                    existing = Shift.query.filter_by(
                        employee_id=shift_data['employee_id'],
                        fecha=shift_data['fecha']
                    ).first()
                    
                    if existing:
                        # Actualizar turno existente
                        existing.hora_inicio = shift_data['hora_inicio']
                        existing.hora_fin = shift_data['hora_fin']
                        existing.ciudad = shift_data['ciudad']
                    else:
                        new_shift = Shift(**shift_data)
                        db.session.add(new_shift)
                
                db.session.commit()
                flash(f'Se cargaron {len(result)} turnos exitosamente.', 'success')
            else:
                flash(result, 'danger')
            
            # Limpiar archivo temporal
            if os.path.exists(filepath):
                os.remove(filepath)
        else:
            flash('Por favor suba un archivo Excel válido.', 'warning')
    
    return render_template('admin/upload_shifts.html', form=form)

@bp.route('/employees')
@login_required
@admin_required
def employees():
    employees_list = Employee.query.all()
    return render_template('admin/employees.html', employees=employees_list)

@bp.route('/employee/<int:id>/edit-shift', methods=['POST'])
@login_required
@admin_required
def edit_shift(id):
    employee = Employee.query.get_or_404(id)
    shift_id = request.form.get('shift_id')
    hora_inicio = request.form.get('hora_inicio')
    hora_fin = request.form.get('hora_fin')
    
    if shift_id:
        shift = Shift.query.get_or_404(shift_id)
        shift.hora_inicio = datetime.strptime(hora_inicio, '%H:%M').time()
        shift.hora_fin = datetime.strptime(hora_fin, '%H:%M').time()
        db.session.commit()
        flash('Turno actualizado correctamente.', 'success')
    
    return redirect(url_for('admin.employees'))

@bp.route('/reports', methods=['GET', 'POST'])
@login_required
@admin_required
def reports():
    form = ReportFilterForm()
    
    # Cargar opciones para filtros
    ciudades = db.session.query(Employee.ciudad).distinct().all()
    form.ciudad.choices = [('', 'Todas')] + [(c[0], c[0]) for c in ciudades]
    
    empleados = Employee.query.all()
    form.empleado.choices = [(0, 'Todos')] + [(e.id, f"{e.cedula} - {e.nombre_completo}") for e in empleados]
    
    attendances = []
    
    if request.method == 'POST' and form.validate():
        query = Attendance.query.join(Shift).join(Employee)
        
        if form.fecha_inicio.data:
            query = query.filter(Attendance.fecha_registro >= form.fecha_inicio.data)
        if form.fecha_fin.data:
            query = query.filter(Attendance.fecha_registro <= form.fecha_fin.data)
        if form.ciudad.data:
            query = query.filter(Employee.ciudad == form.ciudad.data)
        if form.empleado.data and form.empleado.data != 0:
            query = query.filter(Employee.id == form.empleado.data)
        
        attendances = query.order_by(Attendance.fecha_registro.desc()).all()
        
        # Si es descarga
        if 'download' in request.form:
            filename = f"reporte_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
            filepath = generate_report_excel(attendances, filename)
            return send_file(filepath, as_attachment=True, download_name=filename)
    
    return render_template('admin/reports.html', form=form, attendances=attendances)

@bp.route('/malla-completa')
@login_required
@admin_required
def malla_completa():
    # Obtener parámetros de filtro
    fecha_str = request.args.get('fecha', date.today().isoformat())
    ciudad = request.args.get('ciudad', '')
    
    try:
        fecha = datetime.strptime(fecha_str, '%Y-%m-%d').date()
    except:
        fecha = date.today()
    
    # Query base: todos los turnos de la fecha seleccionada
    query = Shift.query.join(Employee).filter(Shift.fecha == fecha)
    
    if ciudad:
        query = query.filter(Employee.ciudad == ciudad)
    
    shifts = query.order_by(Employee.nombre_completo).all()
    
    # Obtener ciudades únicas para el filtro
    ciudades = db.session.query(Employee.ciudad).distinct().all()
    
    return render_template('admin/malla_completa.html', 
                         shifts=shifts, 
                         fecha=fecha,
                         ciudades=[c[0] for c in ciudades],
                         selected_ciudad=ciudad)

@bp.route('/malla-semanal')
@login_required
@admin_required
def malla_semanal():
    # Vista semanal de la malla
    fecha_inicio_str = request.args.get('fecha_inicio', date.today().isoformat())
    
    try:
        fecha_inicio = datetime.strptime(fecha_inicio_str, '%Y-%m-%d').date()
    except:
        fecha_inicio = date.today()
    
    # Calcular fin de semana (7 días)
    fecha_fin = fecha_inicio + timedelta(days=6)
    
    shifts = Shift.query.join(Employee).filter(
        Shift.fecha >= fecha_inicio,
        Shift.fecha <= fecha_fin
    ).order_by(Shift.fecha, Employee.nombre_completo).all()
    
    # Organizar por fecha
    shifts_por_fecha = {}
    for shift in shifts:
        if shift.fecha not in shifts_por_fecha:
            shifts_por_fecha[shift.fecha] = []
        shifts_por_fecha[shift.fecha].append(shift)
    
    return render_template('admin/malla_semanal.html',
                         shifts_por_fecha=shifts_por_fecha,
                         fecha_inicio=fecha_inicio,
                         fecha_fin=fecha_fin)