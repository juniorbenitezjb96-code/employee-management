from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.models import Employee, Shift, Attendance
from app.forms import AttendanceForm
from app.utils import supervisor_required
from app import db
from datetime import datetime, date, timedelta

bp = Blueprint('supervisor', __name__)

@bp.route('/dashboard')
@login_required
@supervisor_required
def dashboard():
    """
    Dashboard de solo lectura para supervisores.
    Muestra la malla de turnos sin opción de editar.
    """
    fecha_str = request.args.get('fecha', date.today().isoformat())
    
    try:
        fecha = datetime.strptime(fecha_str, '%Y-%m-%d').date()
    except:
        fecha = date.today()
    
    # Validar que no sea fecha futura para el mensaje de alerta
    hoy = date.today()
    es_futuro = fecha > hoy
    
    # Obtener rango de fechas (3 días antes y 3 después para contexto)
    fecha_inicio = fecha - timedelta(days=3)
    fecha_fin = fecha + timedelta(days=3)
    
    # Empleados SIN cargo administrativo
    shifts = Shift.query.join(Employee).filter(
        Shift.fecha >= fecha_inicio,
        Shift.fecha <= fecha_fin
    ).filter(
        db.or_(
            Employee.cargo == None,
            Employee.cargo == '',
            Employee.cargo != 'administrativo'
        )
    ).order_by(Shift.fecha, Employee.nombre_completo).all()
    
    # Organizar por fecha
    shifts_por_fecha = {}
    for shift in shifts:
        if shift.fecha not in shifts_por_fecha:
            shifts_por_fecha[shift.fecha] = []
        shifts_por_fecha[shift.fecha].append({
            'shift': shift,
            'attendance': Attendance.query.filter_by(shift_id=shift.id).first()
        })
    
    # Ciudades disponibles
    ciudades = db.session.query(Employee.ciudad).filter(
        db.or_(
            Employee.cargo == None,
            Employee.cargo == '',
            Employee.cargo != 'administrativo'
        )
    ).distinct().all()
    
    return render_template('supervisor/dashboard.html',
                         shifts_por_fecha=shifts_por_fecha,
                         fecha_actual=fecha,
                         hoy=hoy,
                         es_futuro=es_futuro,
                         fecha_inicio=fecha_inicio,
                         fecha_fin=fecha_fin,
                         ciudades=[c[0] for c in ciudades])

@bp.route('/agregar-novedad/<int:shift_id>', methods=['GET', 'POST'])
@login_required
@supervisor_required
def agregar_novedad(shift_id):
    """
    Permite agregar novedad solo para hoy o días pasados.
    No permite modificar fechas futuras.
    """
    shift = Shift.query.join(Employee).filter(
        Shift.id == shift_id,
        db.or_(
            Employee.cargo == None,
            Employee.cargo == '',
            Employee.cargo != 'administrativo'
        )
    ).first_or_404()
    
    hoy = date.today()
    
    # Validar que no sea fecha futura
    if shift.fecha > hoy:
        flash('No puede agregar novedades para fechas futuras.', 'danger')
        return redirect(url_for('supervisor.dashboard', fecha=shift.fecha.isoformat()))
    
    existing = Attendance.query.filter_by(shift_id=shift_id).first()
    
    if request.method == 'POST':
        novedad = request.form.get('novedad', '').strip()
        
        if not novedad:
            flash('La novedad no puede estar vacía.', 'warning')
            return redirect(url_for('supervisor.agregar_novedad', shift_id=shift_id))
        
        if existing:
            # Actualizar novedad existente
            existing.novedad = novedad
            existing.supervisor_id = current_user.id
            flash('Novedad actualizada correctamente.', 'success')
        else:
            # Crear nueva asistencia solo con novedad (sin marcar asistencia)
            attendance = Attendance(
                shift_id=shift_id,
                employee_id=shift.employee_id,
                supervisor_id=current_user.id,
                asistio=False,  # No marca asistencia, solo novedad
                hora_extra=False,
                novedad=novedad
            )
            db.session.add(attendance)
            flash('Novedad registrada correctamente.', 'success')
        
        db.session.commit()
        return redirect(url_for('supervisor.dashboard', fecha=shift.fecha.isoformat()))
    
    return render_template('supervisor/agregar_novedad.html',
                         shift=shift,
                         employee=shift.employee,
                         existing=existing,
                         hoy=hoy,
                         es_editable=shift.fecha <= hoy)

