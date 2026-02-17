from flask import Flask
from flask_login import LoginManager
from config import Config
import os
from datetime import datetime

from app.models import db, User

login_manager = LoginManager()

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    
    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Por favor inicie sesión para acceder.'
    login_manager.login_message_category = 'warning'
    
    # Agregar datetime.now() como variable global en templates
    @app.context_processor
    def inject_now():
        return {'now': datetime.now}
    
    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))
    
    from app.routes.auth import bp as auth_bp
    from app.routes.admin import bp as admin_bp
    from app.routes.supervisor import bp as supervisor_bp
    from app.routes.administrativo import bp as administrativo_bp
    
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(supervisor_bp, url_prefix='/supervisor')
    app.register_blueprint(administrativo_bp)
    
    with app.app_context():
        db.create_all()
        if not User.query.filter_by(username='admin').first():
            admin = User(
                username='admin',
                email='admin@empresa.com',
                role='admin',
                nombre_completo='Administrador Sistema'
            )
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
    
    return app