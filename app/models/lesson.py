from dataclasses import dataclass, field
from typing import List, Dict, Optional
from datetime import datetime

@dataclass
class Slide:
    slide_id: str
    title: str
    content: str
    bullet_points: List[str] = field(default_factory=list)
    diagram_type: Optional[str] = None
    diagram_content: Optional[str] = None
    speaker_notes: Optional[str] = None

@dataclass
class Quiz:
    question: str
    options: List[str] = field(default_factory=list)
    correct_answer: Optional[int] = None
    explanation: Optional[str] = None

@dataclass
class LearningObjective:
    objective: str
    level: str

@dataclass
class Concept:
    name: str
    definition: str
    examples: List[str] = field(default_factory=list)
    related_concepts: List[str] = field(default_factory=list)

@dataclass
class Lesson:
    lesson_id: str
    title: str
    subtitle: Optional[str] = None
    target_audience: str = ""
    learning_objectives: List[LearningObjective] = field(default_factory=list)
    concepts: List[Concept] = field(default_factory=list)
    slides: List[Slide] = field(default_factory=list)
    quizzes: List[Quiz] = field(default_factory=list)
    duration_minutes: int = 30
    difficulty_level: str = "intermediate"
    references: List[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)

    def to_dict(self):
        return {
            "lesson_id": self.lesson_id,
            "title": self.title,
            "subtitle": self.subtitle,
            "target_audience": self.target_audience,
            "learning_objectives": [
                {"objective": obj.objective, "level": obj.level}
                for obj in self.learning_objectives
            ],
            "concepts": [
                {
                    "name": c.name,
                    "definition": c.definition,
                    "examples": c.examples,
                    "related_concepts": c.related_concepts
                }
                for c in self.concepts
            ],
            "slides": [
                {
                    "slide_id": s.slide_id,
                    "title": s.title,
                    "content": s.content,
                    "bullet_points": s.bullet_points,
                    "diagram_type": s.diagram_type,
                    "diagram_content": s.diagram_content,
                    "speaker_notes": s.speaker_notes
                }
                for s in self.slides
            ],
            "quizzes": [
                {
                    "question": q.question,
                    "options": q.options,
                    "correct_answer": q.correct_answer,
                    "explanation": q.explanation
                }
                for q in self.quizzes
            ],
            "duration_minutes": self.duration_minutes,
            "difficulty_level": self.difficulty_level,
            "references": self.references,
            "created_at": self.created_at.isoformat()
        }
