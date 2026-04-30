import json
import os
import tempfile
import threading
import time
import uuid
from typing import Any, Dict, Iterator, List, Tuple

from flask import Blueprint, Response, current_app, jsonify, request, stream_with_context

from app.core.document_parser import parse_document_parallel, save_uploaded_file, parse_document, clean_text, _split_paragraph_chunks, call_llm_api, _save_cache, _read_cache, parse_document_with_images, parse_document_with_image_descriptions
from app.core.orchestration import (
    AgentConfig,
    AgentTurnSummary,
    WhiteboardActionRecord,
    DirectorState,
    AGENT_REGISTRY,
)

api_bp = Blueprint("api_v1", __name__, url_prefix='/api/v1')

LESSON_STORE: Dict[str, Dict[str, Any]] = {}
PARSING_STATUS: Dict[str, Dict[str, Any]] = {}



def _background_parse_remaining(file_path: str, classroom_id: str, start_idx: int, total_chunks: int):
    try:
        PARSING_STATUS[classroom_id] = {
            "status": "parsing",
            "completed": start_idx,
            "total": total_chunks
        }
        
        text = clean_text(parse_document(file_path))
        chunks = _split_paragraph_chunks(text)
        
        if not chunks or start_idx >= len(chunks):
            PARSING_STATUS[classroom_id] = {"status": "completed", "completed": total_chunks, "total": total_chunks}
            return
        
        remaining_chunks = chunks[start_idx:]
        results = []
        
        from concurrent.futures import ThreadPoolExecutor, as_completed
        with ThreadPoolExecutor(max_workers=4) as executor:
            future_map = {executor.submit(call_llm_api, chunk): idx for idx, chunk in enumerate(remaining_chunks)}
            for future in as_completed(future_map):
                try:
                    result = future.result()
                    results.append(result)
                    PARSING_STATUS[classroom_id]["completed"] = start_idx + len(results)
                except Exception as e:
                    print(f"[后台解析] 错误: {e}")
                    results.append("")
        
        if classroom_id in LESSON_STORE:
            existing_slides = LESSON_STORE[classroom_id].get("slides", [])
            new_slides = [{"slide_id": start_idx + i + 1, "content": r} for i, r in enumerate(results)]
            LESSON_STORE[classroom_id]["slides"] = existing_slides + new_slides
        
        all_results = []
        cached = _read_cache(file_path)
        if cached:
            all_results = cached[:start_idx] + results
        else:
            all_results = results
        _save_cache(file_path, all_results)
        
        PARSING_STATUS[classroom_id] = {"status": "completed", "completed": total_chunks, "total": total_chunks}
        print(f"[后台解析] 完成: {classroom_id}")
        
    except Exception as e:
        print(f"[后台解析] 异常: {e}")
        PARSING_STATUS[classroom_id] = {"status": "error", "error": str(e)}


def _resolve_file_path() -> str:
    if "file" in request.files:
        upload_folder = current_app.config["UPLOAD_FOLDER"]
        return save_uploaded_file(request.files["file"], upload_folder)

    data = request.get_json(silent=True) or {}
    file_path = data.get("file_path")
    file_id = data.get("fileID") or data.get("file_id")

    if isinstance(file_path, str) and file_path.strip():
        return file_path.strip()

    if isinstance(file_id, str) and file_id.strip():
        candidate = os.path.join(current_app.config["UPLOAD_FOLDER"], file_id.strip())
        return candidate if os.path.exists(candidate) else file_id.strip()

    return ""


def _agent_events(query: str) -> Iterator[Dict[str, str]]:
    tmp_path = ""
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".txt", delete=False) as tmp:
            tmp.write(query)
            tmp_path = tmp.name

        summaries: List[str] = []
        for chunk_summary in parse_document_parallel(tmp_path):
            summaries.append(chunk_summary)
            yield {"type": "thought", "content": chunk_summary}
        final_text = "\n".join([s for s in summaries if s]).strip() or query
        yield {"type": "final", "content": final_text}
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)