@bp.route('/empleados-con-turno')
@login_required
@supervisor_required
def empleados_con_turno():
    """
    Vista del Supervisor: SOLO empleados SIN cargo 'administrativo' que tienen turno
    """
    fecha_str = request.args.get('fecha', date.today().isoformat())
    ciudad = request.args.get('ciudad', '')
    nombre = request.args.get('nombre', '')
    
    try:
        fecha = datetime.strptime(fecha_str, '%Y-%m-%d').date()
    except:
        fecha = date.today()
    
    # EXCLUIR empleados con cargo 'administrativo'
    query = Shift.query.join(Employee).filter(
        Shift.fecha == fecha
    ).filter(
        db.or_(
            Employee.cargo == None,
            Employee.cargo == '',
            Employee.cargo != 'administrativo'
        )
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
    
    # Ciudades de empleados NO administrativos
    ciudades = db.session.query(Employee.ciudad).filter(
        db.or_(
            Employee.cargo == None,
            Employee.cargo == '',
            Employee.cargo != 'administrativo'
        )
    ).distinct().all()
    
    return render_template('supervisor/empleados_con_turno.html',
                         empleados_data=empleados_data,
                         fecha=fecha,
                         ciudades=[c[0] for c in ciudades],
                         selected_ciudad=ciudad,
                         selected_nombre=nombre,
                         total_empleados=len(empleados_data))

@bp.route('/register-attendance/<int:shift_id>', methods=['GET', 'POST'])
@login_required
@supervisor_required
def register_attendance(shift_id):
    shift = Shift.query.join(Employee).filter(
        Shift.id == shift_id,
        db.or_(
            Employee.cargo == None,
            Employee.cargo == '',
            Employee.cargo != 'administrativo'
        )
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
        return redirect(url_for('supervisor.empleados_con_turno', fecha=shift.fecha.isoformat()))
    
    return render_template('supervisor/attendance.html', 
                         form=form, 
                         shift=shift, 
                         employee=shift.employee,
                         existing=existing)

@bp.route('/guardar-asistencias', methods=['POST'])
@login_required
@supervisor_required
def guardar_asistencias():
    """Guarda todas las asistencias del formulario inline"""
    fecha_str = request.form.get('fecha', date.today().isoformat())
    
    try:
        fecha = datetime.strptime(fecha_str, '%Y-%m-%d').date()
    except:
        fecha = date.today()
    
    shift_ids = request.form.getlist('shift_ids')
    guardados = 0
    
    for shift_id in shift_ids:
        shift_id = int(shift_id)
        asistio = request.form.get(f'asistio_{shift_id}')
        
        if not asistio:
            continue
            
        hora_extra = request.form.get(f'hora_extra_{shift_id}') == 'on'
        hora_inicio_extra = request.form.get(f'hora_inicio_extra_{shift_id}')
        hora_fin_extra = request.form.get(f'hora_fin_extra_{shift_id}')
        novedad = request.form.get(f'novedad_{shift_id}', '')
        
        # Convertir strings a time objects si existen
        from datetime import datetime as dt
        hora_inicio_extra_time = None
        hora_fin_extra_time = None
        
        if hora_inicio_extra:
            hora_inicio_extra_time = dt.strptime(hora_inicio_extra, '%H:%M').time()
        if hora_fin_extra:
            hora_fin_extra_time = dt.strptime(hora_fin_extra, '%H:%M').time()
        
        # Buscar o crear asistencia
        existing = Attendance.query.filter_by(shift_id=shift_id).first()
        
        if existing:
            existing.asistio = asistio == 'true'
            existing.hora_extra = hora_extra
            existing.hora_inicio_extra = hora_inicio_extra_time
            existing.hora_fin_extra = hora_fin_extra_time
            existing.novedad = novedad if novedad else None
            existing.supervisor_id = current_user.id
        else:
            shift = Shift.query.get(shift_id)
            attendance = Attendance(
                shift_id=shift_id,
                employee_id=shift.employee_id,
                supervisor_id=current_user.id,
                asistio=asistio == 'true',
                hora_extra=hora_extra,
                hora_inicio_extra=hora_inicio_extra_time,
                hora_fin_extra=hora_fin_extra_time,
                novedad=novedad if novedad else None
            )
            db.session.add(attendance)
        
        guardados += 1
    
    db.session.commit()
    flash(f'Se guardaron {guardados} registros de asistencia correctamente.', 'success')
    
    return redirect(url_for('supervisor.empleados_con_turno', fecha=fecha.isoformat()))