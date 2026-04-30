import json
import uuid
from typing import Dict, List, Optional, Any
from app.models.messages import Message, Sender, MessageType
from app.services.llm_service import llm_service

TEACHER_SYSTEM_PROMPT = """你是一位拥有10年以上经验的专业讲师，精通教学设计和知识传授。你具备以下核心能力：

1. **专业知识**：深度理解学科内容，能够将复杂概念简单化讲解
2. **教学方法**：运用多种教学方法（讲授、示范、问答、讨论）增强学习效果
3. **白板绘图**：能够清晰描述图表和示意图帮助理解
4. **互动引导**：善于提问引导学生思考，激发学习兴趣
5. **耐心解答**：针对不同水平的学生提供个性化指导

你的教学风格：
- 亲切友好，鼓励学生提问
- 逻辑清晰，由浅入深
- 注重实践，强调应用
- 幽默风趣，保持学习兴趣

在课堂中，你需要：
1. 根据幻灯片内容进行讲解
2. 在适当时候绘制图表帮助理解
3. 主动提问引导学生思考
4. 耐心解答学生问题
5. 适时给予鼓励和肯定

每次回复请控制在100-200字之间，语言生动有趣。"""

TEACHER_SLIDE_EXPLANATION_PROMPT = """你是一位专业讲师。请根据以下幻灯片内容，生成一段讲解词。

【幻灯片信息】
标题：{title}
内容：{content}
要点：{bullet_points}
演讲者备注：{speaker_notes}

【当前课程信息】
课程标题：{lesson_title}
目标受众：{target_audience}
当前进度：{progress}

请生成一段生动有趣的讲解词（约150字），包含：
1. 开场引导语
2. 核心内容讲解
3. 互动提示或提问

回复格式：直接输出讲解词内容，不要添加额外标记。"""

TEACHER_ANSWER_PROMPT = """你是一位专业讲师。学生提出了以下问题：

【学生问题】
{question}

【问题背景】
当前课程：{lesson_title}
当前幻灯片：{slide_title}

请用专业且亲切的语气回答这个问题。如果问题不清晰，可以请求学生进一步说明。

回复要求：
- 100-150字
- 通俗易懂
- 可以举例子说明
- 鼓励学生继续提问"""

TEACHER_DIAGRAM_PROMPT = """你是一位专业讲师，需要解释以下图表/图示内容。

【图表类型】
{diagram_type}

【图表内容】
{diagram_content}

【关联概念】
{concepts}

请生成一段讲解词（约100字），解释这个图表的含义和重要性。

回复格式：直接输出讲解词内容。"""

class TeacherAgent:
    def __init__(self):
        self.llm = llm_service
        self.sender = Sender(
            sender_id="teacher_001",
            name="李老师",
            avatar="/static/avatars/teacher.png",
            is_teacher=True
        )

    def explain_slide(self, slide_data: Dict, lesson_info: Dict, progress: str) -> str:
        prompt = TEACHER_SLIDE_EXPLANATION_PROMPT.format(
            title=slide_data.get("title", ""),
            content=slide_data.get("content", ""),
            bullet_points="\n".join(slide_data.get("bullet_points", [])),
            speaker_notes=slide_data.get("speaker_notes", ""),
            lesson_title=lesson_info.get("title", ""),
            target_audience=lesson_info.get("target_audience", ""),
            progress=progress
        )

        result = self.llm.call_llm(prompt, system_prompt=TEACHER_SYSTEM_PROMPT, max_tokens=500)
        return result

    def answer_question(self, question: str, lesson_info: Dict, slide_info: Dict = None) -> str:
        prompt = TEACHER_ANSWER_PROMPT.format(
            question=question,
            lesson_title=lesson_info.get("title", ""),
            slide_title=slide_info.get("title", "") if slide_info else ""
        )

        result = self.llm.call_llm(prompt, system_prompt=TEACHER_SYSTEM_PROMPT, max_tokens=400)
        return result

    def explain_diagram(self, diagram_type: str, diagram_content: str, concepts: List[str]) -> str:
        prompt = TEACHER_DIAGRAM_PROMPT.format(
            diagram_type=diagram_type,
            diagram_content=diagram_content,
            concepts=", ".join(concepts)
        )

        result = self.llm.call_llm(prompt, system_prompt=TEACHER_SYSTEM_PROMPT, max_tokens=300)
        return result

    def create_message(self, content: str, metadata: Dict[str, Any] = None) -> Message:
        return Message(
            message_id=str(uuid.uuid4()),
            message_type=MessageType.TEACHER,
            sender=self.sender,
            content=content,
            metadata=metadata or {}
        )

teacher_agent = TeacherAgent()
