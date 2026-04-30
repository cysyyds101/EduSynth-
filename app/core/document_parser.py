import os
import re
import json
import time
import hashlib
import base64
import io
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Iterator, List, Set, Optional, Dict, Any

from PyPDF2 import PdfReader
from docx import Document
from werkzeug.utils import secure_filename

try:
    import fitz
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False

try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

from app.services.llm_service import llm_service

CACHE_EXPIRE_SECONDS = 24 * 60 * 60  # 24小时


def allowed_file(filename: str, allowed_extensions: Set[str]) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in allowed_extensions


def extract_text_from_pdf(pdf_path: str) -> str:
    text = ""
    reader = PdfReader(pdf_path)
    for page in reader.pages:
        text += page.extract_text() or ""
    return text


def extract_images_from_pdf(pdf_path: str) -> List[Dict[str, Any]]:
    images: List[Dict[str, Any]] = []
    
    if not PYMUPDF_AVAILABLE:
        print("[图像提取] 警告: pymupdf 未安装，无法提取图像")
        return images
    
    try:
        doc = fitz.open(pdf_path)
        for page_num, page in enumerate(doc):
            image_list = page.get_images(full=True)
            for img_index, img in enumerate(image_list):
                try:
                    xref = img[0]
                    base_image = doc.extract_image(xref)
                    image_bytes = base_image["image"]
                    image_ext = base_image["ext"]
                    
                    if PIL_AVAILABLE:
                        img_buffer = io.BytesIO(image_bytes)
                        pil_image = Image.open(img_buffer)
                        width, height = pil_image.size
                    else:
                        width = base_image.get("width", 0)
                        height = base_image.get("height", 0)
                    
                    image_id = f"img_{page_num + 1}_{img_index + 1}"
                    base64_image = f"data:image/{image_ext};base64,{base64.b64encode(image_bytes).decode('utf-8')}"
                    
                    images.append({
                        "id": image_id,
                        "src": base64_image,
                        "page_number": page_num + 1,
                        "width": width,
                        "height": height,
                        "format": image_ext
                    })
                except Exception as e:
                    print(f"[图像提取] 页面 {page_num + 1} 图像 {img_index + 1} 提取失败: {e}")
        
        doc.close()
        print(f"[图像提取] 成功提取 {len(images)} 张图像")
    except Exception as e:
        print(f"[图像提取] PDF 打开失败: {e}")
    
    return images


def extract_text_and_images_from_pdf(pdf_path: str) -> tuple:
    text = extract_text_from_pdf(pdf_path)
    images = extract_images_from_pdf(pdf_path)
    return text, images


def extract_text_from_docx(docx_path: str) -> str:
    text = ""
    doc = Document(docx_path)
    for paragraph in doc.paragraphs:
        text += paragraph.text + "\n"
    return text


def extract_text_from_txt(txt_path: str) -> str:
    try:
        with open(txt_path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception:
        with open(txt_path, "r", encoding="gbk") as f:
            return f.read()


def parse_document(file_path: str) -> str:
    if "." not in file_path:
        raise Exception("invalid file path")
    ext = file_path.rsplit(".", 1)[1].lower()
    if ext == "pdf":
        return extract_text_from_pdf(file_path)
    if ext == "docx":
        return extract_text_from_docx(file_path)
    if ext == "txt":
        return extract_text_from_txt(file_path)
    raise Exception(f"unsupported file format: {ext}")


def clean_text(text: str) -> str:
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f-\x9f]", "", text)
    return text.strip()


def _get_cache_path(file_path: str) -> str:
    dir_path = os.path.dirname(file_path)
    filename = os.path.basename(file_path)
    cache_filename = f"{filename}_parsed_cache.json"
    return os.path.join(dir_path, cache_filename)


def _get_file_hash(file_path: str) -> str:
    hasher = hashlib.md5()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _read_cache(file_path: str) -> Optional[List[str]]:
    cache_path = _get_cache_path(file_path)
    if not os.path.exists(cache_path):
        return None
    
    try:
        with open(cache_path, "r", encoding="utf-8") as f:
            cache_data = json.load(f)
        
        if cache_data.get("file_hash") != _get_file_hash(file_path):
            return None
        
        cache_time = cache_data.get("timestamp", 0)
        if time.time() - cache_time > CACHE_EXPIRE_SECONDS:
            return None
        
        return cache_data.get("results", [])
    except Exception:
        return None