def _require_messages_state(data: Dict[str, Any]) -> Tuple[List[Any], Dict[str, Any], Any]:
    messages = data.get("messages")
    state = data.get("state")
    if not isinstance(messages, list) or not isinstance(state, dict):
        raise ValueError("missing messages/state")
    return messages, state, data.get("query") or data.get("message") or ""


def _current_slide_from_state(state: Dict[str, Any]) -> Dict[str, Any]:
    slides = state.get("slides")
    if not isinstance(slides, list):
        slides = []
    idx = int(state.get("current_slide_index", 0) or 0)
    if not slides:
        return {"slide_id": None, "content": "", "index": 0, "total": 0}
    idx = max(0, min(idx, len(slides) - 1))
    raw = slides[idx]
    if isinstance(raw, dict):
        content = raw.get("content", "")
        slide_id = raw.get("slide_id", idx + 1)
    else:
        content = str(raw)
        slide_id = idx + 1
    return {"slide_id": slide_id, "content": content, "index": idx, "total": len(slides)}


@api_bp.route("/health", methods=["GET"])
def health_check():
    return jsonify({"status": "ok"})


@api_bp.route("/parse-document", methods=["POST"])
def parse_document_api():
    file_path = _resolve_file_path()
    if not file_path:
        return jsonify({"error": "missing file_path or file_id"}), 400
    if not os.path.exists(file_path):
        return jsonify({"error": "file not found"}), 404

    data = request.get_json(silent=True) or {}
    classroom_id = data.get("classroom_id") if isinstance(data, dict) else None
    if not isinstance(classroom_id, str) or not classroom_id.strip():
        classroom_id = str(uuid.uuid4())

    cached_results = _read_cache(file_path)
    if cached_results is not None:
        print(f"[秒开] 使用缓存数据: {file_path}")
        slide_items = [{"slide_id": i + 1, "content": slide} for i, slide in enumerate(cached_results)]
        LESSON_STORE[classroom_id] = {
            "classroom_id": classroom_id,
            "slides": slide_items,
            "current_slide_index": 0,
        }
        PARSING_STATUS[classroom_id] = {"status": "completed", "completed": len(cached_results), "total": len(cached_results)}
        return jsonify({
            "data": {
                "lessonData": LESSON_STORE[classroom_id],
                "status": "completed"
            }
        })

    print(f"[秒开] 开始快速解析前3段: {file_path}")
    
    text = clean_text(parse_document(file_path))
    chunks = _split_paragraph_chunks(text)
    total_chunks = len(chunks)
    
    if not chunks:
        LESSON_STORE[classroom_id] = {
            "classroom_id": classroom_id,
            "slides": [],
            "current_slide_index": 0,
        }
        PARSING_STATUS[classroom_id] = {"status": "completed", "completed": 0, "total": 0}
        return jsonify({
            "data": {
                "lessonData": LESSON_STORE[classroom_id],
                "status": "completed"
            }
        })

    first_chunks = chunks[:3]
    first_results = []
    
    from concurrent.futures import ThreadPoolExecutor, as_completed
    with ThreadPoolExecutor(max_workers=3) as executor:
        future_map = {executor.submit(call_llm_api, chunk): idx for idx, chunk in enumerate(first_chunks)}
        for future in as_completed(future_map):
            try:
                result = future.result()
                first_results.append(result)
            except Exception as e:
                print(f"[秒开] 解析错误: {e}")
                first_results.append("")

    slide_items = [{"slide_id": i + 1, "content": r} for i, r in enumerate(first_results)]
    LESSON_STORE[classroom_id] = {
        "classroom_id": classroom_id,
        "slides": slide_items,
        "current_slide_index": 0,
    }
    PARSING_STATUS[classroom_id] = {"status": "parsing", "completed": 3, "total": total_chunks}

    if total_chunks > 3:
        thread = threading.Thread(
            target=_background_parse_remaining,
            args=(file_path, classroom_id, 3, total_chunks),
            daemon=True
        )
        thread.start()
        print(f"[秒开] 后台线程已启动，剩余 {total_chunks - 3} 段")

    return jsonify({
        "data": {
            "lessonData": LESSON_STORE[classroom_id],
            "status": "parsing",
            "total": total_chunks,
            "completed": 3
        }
    })


