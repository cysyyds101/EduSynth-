from flask import Blueprint, request, jsonify, render_template, current_app
import os
from app.core.document_parser import save_uploaded_file, allowed_file
from app.services.content_generator import content_generator

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def index():
    return render_template('index.html')

@main_bp.route('/api/upload', methods=['POST'])
def upload_document():
    if 'file' not in request.files:
        return jsonify({"error": "没有文件被上传"}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "没有选择文件"}), 400

    try:
        upload_folder = current_app.config['UPLOAD_FOLDER']
        file_path = save_uploaded_file(file, upload_folder)

        result = content_generator.generate_full_content(file_path)

        try:
            os.remove(file_path)
        except:
            pass

        return jsonify({
            "success": True,
            "data": result
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

@main_bp.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({"status": "ok"})
