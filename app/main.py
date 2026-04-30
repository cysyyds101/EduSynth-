from flask import Flask, send_from_directory
from flask_cors import CORS
from app.routes.main import main_bp
from app.api.routes import api_bp
import os

def create_app():
    app = Flask(__name__, template_folder='../templates', static_folder='../static')
    CORS(
        app,
        resources={
            r"/api/*": {
                "origins": [
                    r"http://localhost(:\\d+)?",
                    r"http://127\\.0\\.0\\.1(:\\d+)?"
                ]
            }
        },
        allow_headers="*",
        methods=["GET", "POST", "OPTIONS"],
    )

    app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'uploads')
    app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024

    app.register_blueprint(main_bp)
    app.register_blueprint(api_bp)

    @app.route('/classroom')
    def classroom():
        from flask import render_template
        return render_template('classroom.html')

    @app.route('/static/<path:filename>')
    def serve_static(filename):
        return send_from_directory(app.static_folder, filename)

    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    return app

app = create_app()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True, use_reloader=False)