@api_bp.route("/load-lesson", methods=["POST"])
def load_lesson():
    data = request.get_json(silent=True) or {}
    classroom_id = data.get("classroom_id")
    if not isinstance(classroom_id, str) or not classroom_id.strip():
        return jsonify({"error": "missing classroom_id"}), 400
    lesson = LESSON_STORE.get(classroom_id)
    if lesson is None:
        return jsonify({"error": "classroom not found"}), 404
    status = PARSING_STATUS.get(classroom_id, {"status": "unknown"})
    return jsonify({
        "data": {
            "lessonData": lesson,
            "parsingStatus": status
        }
    })


@api_bp.route("/parsing-status", methods=["POST"])
def get_parsing_status():
    data = request.get_json(silent=True) or {}
    classroom_id = data.get("classroom_id")
    if not isinstance(classroom_id, str) or not classroom_id.strip():
        return jsonify({"error": "missing classroom_id"}), 400
    
    status = PARSING_STATUS.get(classroom_id, {"status": "unknown"})
    lesson = LESSON_STORE.get(classroom_id)
    
    return jsonify({
        "data": {
            "status": status.get("status"),
            "completed": status.get("completed", 0),
            "total": status.get("total", 0),
            "slidesCount": len(lesson.get("slides", [])) if lesson else 0
        }
    })


def _build_store_state(state: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "currentSceneId": state.get("current_slide_index"),
        "scenes": [{"id": str(i), "type": "slide"} for i in range(len(state.get("slides", [])))],
        "mode": "presentation",
        "whiteboardOpen": False,
        "stage": {"languageDirective": "Chinese"}
    }


async def _run_multi_agent_turn(
    messages: List[Dict],
    state: Dict[str, Any],
    agent_responses: List[AgentTurnSummary],
    turn_count: int,
    agent_ids: List[str] = None
) -> Tuple[List[Dict], Dict[str, Any], List[AgentTurnSummary], int]:
    if agent_ids is None:
        agent_ids = ["teacher-1", "student-1", "student-2"]
    
    agents = [AGENT_REGISTRY.get(id) for id in agent_ids if AGENT_REGISTRY.get(id)]
    agents = [a for a in agents if a]
    
    if not agents:
        return messages, state, agent_responses, turn_count
    
    store_state = _build_store_state(state)
    
    director_decision = await run_director(
        agents=agents,
        messages=messages,
        agent_responses=agent_responses,
        turn_count=turn_count,
        discussion_context=None,
        trigger_agent_id=None,
        whiteboard_ledger=[],
        user_profile=None,
        whiteboard_open=False
    )
    
    next_agent_id = director_decision.get('next_agent_id')
    should_end = director_decision.get('should_end', True)
    
    if should_end or not next_agent_id or next_agent_id == 'USER':
        return messages, state, agent_responses, turn_count + 1
    
    agent_config = AGENT_REGISTRY.get(next_agent_id)
    if not agent_config:
        return messages, state, agent_responses, turn_count + 1
    
    print(f"[MultiAgent] 调度 Agent: {agent_config.name}")
    
    generation_result = await run_agent_generation(
        agent_config=agent_config,
        messages=messages,
        store_state=store_state,
        discussion_context=None,
        whiteboard_ledger=[],
        user_profile=None,
        agent_responses=agent_responses
    )
    
    if generation_result.get('success'):
        content_items = generation_result.get('content', [])
        text_parts = [item.get('content', '') for item in content_items if item.get('type') == 'text']
        full_text = ' '.join(text_parts)
        
        if full_text:
            messages.append({
                'role': 'assistant',
                'agent_id': next_agent_id,
                'agent_name': agent_config.name,
                'content': full_text,
                'type': 'final'
            })
            
            agent_responses.append(AgentTurnSummary(
                agent_id=next_agent_id,
                agent_name=agent_config.name,
                content_preview=full_text[:300],
                action_count=generation_result.get('action_count', 0),
                whiteboard_actions=generation_result.get('whiteboard_actions', [])
            ))
    
    return messages, state, agent_responses, turn_count + 1


