import os
from app import create_app
from app.models import db, User, Employee, Shift, Attendance

# Crear la aplicación
app = create_app()

# Configuración de producción
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'clave-secreta-cambiar-en-produccion')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///employee_system.db')

# Crear tablas y usuario admin al iniciar
with app.app_context():
    db.create_all()
    # Crear usuario admin si no existe
    if not User.query.filter_by(username='admin').first():
        from werkzeug.security import generate_password_hash
        admin = User(
            username='admin',
            email='admin@empresa.com',
            role='admin',
            nombre_completo='Administrador Sistema'
        )
        admin.password_hash = generate_password_hash('admin123')
        db.session.add(admin)
        db.session.commit()
        print("Usuario admin creado: admin / admin123")

@app.shell_context_processor
def make_shell_context():
    return {
        'db': db,
        'User': User,
        'Employee': Employee,
        'Shift': Shift,
        'Attendance': Attendance
    }

if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))