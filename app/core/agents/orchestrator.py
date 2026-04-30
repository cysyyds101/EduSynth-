import json
import random
import uuid
from typing import List, Dict, Optional, Callable
from app.models.lesson import Lesson
from app.models.messages import Message, MessageType, ClassroomState, Sender
from app.core.agents.teacher import teacher_agent, TeacherAgent
from app.core.agents.student import StudentAgent, create_student_group

class ClassroomOrchestrator:
    def __init__(self, classroom_id: str = None):
        self.classroom_id = classroom_id or str(uuid.uuid4())
        self.state = ClassroomState(classroom_id=self.classroom_id)
        self.teacher: TeacherAgent = teacher_agent
        self.students: List[StudentAgent] = []
        self.lesson: Optional[Lesson] = None
        self.student_trigger_probability = 0.3
        self.message_callback: Optional[Callable] = None

    def load_lesson(self, lesson_json: str):
        lesson_data = json.loads(lesson_json)
        self._parse_lesson(lesson_data)
        self._initialize_classroom()

    def _parse_lesson(self, data: Dict):
        from app.models.lesson import Lesson, Slide, Concept, LearningObjective, Quiz

        self.lesson = Lesson(
            lesson_id=data.get("lesson_id", str(uuid.uuid4())),
            title=data.get("title", ""),
            subtitle=data.get("subtitle"),
            target_audience=data.get("target_audience", ""),
            duration_minutes=data.get("duration_minutes", 30),
            difficulty_level=data.get("difficulty_level", "intermediate"),
            references=data.get("references", [])
        )

        for obj in data.get("learning_objectives", []):
            self.lesson.learning_objectives.append(
                LearningObjective(objective=obj.get("objective", ""), level=obj.get("level", "理解"))
            )

        for concept in data.get("concepts", []):
            self.lesson.concepts.append(
                Concept(
                    name=concept.get("name", ""),
                    definition=concept.get("definition", ""),
                    examples=concept.get("examples", []),
                    related_concepts=concept.get("related_concepts", [])
                )
            )

        for slide in data.get("slides", []):
            self.lesson.slides.append(
                Slide(
                    slide_id=slide.get("slide_id", ""),
                    title=slide.get("title", ""),
                    content=slide.get("content", ""),
                    bullet_points=slide.get("bullet_points", []),
                    diagram_type=slide.get("diagram_type"),
                    diagram_content=slide.get("diagram_content"),
                    speaker_notes=slide.get("speaker_notes")
                )
            )

        for quiz in data.get("quizzes", []):
            self.lesson.quizzes.append(
                Quiz(
                    question=quiz.get("question", ""),
                    options=quiz.get("options", []),
                    correct_answer=quiz.get("correct_answer"),
                    explanation=quiz.get("explanation")
                )
            )

    def _initialize_classroom(self):
        self.state.lesson_id = self.lesson.lesson_id
        self.state.teacher = self.teacher.sender
        self.students = create_student_group(num_students=3)
        self.state.active_students = [s.sender for s in self.students]
        self.state.is_active = True
        self.state.started_at = None

    def set_message_callback(self, callback: Callable):
        self.message_callback = callback

    def _notify_message(self, message: Message):
        if self.message_callback:
            self.message_callback(message)

    def start_classroom(self):
        if not self.lesson or len(self.lesson.slides) == 0:
            raise Exception("课程内容为空或未加载")

        self.state.started_at = None
        self.state.current_slide_index = 0
        self.state.messages = []

        return self._teach_current_slide()

    def _teach_current_slide(self) -> List[Message]:
        messages = []
        current_slide = self.lesson.slides[self.state.current_slide_index]
        progress = f"{self.state.current_slide_index + 1}/{len(self.lesson.slides)}"

        lesson_info = {
            "title": self.lesson.title,
            "target_audience": self.lesson.target_audience,
            "subtitle": self.lesson.subtitle
        }

        slide_info = {
            "title": current_slide.title,
            "content": current_slide.content,
            "bullet_points": current_slide.bullet_points,
            "diagram_type": current_slide.diagram_type,
            "diagram_content": current_slide.diagram_content
        }

        explanation = self.teacher.explain_slide(slide_info, lesson_info, progress)
        teacher_message = self.teacher.create_message(
            content=explanation,
            metadata={"slide_index": self.state.current_slide_index, "action": "explain"}
        )
        messages.append(teacher_message)
        self.state.messages.append(teacher_message)
        self._notify_message(teacher_message)

        if current_slide.diagram_type and current_slide.diagram_content:
            diagram_message = self.teacher.create_message(
                content=f"[图表说明] {current_slide.diagram_content}",
                metadata={"slide_index": self.state.current_slide_index, "action": "diagram", "diagram_type": current_slide.diagram_type}
            )
            messages.append(diagram_message)
            self.state.messages.append(diagram_message)
            self._notify_message(diagram_message)

        if random.random() < self.student_trigger_probability:
            student_messages = self._trigger_student_question(lesson_info, slide_info, progress)
            messages.extend(student_messages)

        return messages

    def _trigger_student_question(self, lesson_info: Dict, slide_info: Dict, progress: str) -> List[Message]:
        messages = []
        student = random.choice(self.students)

        question = student.generate_question(lesson_info, slide_info, progress)
        student_message = student.create_message(content=question)
        messages.append(student_message)
        self.state.messages.append(student_message)
        self._notify_message(student_message)

        return messages

    def next_slide(self) -> List[Message]:
        if self.state.current_slide_index >= len(self.lesson.slides) - 1:
            conclusion = self.teacher.create_message(
                content="今天的课程就到这里结束了！大家有什么问题可以在课后继续讨论。下次课见！",
                metadata={"action": "conclusion"}
            )
            self.state.messages.append(conclusion)
            self._notify_message(conclusion)
            return [conclusion]

        self.state.current_slide_index += 1
        return self._teach_current_slide()

    def prev_slide(self) -> List[Message]:
        if self.state.current_slide_index <= 0:
            return []

        self.state.current_slide_index -= 1
        return self._teach_current_slide()

    def process_user_input(self, user_input: str) -> List[Message]:
        messages = []

        lesson_info = {
            "title": self.lesson.title,
            "target_audience": self.lesson.target_audience,
            "subtitle": self.lesson.subtitle
        }

        slide_info = None
        if self.lesson.slides:
            current_slide = self.lesson.slides[self.state.current_slide_index]
            slide_info = {
                "title": current_slide.title,
                "content": current_slide.content,
                "bullet_points": current_slide.bullet_points
            }

        answer = self.teacher.answer_question(user_input, lesson_info, slide_info)
        teacher_message = self.teacher.create_message(
            content=answer,
            metadata={"action": "answer", "question": user_input}
        )
        messages.append(teacher_message)
        self.state.messages.append(teacher_message)
        self._notify_message(teacher_message)

        return messages

    def get_state(self) -> Dict:
        return self.state.to_dict()

classroom_orchestrator = ClassroomOrchestrator()