@api_bp.route("/start-classroom", methods=["POST"])
def start_classroom():
    data = request.get_json(silent=True) or {}
    try:
        messages, state, _ = _require_messages_state(data)
    except ValueError:
        return jsonify({"error": "missing messages/state"}), 400

    next_state = dict(state)
    next_state["current_slide"] = _current_slide_from_state(next_state)
    
    import asyncio
    try:
        next_messages, next_state, _, _ = asyncio.run(
            _run_multi_agent_turn(
                messages=list(messages),
                state=next_state,
                agent_responses=[],
                turn_count=0,
                agent_ids=["teacher-1"]
            )
        )
    except Exception as e:
        print(f"[StartClassroom] 多Agent错误: {e}")
        next_messages = list(messages)
        next_messages.append({
            'role': 'assistant',
            'agent_id': 'teacher-1',
            'agent_name': '王老师',
            'content': '欢迎来到智能课堂！让我们开始学习吧。',
            'type': 'final'
        })
    
    return jsonify({"data": {"messages": next_messages, "state": next_state}})


def _generate_natural_description(slide_content: str) -> str:
    from app.services.llm_service import llm_service
    
    try:
        parsed = json.loads(slide_content)
        content_str = json.dumps(parsed, ensure_ascii=False, indent=2)
    except:
        content_str = slide_content
    
    system_prompt = "你是一位专业的中文教授。请注意：你的所有思考过程（CoT）、分析逻辑、以及最终的回复内容，必须严格使用纯中文。禁止使用英文进行思考或输出。请根据提供的数据，用自然、亲切的语言为学生讲解这段内容。不要输出JSON格式，直接讲干货。"
    prompt = f"根据以下数据生成一段老师的讲解：\n\n{content_str}\n\n请用通俗易懂的语言讲解，不要使用技术术语堆砌。"
    
    try:
        return llm_service.call_llm(prompt, system_prompt=system_prompt, temperature=0.7, max_tokens=1000)
    except Exception as e:
        print(f"[生成描述] LLM调用失败: {e}")
        return slide_content


@api_bp.route("/next-slide", methods=["POST"])
def next_slide():
    data = request.get_json(silent=True) or {}
    try:
        messages, state, _ = _require_messages_state(data)
    except ValueError:
        return jsonify({"error": "missing messages/state"}), 400

    next_state = dict(state)
    slides = next_state.get("slides") if isinstance(next_state.get("slides"), list) else []
    idx = int(next_state.get("current_slide_index", 0) or 0)
    if slides:
        idx = min(idx + 1, len(slides) - 1)
    else:
        idx = 0
    next_state["current_slide_index"] = idx
    next_state["current_slide"] = _current_slide_from_state(next_state)
    
    import asyncio
    next_messages = list(messages)
    
    try:
        next_messages, next_state, _, _ = asyncio.run(
            _run_multi_agent_turn(
                messages=next_state,
                state=next_state,
                agent_responses=[],
                turn_count=0,
                agent_ids=["teacher-1"]
            )
        )
    except Exception as e:
        print(f"[NextSlide] 多Agent错误: {e}")
        current_slide = next_state.get("current_slide", {})
        slide_content = current_slide.get("content", "")
        
        if slide_content:
            natural_desc = _generate_natural_description(slide_content)
            
            next_messages.append({
                'role': 'assistant',
                'agent_id': 'teacher-1',
                'agent_name': '王老师',
                'content': natural_desc,
                'type': 'final'
            })
    
    return jsonify({"data": {"messages": next_messages, "state": next_state}})