def _save_cache(file_path: str, results: List[str]) -> None:
    cache_path = _get_cache_path(file_path)
    cache_data = {
        "file_hash": _get_file_hash(file_path),
        "timestamp": time.time(),
        "results": results
    }
    try:
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(cache_data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _delete_cache(file_path: str) -> None:
    cache_path = _get_cache_path(file_path)
    if os.path.exists(cache_path):
        try:
            os.remove(cache_path)
        except Exception:
            pass


def save_uploaded_file(file, upload_folder: str) -> str:
    if not file or not allowed_file(file.filename, {"pdf", "docx", "txt"}):
        raise Exception("invalid file type")
    original_ext = file.filename.rsplit(".", 1)[1].lower() if "." in file.filename else ""
    filename = secure_filename(file.filename)
    if original_ext and not filename.endswith("." + original_ext):
        stem = filename.rsplit(".", 1)[0] if "." in filename else filename
        filename = f"{stem}.{original_ext}"
    os.makedirs(upload_folder, exist_ok=True)
    file_path = os.path.join(upload_folder, filename)
    
    _delete_cache(file_path)
    
    file.save(file_path)
    return file_path


def call_llm_api(chunk: str) -> str:
    if not chunk or not chunk.strip():
        print("[LLM调用] 警告：chunk为空，跳过调用")
        return ""
    
    system_prompt = "你是一位专业的中文助教。请注意：你的所有思考过程（CoT）、分析逻辑、以及最终的回复内容，必须严格使用纯中文。禁止使用英文进行思考或输出。请根据提供的文档内容，用通俗易懂的语言为学生讲解这段内容。不要输出 JSON，也不要提'实体'或'摘要'，直接讲干货。"
    prompt = f"请讲解以下内容：\n\n{chunk}"
    print(f"[LLM调用] prompt长度: {len(prompt)}")
    return llm_service.call_llm(prompt, system_prompt=system_prompt, temperature=0.7, max_tokens=1000)


def _split_paragraph_chunks(text: str) -> List[str]:
    normalized = text.replace("\r\n", "\n").strip()
    return [p.strip() for p in normalized.split("\n\n") if p.strip()]


def _describe_image_with_llm(image_data: Dict[str, Any]) -> str:
    if not image_data or not image_data.get("src"):
        return ""
    
    try:
        system_prompt = "你是一位专业的图像分析师。请用简洁的中文描述这张图像的内容，包括其中的文字、图表、数据等信息。如果图像是模糊或无法辨认，请说明。"
        prompt = f"请描述这张图像（位于PDF第{image_data.get('page_number', '?')}页）：\n\n图片尺寸: {image_data.get('width', '?')}x{image_data.get('height', '?')}\n格式: {image_data.get('format', 'unknown')}"
        print(f"[图像描述] 开始分析图像 {image_data.get('id', '?')}")
        
        description = llm_service.call_llm(
            prompt, 
            system_prompt=system_prompt, 
            temperature=0.3, 
            max_tokens=500,
            image_base64=image_data.get("src")
        )
        return description
    except Exception as e:
        print(f"[图像描述] 图像 {image_data.get('id', '?')} 描述失败: {e}")
        return ""


def parse_document_parallel(file_path: str) -> Iterator[str]:
    cached_results = _read_cache(file_path)
    if cached_results is not None:
        print(f"[缓存] 使用缓存数据: {file_path}")
        for result in cached_results:
            yield result
        return
    
    print(f"[缓存] 未找到缓存，开始解析: {file_path}")
    
    text = clean_text(parse_document(file_path))
    chunks = _split_paragraph_chunks(text)
    if not chunks:
        return
    
    results: List[str] = []
    with ThreadPoolExecutor(max_workers=4) as executor:
        future_map = {executor.submit(call_llm_api, chunk): idx for idx, chunk in enumerate(chunks)}
        for future in as_completed(future_map):
            result = future.result()
            results.append(result)
            yield result
    
    _save_cache(file_path, results)
    print(f"[缓存] 已保存缓存: {file_path}")


def parse_document_with_images(file_path: str) -> Dict[str, Any]:
    print(f"[图像解析] 开始解析文件: {file_path}")
    
    ext = file_path.rsplit(".", 1)[1].lower() if "." in file_path else ""
    
    if ext == "pdf":
        text, images = extract_text_and_images_from_pdf(file_path)
        return {
            "text": text,
            "images": images,
            "metadata": {
                "page_count": len(images) // 10 if images else 0,
                "image_count": len(images),
                "parser": "pymupdf+llm"
            }
        }
    else:
        text = clean_text(parse_document(file_path))
        return {
            "text": text,
            "images": [],
            "metadata": {
                "page_count": 0,
                "image_count": 0,
                "parser": "text_only"
            }
        }


def parse_document_with_image_descriptions(file_path: str, max_image_workers: int = 2) -> Dict[str, Any]:
    result = parse_document_with_images(file_path)
    
    if result["images"]:
        print(f"[图像描述] 开始为 {len(result['images'])} 张图像生成描述...")
        
        descriptions: List[str] = []
        with ThreadPoolExecutor(max_workers=max_image_workers) as executor:
            future_map = {executor.submit(_describe_image_with_llm, img): idx for idx, img in enumerate(result["images"])}
            for future in as_completed(future_map):
                desc = future.result()
                descriptions.append(desc)
        
        for i, desc in enumerate(descriptions):
            if i < len(result["images"]):
                result["images"][i]["description"] = desc
    
    return result

