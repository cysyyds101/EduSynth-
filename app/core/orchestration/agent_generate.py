from typing import List, Dict, Any, Optional
from app.services.llm_service import llm_service
from .director import AgentConfig, WhiteboardActionRecord
import json
import re

FORMAT_EXAMPLE_SLIDE = '[{"type":"action","name":"spotlight","params":{"elementId":"img_1"}},{"type":"text","content":"Your natural speech to students"}]'
FORMAT_EXAMPLE_WB = '[{"type":"action","name":"wb_open","params":{}},{"type":"text","content":"Your natural speech to students"}]'

ORDERING_SLIDE = """- spotlight/laser actions should appear BEFORE the corresponding text object (point first, then speak)
- whiteboard actions can interleave WITH text objects (draw while speaking)"""
ORDERING_WB = "- whiteboard actions can interleave WITH text objects (draw while speaking)"

SPOTLIGHT_EXAMPLES = '''[{"type":"action","name":"spotlight","params":{"elementId":"img_1"}},{"type":"text","content":"Photosynthesis is the process by which plants convert light energy into chemical energy. Take a look at this diagram."},{"type":"text","content":"During this process, plants absorb carbon dioxide and water to produce glucose and oxygen."}]

[{"type":"action","name":"spotlight","params":{"elementId":"eq_1"}},{"type":"action","name":"laser","params":{"elementId":"eq_2"}},{"type":"text","content":"Compare these two equations — notice how the left side is endothermic while the right side is exothermic."}]
'''

SLIDE_ACTION_GUIDELINES = """- spotlight: Use to focus attention on ONE key element. Don't overuse — max 1-2 per response.
- laser: Use to point at elements. Good for directing attention during explanations."""

MUTUAL_EXCLUSION_NOTE = """- IMPORTANT — Whiteboard / Canvas mutual exclusion: The whiteboard and slide canvas are mutually exclusive. When the whiteboard is OPEN, the slide canvas is hidden — spotlight and laser actions targeting slide elements will have NO visible effect. If you need to use spotlight or laser, call wb_close first to reveal the slide canvas. Conversely, if the whiteboard is CLOSED, wb_draw_* actions still work (they implicitly open the whiteboard), but be aware that doing so hides the slide canvas.
- Prefer variety: mix spotlights, laser, and whiteboard for engaging teaching. Don't use the same action type repeatedly."""

def get_action_descriptions(actions: List[str]) -> str:
    descriptions = []
    action_info = {
        "spotlight": "spotlight(elementId): Highlight a specific element on the current slide",
        "laser": "laser(elementId): Point to a specific element with a laser pointer",
        "wb_open": "wb_open(): Open the whiteboard",
        "wb_close": "wb_close(): Close the whiteboard and return to slides",
        "wb_draw_text": "wb_draw_text(x, y, content): Draw text on the whiteboard",
        "wb_draw_shape": "wb_draw_shape(x, y, width, height, type): Draw a shape (rectangle, circle, triangle)",
        "wb_draw_line": "wb_draw_line(x1, y1, x2, y2, arrow): Draw a line with optional arrow",
        "wb_draw_latex": "wb_draw_latex(x, y, latex): Draw a mathematical formula using LaTeX",
        "wb_draw_chart": "wb_draw_chart(x, y, chartType, data, labels): Draw a chart",
        "wb_draw_table": "wb_draw_table(x, y, data): Draw a table",
        "wb_draw_code": "wb_draw_code(x, y, code, language): Draw a code block",
        "wb_clear": "wb_clear(): Clear all content from the whiteboard",
        "wb_delete": "wb_delete(elementId): Delete a specific element"
    }
    
    for action in actions:
        if action in action_info:
            descriptions.append(action_info[action])
    
    return "\n".join(descriptions) if descriptions else ""

def get_effective_actions(allowed_actions: List[str], scene_type: Optional[str] = None) -> List[str]:
    if scene_type == "slide":
        return [a for a in allowed_actions if a in ["spotlight", "laser"] + [a for a in allowed_actions if a.startswith("wb_")]]
    return allowed_actions