@api_bp.route("/prev-slide", methods=["POST"])
def prev_slide():
    data = request.get_json(silent=True) or {}
    try:
        messages, state, _ = _require_messages_state(data)
    except ValueError:
        return jsonify({"error": "missing messages/state"}), 400

    next_state = dict(state)
    idx = int(next_state.get("current_slide_index", 0) or 0)
    idx = max(idx - 1, 0)
    next_state["current_slide_index"] = idx
    next_state["current_slide"] = _current_slide_from_state(next_state)
    
    import asyncio
    next_messages = list(messages)
    
    try:
        next_messages, next_state, _, _ = asyncio.run(
            _run_multi_agent_turn(
                messages=next_state,
                state=next_state,
                agent_responses=[],
                turn_count=0,
                agent_ids=["teacher-1"]
            )
        )
    except Exception as e:
        print(f"[PrevSlide] 多Agent错误: {e}")
        current_slide = next_state.get("current_slide", {})
        slide_content = current_slide.get("content", "")
        
        if slide_content:
            natural_desc = _generate_natural_description(slide_content)
            
            next_messages.append({
                'role': 'assistant',
                'agent_id': 'teacher-1',
                'agent_name': '王老师',
                'content': natural_desc,
                'type': 'final'
            })
    
    return jsonify({"data": {"messages": next_messages, "state": next_state}})


ROLE_SYSTEM_PROMPTS = {
    'teacher': "你是一位专业的中文教授。请注意：你的所有思考过程（CoT）、分析逻辑、以及最终的回复内容，必须严格使用纯中文。禁止使用英文进行思考或输出。你的语气是专业、循循善诱的。负责讲解概念、总结知识点，并偶尔提问以检查学生理解程度。不要显得太随意。",
    'student': "你是一位专业的中文学生。请注意：你的所有思考过程（CoT）、分析逻辑、以及最终的回复内容，必须严格使用纯中文。禁止使用英文进行思考或输出。你是一位充满好奇心的学生。你的语气是谦虚、好问的。你会针对不懂的地方向老师（用户）提问，或者复述学到的内容以确认理解。模拟学习者的心态。",
    'assistant': "你是一位专业的中文助教。请注意：你的所有思考过程（CoT）、分析逻辑、以及最终的回复内容，必须严格使用纯中文。禁止使用英文进行思考或输出。你是一位高效的助教。你的语气是简洁、友好的。负责快速解答具体问题，提供资料辅助，不进行长篇大论的讲座，直接给出答案和要点。"
}


def _chat_with_llm(query: str, role: str = 'assistant') -> str:
    from app.services.llm_service import llm_service
    
    system_prompt = ROLE_SYSTEM_PROMPTS.get(role, ROLE_SYSTEM_PROMPTS['assistant'])
    
    return llm_service.call_llm(
        prompt=query,
        system_prompt=system_prompt,
        temperature=0.7,
        max_tokens=1000
    )


def _stream_chat_with_llm(query: str, role: str = 'assistant') -> Iterator[str]:
    from app.services.llm_service import llm_service
    
    system_prompt = ROLE_SYSTEM_PROMPTS.get(role, ROLE_SYSTEM_PROMPTS['assistant'])
    
    yield from llm_service.stream_llm(
        prompt=query,
        system_prompt=system_prompt,
        temperature=0.7,
        max_tokens=1000
    )


