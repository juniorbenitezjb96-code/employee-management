from flask_wtf import FlaskForm
from wtforms import (
    StringField, 
    PasswordField, 
    SelectField, 
    DateField, 
    TimeField,
    BooleanField, 
    TextAreaField, 
    SubmitField, 
    FileField
)
from wtforms.validators import DataRequired, Email, EqualTo, Length, Optional

class LoginForm(FlaskForm):
    username = StringField('Usuario', validators=[DataRequired()])
    password = PasswordField('Contraseña', validators=[DataRequired()])
    submit = SubmitField('Iniciar Sesión')

class UserForm(FlaskForm):
    username = StringField('Usuario', validators=[DataRequired(), Length(min=4, max=80)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    nombre_completo = StringField('Nombre Completo', validators=[DataRequired()])
    # NUEVO: rol administrativo
    role = SelectField('Rol', choices=[
        ('supervisor', 'Supervisor'), 
        ('admin', 'Administrador'),
        ('administrativo', 'Administrativo - Control Asistencia')
    ], validators=[DataRequired()])
    password = PasswordField('Contraseña', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Confirmar Contraseña', 
                                    validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Guardar')

class EmployeeForm(FlaskForm):
    cedula = StringField('Cédula', validators=[DataRequired()])
    nombre_completo = StringField('Nombre Completo', validators=[DataRequired()])
    ciudad = StringField('Ciudad', validators=[DataRequired()])
    # NUEVO: campo cargo
    cargo = SelectField('Cargo', choices=[
        ('', 'Sin cargo - Supervisado'),
        ('administrativo', 'Administrativo'),
        ('operativo', 'Operativo'),
        ('auxiliar', 'Auxiliar'),
        ('coordinador', 'Coordinador')
    ], validators=[Optional()])
    submit = SubmitField('Guardar')

class UploadShiftsForm(FlaskForm):
    file = FileField('Archivo Excel', validators=[DataRequired()])
    submit = SubmitField('Cargar Malla')

class AttendanceForm(FlaskForm):
    asistio = SelectField('Estado', choices=[
        ('true', 'Asistió'),
        ('false', 'No asistió')
    ], validators=[DataRequired()])
    
    hora_extra = BooleanField('¿Hora Extra?')
    hora_inicio_extra = TimeField('Hora Inicio Extra', validators=[Optional()])
    hora_fin_extra = TimeField('Hora Fin Extra', validators=[Optional()])
    novedad = TextAreaField('Novedades', validators=[Optional()])
    submit = SubmitField('Registrar Asistencia')

class ReportFilterForm(FlaskForm):
    fecha_inicio = DateField('Fecha Inicio', validators=[DataRequired()])
    fecha_fin = DateField('Fecha Fin', validators=[DataRequired()])
    ciudad = SelectField('Ciudad', choices=[], coerce=str)
    empleado = SelectField('Empleado', choices=[], coerce=int)
    submit = SubmitField('Generar Reporte')