import pandas as pd
from datetime import datetime, time
from functools import wraps
from flask import flash, redirect, url_for, current_app
from flask_login import current_user
import os
import re

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin():
            flash('Acceso denegado. Se requieren privilegios de administrador.', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

def administrativo_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'administrativo':
            flash('Acceso denegado. Se requieren privilegios de administrativo.', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

def supervisor_o_administrativo_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for('auth.login'))
        if current_user.role not in ['supervisor', 'administrativo', 'admin']:
            flash('Acceso denegado.', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

def supervisor_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_supervisor():
            flash('Acceso denegado. Se requieren privilegios de supervisor.', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function


def process_excel_shifts(file_path):
    """
    Procesa archivo Excel con formato:
    cedula | nombre | inicio_turno | fin_turno | ciudad | fecha (opcional) | cargo (opcional)
    """
    try:
        df = pd.read_excel(file_path)

        # Normalizar nombres de columnas
        df.columns = [col.lower().strip().replace(' ', '_') for col in df.columns]

        required_cols = ['cedula', 'nombre', 'inicio_turno', 'fin_turno', 'ciudad']
        missing_cols = [col for col in required_cols if col not in df.columns]

        if missing_cols:
            return False, f"Columnas faltantes: {', '.join(missing_cols)}"

        shifts_data = []
        errors = []

        for idx, row in df.iterrows():
            try:
                from app.models import Employee
                from app import db

                cedula = str(row['cedula']).strip()
                nombre = str(row['nombre']).strip()
                ciudad = str(row['ciudad']).strip()

                # 👇 NUEVO: leer cargo si existe
                cargo = str(row['cargo']).strip() if 'cargo' in df.columns and pd.notna(row['cargo']) else None

                employee = Employee.query.filter_by(cedula=cedula).first()

                if not employee:
                    employee = Employee(
                        cedula=cedula,
                        nombre_completo=nombre,
                        ciudad=ciudad,
                        cargo=cargo  # 👈 NUEVO
                    )
                    db.session.add(employee)
                    db.session.flush()
                else:
                    # 👇 Actualizar cargo si viene en el excel
                    if cargo:
                        employee.cargo = cargo

                # =========================
                # FECHA
                # =========================
                if 'fecha' in df.columns and pd.notna(row['fecha']):
                    if isinstance(row['fecha'], str):
                        fecha = None
                        for fmt in ['%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%m/%d/%Y']:
                            try:
                                fecha = datetime.strptime(row['fecha'], fmt).date()
                                break
                            except:
                                continue
                        if fecha is None:
                            fecha = pd.to_datetime(row['fecha']).date()
                    elif isinstance(row['fecha'], datetime):
                        fecha = row['fecha'].date()
                    else:
                        fecha = pd.to_datetime(row['fecha']).date()
                else:
                    fecha = datetime.now().date()

                # =========================
                # HORAS
                # =========================
                def parse_hora(valor_hora):
                    if pd.isna(valor_hora):
                        raise ValueError("Hora vacía")

                    if hasattr(valor_hora, 'hour'):
                        return valor_hora.time() if hasattr(valor_hora, 'time') else valor_hora

                    hora_str = str(valor_hora).strip()

                    # limpiar AM/PM en español
                    hora_str = re.sub(r'a\.\s*m\.?$', ' AM', hora_str, flags=re.IGNORECASE)
                    hora_str = re.sub(r'p\.\s*m\.?$', ' PM', hora_str, flags=re.IGNORECASE)
                    hora_str = re.sub(r'\s*a\.?m\.?$', ' AM', hora_str, flags=re.IGNORECASE)
                    hora_str = re.sub(r'\s*p\.?m\.?$', ' PM', hora_str, flags=re.IGNORECASE)
                    hora_str = re.sub(r'(\d)([AP]M)', r'\1 \2', hora_str)

                    formatos = [
                        '%H:%M',
                        '%H:%M:%S',
                        '%I:%M %p',
                        '%I:%M:%S %p',
                        '%I:%M%p',
                        '%I:%M:%S%p',
                        '%I %p'
                    ]

                    for fmt in formatos:
                        try:
                            return datetime.strptime(hora_str, fmt).time()
                        except:
                            continue

                    raise ValueError(f"No se pudo parsear: {valor_hora}")

                hora_inicio = parse_hora(row['inicio_turno'])
                hora_fin = parse_hora(row['fin_turno'])

                # =========================
                # GUARDAR TURNO
                # =========================
                shifts_data.append({
                    'employee_id': employee.id,
                    'fecha': fecha,
                    'hora_inicio': hora_inicio,
                    'hora_fin': hora_fin,
                    'ciudad': ciudad
                })

            except Exception as e:
                errors.append(f"Fila {idx + 2}: {str(e)}")

        if errors:
            return False, f"Errores en procesamiento: {'; '.join(errors[:5])}"

        return True, shifts_data

    except Exception as e:
        return False, f"Error al leer archivo: {str(e)}"


def generate_report_excel(attendances, filename):
    """Genera reporte Excel con hora de inicio y fin automática"""
    data = []
    now = datetime.now()

    for att in attendances:
        row = {
            'Fecha': att.fecha_registro,
            'Cédula': att.employee.cedula,
            'Nombre': att.employee.nombre_completo,
            'Ciudad': att.employee.ciudad,
            'Cargo': getattr(att.employee, 'cargo', ''),  # 👈 NUEVO
            'Turno Programado': f"{att.shift.hora_inicio} - {att.shift.hora_fin}",
            'Asistencia': 'Asistió' if att.asistio else 'No asistió',
            'Hora Extra': 'Sí' if att.hora_extra else 'No',
            'Inicio Extra': att.hora_inicio_extra if att.hora_extra else '',
            'Fin Extra': att.hora_fin_extra if att.hora_extra else '',
            'Novedades': att.novedad or '',
            'Supervisor': att.supervisor.nombre_completo,
            'Hora Descarga': now.strftime('%H:%M:%S'),
            'Fecha Descarga': now.strftime('%Y-%m-%d')
        }
        data.append(row)

    df = pd.DataFrame(data)

    upload_folder = os.path.join(current_app.root_path, '..', 'uploads')
    upload_folder = os.path.abspath(upload_folder)

    if not os.path.exists(upload_folder):
        os.makedirs(upload_folder)

    filepath = os.path.join(upload_folder, filename)
    df.to_excel(filepath, index=False, engine='openpyxl')

    return filepath