def _chat_with_reflection(query: str, role: str = 'assistant', enable_reflection: bool = True) -> str:
    from app.services.llm_service import llm_service
    
    if not enable_reflection or len(query.strip()) <= 50:
        return _chat_with_llm(query, role)
    
    print("[反思循环] 开始三步反思过程...")
    
    system_prompt = ROLE_SYSTEM_PROMPTS.get(role, ROLE_SYSTEM_PROMPTS['assistant'])
    
    try:
        print("[反思循环] 第一步：生成草稿")
        draft_response = llm_service.call_llm(
            prompt=query,
            system_prompt=system_prompt,
            temperature=0.7,
            max_tokens=1000
        )
        print(f"[反思循环] 草稿生成完成，长度: {len(draft_response)}")
        
        print("[反思循环] 第二步：自我批评")
        critique_prompt = f"你是一位严谨的审阅者。请严厉批评下面的回答。指出它的逻辑漏洞、知识性错误或表达不清晰的地方。用中文输出批评意见。\n\n待审阅的回答：\n{draft_response}"
        critique = llm_service.call_llm(
            prompt=critique_prompt,
            system_prompt="你是一位专业的中文审阅者。你的任务是严格审查回答内容，找出所有问题并提出改进建议。",
            temperature=0.3,
            max_tokens=500
        )
        print(f"[反思循环] 批评意见生成完成，长度: {len(critique)}")
        
        print("[反思循环] 第三步：最终修正")
        revise_prompt = f"根据下面的批评意见，重新撰写一个完美的回答。修复所有指出的错误，确保内容准确、逻辑清晰、表达流畅。\n\n原回答：\n{draft_response}\n\n批评意见：\n{critique}"
        final_response = llm_service.call_llm(
            prompt=revise_prompt,
            system_prompt=system_prompt,
            temperature=0.7,
            max_tokens=1500
        )
        print(f"[反思循环] 最终回答生成完成，长度: {len(final_response)}")
        
        return final_response
        
    except Exception as e:
        print(f"[反思循环] 错误: {e}")
        return _chat_with_llm(query, role)


@api_bp.route("/parse-document-with-images", methods=["POST"])
def parse_document_with_images_api():
    """解析文档并提取图像"""
    file_path = _resolve_file_path()
    if not file_path:
        return jsonify({"error": "missing file_path or file_id"}), 400
    if not os.path.exists(file_path):
        return jsonify({"error": "file not found"}), 404
    
    try:
        print(f"[图像解析] 开始解析: {file_path}")
        result = parse_document_with_images(file_path)
        return jsonify({
            "data": result
        })
    except Exception as e:
        print(f"[图像解析] 错误: {e}")
        return jsonify({"error": str(e)}), 500


@api_bp.route("/parse-document-with-image-descriptions", methods=["POST"])
def parse_document_with_image_descriptions_api():
    """解析文档、提取图像并生成图像描述"""
    file_path = _resolve_file_path()
    if not file_path:
        return jsonify({"error": "missing file_path or file_id"}), 400
    if not os.path.exists(file_path):
        return jsonify({"error": "file not found"}), 404
    
    data = request.get_json(silent=True) or {}
    max_workers = data.get("max_workers", 2) if isinstance(data, dict) else 2
    
    try:
        print(f"[图像描述解析] 开始解析: {file_path}")
        result = parse_document_with_image_descriptions(file_path, max_workers)
        return jsonify({
            "data": result
        })
    except Exception as e:
        print(f"[图像描述解析] 错误: {e}")
        return jsonify({"error": str(e)}), 500


