from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, time

db = SQLAlchemy()

# Tabla intermedia para asignación de supervisores a empleados
supervisor_assignments = db.Table('supervisor_assignments',
    db.Column('supervisor_id', db.Integer, db.ForeignKey('users.id'), primary_key=True),
    db.Column('employee_id', db.Integer, db.ForeignKey('employees.id'), primary_key=True)
)

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256))
    role = db.Column(db.String(20), nullable=False, default='supervisor')
    nombre_completo = db.Column(db.String(150))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relación: un supervisor puede tener varios empleados asignados
    assigned_employees = db.relationship('Employee', secondary=supervisor_assignments,
                                        back_populates='assigned_supervisors')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def is_admin(self):
        return self.role == 'admin'
    
    def is_supervisor(self):
        return self.role == 'supervisor'

class Employee(db.Model):
    __tablename__ = 'employees'
    
    id = db.Column(db.Integer, primary_key=True)
    cedula = db.Column(db.String(20), unique=True, nullable=False, index=True)
    nombre_completo = db.Column(db.String(150), nullable=False)
    ciudad = db.Column(db.String(100), nullable=False, index=True)
    cargo = db.Column(db.String(100), nullable=True, index=True)
    activo = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relaciones
    shifts = db.relationship('Shift', back_populates='employee', lazy='dynamic',
                           cascade='all, delete-orphan')
    attendances = db.relationship('Attendance', back_populates='employee', lazy='dynamic')
    
    # Relación: un empleado puede tener varios supervisores asignados
    assigned_supervisors = db.relationship('User', secondary=supervisor_assignments,
                                          back_populates='assigned_employees')
    
    def __repr__(self):
        return f'<Employee {self.cedula} - {self.nombre_completo}>'
    
    def es_administrativo(self):
        return self.cargo and self.cargo.lower() == 'administrativo'
    
    def es_operativo(self):
        return not self.cargo or self.cargo.lower() != 'administrativo'

class Shift(db.Model):
    __tablename__ = 'shifts'
    
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employees.id'), nullable=False)
    fecha = db.Column(db.Date, nullable=False, index=True)
    hora_inicio = db.Column(db.Time, nullable=False)
    hora_fin = db.Column(db.Time, nullable=False)
    ciudad = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relaciones
    employee = db.relationship('Employee', back_populates='shifts')
    attendance = db.relationship('Attendance', back_populates='shift', uselist=False,
                                cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Shift {self.fecha} {self.hora_inicio}-{self.hora_fin}>'

class Attendance(db.Model):
    __tablename__ = 'attendances'
    
    id = db.Column(db.Integer, primary_key=True)
    shift_id = db.Column(db.Integer, db.ForeignKey('shifts.id'), unique=True, nullable=False)
    employee_id = db.Column(db.Integer, db.ForeignKey('employees.id'), nullable=False)
    supervisor_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    fecha_registro = db.Column(db.Date, nullable=False, default=datetime.utcnow().date)
    hora_registro = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Estado de asistencia
    asistio = db.Column(db.Boolean, nullable=False)
    hora_extra = db.Column(db.Boolean, default=False)
    hora_inicio_extra = db.Column(db.Time, nullable=True)
    hora_fin_extra = db.Column(db.Time, nullable=True)
    
    # Novedades
    novedad = db.Column(db.Text)
    
    # Relaciones
    shift = db.relationship('Shift', back_populates='attendance')
    employee = db.relationship('Employee', back_populates='attendances')
    supervisor = db.relationship('User')
    
    def __repr__(self):
        status = "Asistió" if self.asistio else "No asistió"
        return f'<Attendance {self.employee.nombre_completo} - {status}>'