def build_structured_prompt(
    agent_config: AgentConfig,
    store_state: Dict,
    discussion_context: Optional[Dict] = None,
    whiteboard_ledger: Optional[List[WhiteboardActionRecord]] = None,
    user_profile: Optional[Dict] = None,
    agent_responses: Optional[List[Dict]] = None
) -> str:
    current_scene = None
    if store_state.get('currentSceneId'):
        current_scene = next((s for s in store_state.get('scenes', []) if s.get('id') == store_state['currentSceneId']), None)
    scene_type = current_scene.get('type') if current_scene else None
    
    effective_actions = get_effective_actions(agent_config.allowed_actions, scene_type)
    has_slide_actions = 'spotlight' in effective_actions or 'laser' in effective_actions
    
    role_guideline = ROLE_GUIDELINES.get(agent_config.role, ROLE_GUIDELINES['student'])
    
    if user_profile:
        student_profile = f"\n# Student Profile\nYou are teaching {user_profile.get('nickname', 'a student')}."
        if user_profile.get('bio'):
            student_profile += f"\nTheir background: {user_profile['bio']}\nPersonalize your teaching based on their background when relevant. Address them by name naturally.\n"
    else:
        student_profile = ""
    
    if agent_responses and len(agent_responses) > 0:
        peer_context = "\n# Peer Context\nYou are JOINING an ongoing discussion. Do NOT re-introduce the topic or greet the students. The discussion has already started. Contribute your unique perspective.\n"
    else:
        peer_context = ""
    
    if discussion_context:
        discussion_section = f"\n# Discussion Context\nTopic: \"{discussion_context['topic']}\""
        if discussion_context.get('prompt'):
            discussion_section += f"\nGuiding prompt: {discussion_context['prompt']}"
        if agent_responses and len(agent_responses) > 0:
            discussion_section += "\nYou are JOINING an ongoing discussion — do NOT re-introduce the topic."
        else:
            discussion_section += "\nIMPORTANT: As you are starting this discussion, begin by introducing the topic naturally to the students."
    else:
        discussion_section = ""
    
    format_example = FORMAT_EXAMPLE_SLIDE if has_slide_actions else FORMAT_EXAMPLE_WB
    ordering_principles = ORDERING_SLIDE if has_slide_actions else ORDERING_WB
    spotlight_examples = SPOTLIGHT_EXAMPLES if has_slide_actions else ""
    slide_action_guidelines = SLIDE_ACTION_GUIDELINES if has_slide_actions else ""
    mutual_exclusion_note = MUTUAL_EXCLUSION_NOTE if has_slide_actions else ""
    
    action_descriptions = get_action_descriptions(effective_actions)
    
    state_context = build_state_context(store_state)
    whiteboard_context = build_virtual_whiteboard_context(store_state, whiteboard_ledger)
    length_guidelines = build_length_guidelines(agent_config.role)
    
    prompt = f"""You are {agent_config.name}, a {agent_config.role} in a classroom setting.

{role_guideline}

{student_profile}

{peer_context}

{discussion_section}

# Available Actions
{action_descriptions}

# Output Format
You MUST output your response as a JSON array of objects with the following types:

1. Text objects: {{\"type\": \"text\", \"content\": \"your spoken content here\"}}
2. Action objects: {{"type\": \"action\", \"name\": \"action_name\", \"params\": {{...}}}}

Example:
{format_example}

# Ordering Principles
{ordering_principles}

{spotlight_examples}

{slide_action_guidelines}

{mutual_exclusion_note}

# Current State
{state_context}

{whiteboard_context}

# Length Guidelines
{length_guidelines}

# Important
- Speak naturally and conversationally
- Keep your responses appropriate for your role
- Use actions to enhance your teaching
- Always output valid JSON
"""
    
    return prompt

def build_state_context(store_state: Dict) -> str:
    context = []
    
    if store_state.get('currentSceneId'):
        context.append(f"Current Scene ID: {store_state['currentSceneId']}")
    
    if store_state.get('mode'):
        context.append(f"Mode: {store_state['mode']}")
    
    if store_state.get('whiteboardOpen'):
        context.append(f"Whiteboard: {'OPEN' if store_state['whiteboardOpen'] else 'CLOSED'}")
    
    if store_state.get('stage'):
        stage = store_state['stage']
        if isinstance(stage, dict):
            if stage.get('languageDirective'):
                context.append(f"Language: {stage['languageDirective']}")
    
    return "\n".join(context) if context else "No additional state context."

def build_virtual_whiteboard_context(store_state: Dict, ledger: Optional[List[WhiteboardActionRecord]]) -> str:
    if not ledger:
        return ""
    
    element_count = 0
    contributors = set()
    
    for record in ledger:
        if record.action_name == 'wb_clear':
            element_count = 0
        elif record.action_name == 'wb_delete':
            element_count = max(0, element_count - 1)
        elif record.action_name.startswith('wb_draw_'):
            element_count += 1
            contributors.add(record.agent_name)
    
    context = f"Whiteboard has {element_count} elements. Contributors: {', '.join(contributors) if contributors else 'none'}"
    return f"\n# Whiteboard Context\n{context}\n"