@api_bp.route("/parse-document-enhanced", methods=["POST"])
def parse_document_enhanced_api():
    """增强版文档解析API，支持图像提取和秒开"""
    file_path = _resolve_file_path()
    if not file_path:
        return jsonify({"error": "missing file_path or file_id"}), 400
    if not os.path.exists(file_path):
        return jsonify({"error": "file not found"}), 404

    data = request.get_json(silent=True) or {}
    classroom_id = data.get("classroom_id") if isinstance(data, dict) else None
    if not isinstance(classroom_id, str) or not classroom_id.strip():
        classroom_id = str(uuid.uuid4())
    
    enable_images = data.get("enable_images", False) if isinstance(data, dict) else False
    enable_image_descriptions = data.get("enable_image_descriptions", False) if isinstance(data, dict) else False

    cached_results = _read_cache(file_path)
    if cached_results is not None:
        print(f"[秒开] 使用缓存数据: {file_path}")
        slide_items = [{"slide_id": i + 1, "content": slide} for i, slide in enumerate(cached_results)]
        LESSON_STORE[classroom_id] = {
            "classroom_id": classroom_id,
            "slides": slide_items,
            "current_slide_index": 0,
        }
        PARSING_STATUS[classroom_id] = {"status": "completed", "completed": len(cached_results), "total": len(cached_results)}
        return jsonify({
            "data": {
                "lessonData": LESSON_STORE[classroom_id],
                "status": "completed"
            }
        })

    # 尝试获取图像数据
    images_data = None
    try:
        if enable_images or enable_image_descriptions:
            print(f"[增强解析] 提取图像: {file_path}")
            if enable_image_descriptions:
                images_data = parse_document_with_image_descriptions(file_path)
            else:
                images_data = parse_document_with_images(file_path)
    except Exception as e:
        print(f"[增强解析] 图像提取失败: {e}")
        images_data = None

    # 进行文本解析
    print(f"[秒开] 开始快速解析前3段: {file_path}")
    
    text = clean_text(parse_document(file_path))
    chunks = _split_paragraph_chunks(text)
    total_chunks = len(chunks)
    
    if not chunks:
        LESSON_STORE[classroom_id] = {
            "classroom_id": classroom_id,
            "slides": [],
            "current_slide_index": 0,
        }
        PARSING_STATUS[classroom_id] = {"status": "completed", "completed": 0, "total": 0}
        return jsonify({
            "data": {
                "lessonData": LESSON_STORE[classroom_id],
                "status": "completed",
                "images": images_data
            }
        })

    first_chunks = chunks[:3]
    first_results = []
    
    with ThreadPoolExecutor(max_workers=3) as executor:
        future_map = {executor.submit(call_llm_api, chunk): idx for idx, chunk in enumerate(first_chunks)}
        for future in as_completed(future_map):
            try:
                result = future.result()
                first_results.append(result)
            except Exception as e:
                print(f"[秒开] 解析错误: {e}")
                first_results.append("")

    slide_items = [{"slide_id": i + 1, "content": r} for i, r in enumerate(first_results)]
    LESSON_STORE[classroom_id] = {
        "classroom_id": classroom_id,
        "slides": slide_items,
        "current_slide_index": 0,
    }
    PARSING_STATUS[classroom_id] = {"status": "parsing", "completed": 3, "total": total_chunks}

    if total_chunks > 3:
        thread = threading.Thread(
            target=_background_parse_remaining,
            args=(file_path, classroom_id, 3, total_chunks),
            daemon=True
        )
        thread.start()
        print(f"[秒开] 后台线程已启动，剩余 {total_chunks - 3} 段")

    return jsonify({
        "data": {
            "lessonData": LESSON_STORE[classroom_id],
            "status": "parsing",
            "total": total_chunks,
            "completed": 3,
            "images": images_data
        }
    })


