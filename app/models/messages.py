from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum

class MessageType(Enum):
    TEACHER = "teacher"
    STUDENT = "student"
    USER = "user"
    SYSTEM = "system"
    DIAGRAM = "diagram"
    SLIDE_CHANGE = "slide_change"

class StudentLevel(Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"

@dataclass
class Sender:
    sender_id: str
    name: str
    avatar: Optional[str] = None
    level: Optional[StudentLevel] = None
    is_teacher: bool = False
    is_user: bool = False

@dataclass
class Message:
    message_id: str
    message_type: MessageType
    sender: Sender
    content: str
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)
    reply_to: Optional[str] = None
    reactions: List[str] = field(default_factory=list)

    def to_dict(self):
        return {
            "message_id": self.message_id,
            "message_type": self.message_type.value,
            "sender": {
                "sender_id": self.sender.sender_id,
                "name": self.sender.name,
                "avatar": self.sender.avatar,
                "level": self.sender.level.value if self.sender.level else None,
                "is_teacher": self.sender.is_teacher,
                "is_user": self.sender.is_user
            },
            "content": self.content,
            "timestamp": self.timestamp.isoformat(),
            "metadata": self.metadata,
            "reply_to": self.reply_to,
            "reactions": self.reactions
        }

@dataclass
class ClassroomState:
    classroom_id: str
    lesson_id: Optional[str] = None
    current_slide_index: int = 0
    messages: List[Message] = field(default_factory=list)
    active_students: List[Sender] = field(default_factory=list)
    teacher: Optional[Sender] = None
    is_active: bool = False
    started_at: Optional[datetime] = None

    def to_dict(self):
        return {
            "classroom_id": self.classroom_id,
            "lesson_id": self.lesson_id,
            "current_slide_index": self.current_slide_index,
            "messages": [msg.to_dict() for msg in self.messages],
            "active_students": [
                {
                    "sender_id": s.sender_id,
                    "name": s.name,
                    "avatar": s.avatar,
                    "level": s.level.value if s.level else None
                }
                for s in self.active_students
            ],
            "teacher": {
                "sender_id": self.teacher.sender_id,
                "name": self.teacher.name,
                "avatar": self.teacher.avatar
            } if self.teacher else None,
            "is_active": self.is_active,
            "started_at": self.started_at.isoformat() if self.started_at else None
        }
