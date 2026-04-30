import os

class Config:
    LLM_API_URL = "http://10.1.88.112:8000/v1"
    LLM_API_KEY = "123456"
    LLM_MODEL = "Qwen3.6-35B-A3B-AWQ"
    UPLOAD_FOLDER = "uploads"
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024
    ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}

config = Config()