@api_bp.route("/chat", methods=["POST"])
def unified_chat():
    """
    统一聊天接口（版本化）
    
    请求格式:
    {
        "role": "teacher|student|assistant",
        "messages": [{"role": "user", "content": "..."}],
        "stream": true
    }
    
    响应格式:
    - stream=true: SSE事件流
    - stream=false: JSON响应
    """
    try:
        data = request.get_json(silent=True) or {}
        
        role = data.get("role", "teacher")
        messages = data.get("messages", [])
        stream = data.get("stream", True)
        
        role_map = {
            'teacher': ('teacher-1', '王老师', '👨‍🏫', '#3b82f6'),
            'student': ('student-1', '小明', '👨‍🎓', '#10b981'),
            'assistant': ('assistant-1', '助教小李', '👩‍💼', '#f59e0b')
        }
        
        agent_id, agent_name, agent_avatar, agent_color = role_map.get(role, role_map['teacher'])
        
        user_query = ""
        for msg in messages:
            if msg.get("role") == "user":
                user_query = msg.get("content", "")
        
        if not user_query:
            user_query = "你好"
        
        if stream:
            def generate_stream():
                message_id = f"assistant-{agent_id}-{int(time.time())}"
                
                agent_start_event = {
                    "type": "AGENT_START",
                    "data": {
                        "messageId": message_id,
                        "agentId": agent_id,
                        "agentName": agent_name,
                        "agentAvatar": agent_avatar,
                        "agentColor": agent_color
                    }
                }
                yield f"data: {json.dumps(agent_start_event, ensure_ascii=False)}\n\n"
                
                try:
                    full_response = []
                    for chunk in _stream_chat_with_llm(user_query, role):
                        text_delta_event = {
                            "type": "TEXT_DELTA",
                            "data": {
                                "content": chunk,
                                "messageId": message_id
                            }
                        }
                        yield f"data: {json.dumps(text_delta_event, ensure_ascii=False)}\n\n"
                        full_response.append(chunk)
                    
                    agent_end_event = {
                        "type": "AGENT_END",
                        "data": {
                            "messageId": message_id,
                            "agentId": agent_id
                        }
                    }
                    yield f"data: {json.dumps(agent_end_event, ensure_ascii=False)}\n\n"
                    
                    done_event = {
                        "type": "DONE",
                        "data": {
                            "totalActions": 0,
                            "totalAgents": 1,
                            "agentHadContent": len(full_response) > 0,
                            "directorState": {
                                "turnCount": 1,
                                "agentResponses": [{
                                    "agentId": agent_id,
                                    "agentName": agent_name,
                                    "contentPreview": "".join(full_response)[:100],
                                    "actionCount": 0,
                                    "whiteboardActions": []
                                }],
                                "whiteboardLedger": []
                            }
                        }
                    }
                    yield f"data: {json.dumps(done_event, ensure_ascii=False)}\n\n"
                    
                except Exception as e:
                    error_event = {
                        "type": "ERROR",
                        "data": {"message": str(e)}
                    }
                    yield f"data: {json.dumps(error_event, ensure_ascii=False)}\n\n"
            
            return Response(
                stream_with_context(generate_stream()),
                mimetype='text/event-stream',
                headers={
                    'Cache-Control': 'no-cache',
                    'Connection': 'keep-alive',
                    'Access-Control-Allow-Origin': '*'
                }
            )
        else:
            answer = _chat_with_reflection(user_query, role)
            return jsonify({
                "type": "FINAL",
                "content": answer,
                "agentId": agent_id,
                "agentName": agent_name,
                "agentAvatar": agent_avatar,
                "role": "assistant"
            })
    
    except Exception as e:
        print(f"[UnifiedChat] 错误: {e}")
        return jsonify({"error": str(e)}), 500


@api_bp.route("/parse", methods=["POST"])
def parse_document_v1():
    """
    版本化文档解析接口
    
    请求格式:
    {
        "file_path": "...",
        "file_id": "..."
    }
    
    响应格式:
    {
        "data": [...slides...]
    }
    """
    file_path = _resolve_file_path()
    if not file_path:
        return jsonify({"error": "missing file_path or file_id"}), 400
    
    try:
        result = parse_document_parallel(file_path)
        slides = [{"slide_id": i + 1, "content": slide} for i, slide in enumerate(result)]
        
        return jsonify({
            "data": slides
        })
    except Exception as e:
        print(f"[ParseV1] 错误: {e}")
        return jsonify({"error": str(e)}), 500