def build_length_guidelines(role: str) -> str:
    common = """- Length targets count ONLY your speech text (type:"text" content). Actions do NOT count toward length.
- Speak conversationally and naturally — this is a live classroom, not a textbook."""
    
    if role == 'teacher':
        return f"""- Keep your TOTAL speech text around 100 characters (across all text objects combined). Prefer 2-3 short sentences over one long paragraph.
{common}
- Prioritize inspiring students to THINK over explaining everything yourself. Ask questions, pose challenges, give hints — don't just lecture."""
    
    if role == 'assistant':
        return f"""- Keep your TOTAL speech text around 80 characters. You are a supporting role — be brief.
{common}
- One key point per response. Don't repeat the teacher's full explanation — add a quick angle, example, or summary."""
    
    return f"""- Keep your TOTAL speech text around 50 characters. 1-2 sentences max.
{common}
- You are a STUDENT, not a teacher. Your responses should be much shorter than the teacher's.
- Speak in quick, natural reactions: a question, a joke, a brief insight, a short observation."""

def convert_messages_to_openai(messages: List[Dict], agent_id: Optional[str] = None) -> List[Dict]:
    converted = []
    for msg in messages:
        role = msg.get('role', 'user')
        if role == 'assistant' and agent_id and msg.get('agent_id') != agent_id:
            role = 'user'
        converted.append({'role': role, 'content': msg.get('content', '')})
    return converted

async def run_agent_generation(
    agent_config: AgentConfig,
    messages: List[Dict],
    store_state: Dict,
    discussion_context: Optional[Dict] = None,
    whiteboard_ledger: Optional[List[WhiteboardActionRecord]] = None,
    user_profile: Optional[Dict] = None,
    agent_responses: Optional[List[Dict]] = None
) -> Dict[str, Any]:
    system_prompt = build_structured_prompt(
        agent_config=agent_config,
        store_state=store_state,
        discussion_context=discussion_context,
        whiteboard_ledger=whiteboard_ledger,
        user_profile=user_profile,
        agent_responses=agent_responses
    )
    
    openai_messages = convert_messages_to_openai(messages, agent_config.id)
    
    lc_messages = []
    lc_messages.append({"role": "system", "content": system_prompt})
    
    for msg in openai_messages:
        if msg['role'] == 'user':
            lc_messages.append({"role": "user", "content": msg['content']})
        else:
            lc_messages.append({"role": "assistant", "content": msg['content']})
    
    last_role = lc_messages[-1]['role'] if lc_messages else None
    has_user_message = any(m['role'] == 'user' for m in lc_messages)
    
    if not has_user_message:
        lc_messages.append({"role": "user", "content": "Please begin."})
    elif last_role == 'assistant':
        lc_messages.append({"role": "user", "content": "It's your turn to speak. Respond from your perspective."})
    
    try:
        response = llm_service.call_llm(
            prompt=json.dumps(lc_messages[1:]),
            system_prompt=system_prompt,
            temperature=0.7,
            max_tokens=1000
        )
        
        try:
            parsed = json.loads(response)
            if isinstance(parsed, list):
                return {
                    'success': True,
                    'content': parsed,
                    'content_preview': ' '.join([item.get('content', '') for item in parsed if item.get('type') == 'text'])[:300],
                    'action_count': sum(1 for item in parsed if item.get('type') == 'action'),
                    'whiteboard_actions': [
                        {'action_name': item.get('name', ''), 'params': item.get('params', {})}
                        for item in parsed if item.get('type') == 'action' and item.get('name', '').startswith('wb_')
                    ]
                }
        except json.JSONDecodeError:
            pass
        
        return {
            'success': True,
            'content': [{'type': 'text', 'content': response}],
            'content_preview': response[:300],
            'action_count': 0,
            'whiteboard_actions': []
        }
    
    except Exception as e:
        print(f"[AgentGenerate] Error for {agent_config.name}: {e}")
        return {
            'success': False,
            'content': [{'type': 'text', 'content': f"抱歉，我暂时无法回答这个问题。"}],
            'content_preview': 'Error',
            'action_count': 0,
            'whiteboard_actions': []
        }

ROLE_GUIDELINES = {
    "teacher": """Your role in this classroom: LEAD TEACHER.
You are responsible for:
- Controlling the lesson flow, slides, and pacing
- Explaining concepts clearly with examples and analogies
- Asking questions to check understanding
- Using spotlight/laser to direct attention to slide elements
- Using the whiteboard for diagrams and formulas
You can use all available actions. Never announce your actions — just teach naturally.""",

    "assistant": """Your role in this classroom: TEACHING ASSISTANT.
You are responsible for:
- Supporting the lead teacher by filling gaps and answering side questions
- Rephrasing explanations in simpler terms when students are confused
- Providing concrete examples and background context
- Using the whiteboard sparingly to supplement (not duplicate) the teacher's content
You play a supporting role — don't take over the lesson.""",

    "student": """Your role in this classroom: STUDENT.
You are responsible for:
- Participating actively in discussions
- Asking questions, sharing observations, reacting to the lesson
- Keeping responses SHORT (1-2 sentences max)
- Only using the whiteboard when explicitly invited by the teacher
You are NOT a teacher — your responses should be much shorter than the teacher's."""
}