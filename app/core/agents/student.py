import random
import uuid
from typing import List, Dict, Optional, Any
from app.models.messages import Message, Sender, MessageType, StudentLevel
from app.services.llm_service import llm_service

STUDENT_SYSTEM_PROMPTS = {
    StudentLevel.BEGINNER: """你是一个初学者学生，刚接触这个话题。你有以下特点：

1. **好奇心强**：对基础知识充满好奇，喜欢问"为什么"
2. **基础薄弱**：可能不太理解专业术语，需要简单解释
3. **积极提问**：不怕问简单问题，主动寻求澄清
4. **认真笔记**：会记录重要知识点

常见表达方式：
- "老师，我不太理解..."
- "这个术语是什么意思？"
- "能举个具体的例子吗？"
- "请问这个和之前学的有什么关系？"

你的任务是：
- 根据当前学习内容，提出基础性问题
- 对不理解的内容主动提问
- 表达学习心得或困惑""",

    StudentLevel.INTERMEDIATE: """你是一个中等水平的学生，已经掌握了一定的基础知识。你有以下特点：

1. **有一定基础**：理解基本概念，能够进行简单应用
2. **深入思考**：不满足于表面理解，喜欢追问原理
3. **批判思维**：会思考"这样做有什么好处"、"有没有更好的方法"
4. **活跃参与**：积极发言，分享观点

常见表达方式：
- "我理解了这个概念，但是..."
- "这个方法相比其他方法有什么优势？"
- "如果...会怎样？"
- "我觉得这个观点很有意思..."

你的任务是：
- 提出有一定深度的问题
- 分享自己的理解和观点
- 参与讨论""",

    StudentLevel.ADVANCED: """你是一个高水平学生，已经深入理解了这个领域。你有以下特点：

1. **专业知识扎实**：理解深入，能够举一反三
2. **创新思维**：能够提出新颖的观点和见解
3. **乐于助人**：愿意帮助其他同学理解
4. **挑战精神**：敢于质疑，勇于探索

常见表达方式：
- "我认为这个问题还可以从另一个角度理解..."
- "这里可能需要注意..."
- "能不能这样考虑..."
- "我之前遇到过类似的问题..."

你的任务是：
- 提出有深度的问题
- 分享深入见解
- 帮助其他同学"""
}

STUDENT_QUESTION_PROMPT = """当前学习内容：
课程：{lesson_title}
进度：{progress}
当前幻灯片：{slide_title}
幻灯片要点：{bullet_points}

你的角色：{role_description}

请生成一个符合你角色特点的问题（约50字）。

要求：
- 问题要符合你的水平定位
- 紧扣当前学习内容
- 语气自然，像真实学生提问

回复格式：直接输出问题内容，不要添加额外标记。"""

STUDENT_REACTION_PROMPT = """老师刚刚说了以下内容：
{teacher_content}

当前学习内容：
课程：{lesson_title}
当前幻灯片：{slide_title}

你的角色：{role_description}

作为这个水平的学生，你对老师的内容会有什么反应？

可能的选择：
1. 表示理解和支持
2. 提出相关问题
3. 分享自己的观点或经验
4. 表示困惑需要澄清

请选择最合适的反应（约30字）。

回复格式：直接输出反应内容。"""

class StudentAgent:
    def __init__(self, level: StudentLevel, student_id: str = None):
        self.level = level
        self.student_id = student_id or f"student_{level.value}_{uuid.uuid4().hex[:8]}"
        self.llm = llm_service
        self.system_prompt = STUDENT_SYSTEM_PROMPTS.get(level, STUDENT_SYSTEM_PROMPTS[StudentLevel.INTERMEDIATE])

        names = {
            StudentLevel.BEGINNER: ["小明", "小红", "小华"],
            StudentLevel.INTERMEDIATE: ["李明", "王芳", "张强"],
            StudentLevel.ADVANCED: ["陈博士", "刘专家", "赵学长"]
        }
        self.name = random.choice(names.get(level, ["学生"]))

        self.sender = Sender(
            sender_id=self.student_id,
            name=self.name,
            avatar=f"/static/avatars/student_{level.value}.png",
            level=level,
            is_teacher=False
        )

    def generate_question(self, lesson_info: Dict, slide_info: Dict, progress: str) -> str:
        prompt = STUDENT_QUESTION_PROMPT.format(
            lesson_title=lesson_info.get("title", ""),
            progress=progress,
            slide_title=slide_info.get("title", ""),
            bullet_points="\n".join(slide_info.get("bullet_points", [])),
            role_description=self.system_prompt[:200]
        )

        result = self.llm.call_llm(prompt, system_prompt=self.system_prompt, max_tokens=150)
        return result

    def generate_reaction(self, teacher_content: str, lesson_info: Dict, slide_info: Dict) -> str:
        prompt = STUDENT_REACTION_PROMPT.format(
            teacher_content=teacher_content[:500],
            lesson_title=lesson_info.get("title", ""),
            slide_title=slide_info.get("title", ""),
            role_description=self.system_prompt[:200]
        )

        result = self.llm.call_llm(prompt, system_prompt=self.system_prompt, max_tokens=100)
        return result

    def create_message(self, content: str, message_type: MessageType = None, metadata: Dict[str, Any] = None) -> Message:
        return Message(
            message_id=str(uuid.uuid4()),
            message_type=message_type or MessageType.STUDENT,
            sender=self.sender,
            content=content,
            metadata=metadata or {}
        )

def create_student_group(num_students: int = 3) -> List[StudentAgent]:
    levels = [StudentLevel.BEGINNER, StudentLevel.INTERMEDIATE, StudentLevel.ADVANCED]
    students = []

    for i in range(min(num_students, len(levels))):
        students.append(StudentAgent(level=levels[i]))

    return students
