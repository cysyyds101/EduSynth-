from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from enum import Enum

class StatelessEventType(Enum):
    AGENT_START = "agent_start"
    AGENT_END = "agent_end"
    TEXT_DELTA = "text_delta"
    ACTION = "action"
    THINKING = "thinking"
    CUE_USER = "cue_user"
    DONE = "done"
    ERROR = "error"

@dataclass
class WhiteboardActionRecord:
    action_name: str
    agent_id: str
    agent_name: str
    params: Dict[str, Any] = field(default_factory=dict)

@dataclass
class AgentTurnSummary:
    agent_id: str
    agent_name: str
    content_preview: str = ""
    action_count: int = 0
    whiteboard_actions: List[WhiteboardActionRecord] = field(default_factory=list)

@dataclass
class DirectorState:
    turn_count: int = 0
    agent_responses: List[AgentTurnSummary] = field(default_factory=list)
    whiteboard_ledger: List[WhiteboardActionRecord] = field(default_factory=list)

@dataclass
class StoreState:
    stage: Optional[Any] = None
    scenes: List[Any] = field(default_factory=list)
    current_scene_id: Optional[str] = None
    mode: str = "autonomous"
    whiteboard_open: bool = False

@dataclass
class UserProfile:
    nickname: Optional[str] = None
    bio: Optional[str] = None

@dataclass
class AgentConfig:
    id: str
    name: str
    role: str = ""
    persona: str = ""
    avatar: str = ""
    color: str = "#3b82f6"
    allowed_actions: List[str] = field(default_factory=list)
    priority: int = 1
    is_default: bool = True
    is_generated: bool = False
    created_at: Any = None
    updated_at: Any = None

@dataclass
class AgentConfigOverride:
    id: str
    name: str
    role: str
    persona: str
    avatar: str
    color: str
    allowed_actions: List[str]
    priority: int
    is_generated: Optional[bool] = None
    bound_stage_id: Optional[str] = None

@dataclass
class StatelessChatRequest:
    messages: List[Dict[str, Any]] = field(default_factory=list)
    store_state: Optional[StoreState] = None
    config: Optional[Dict[str, Any]] = None
    director_state: Optional[DirectorState] = None
    user_profile: Optional[UserProfile] = None
    api_key: str = ""
    base_url: Optional[str] = None
    model: Optional[str] = None
    provider_type: Optional[str] = None
    thinking: Optional[Dict[str, Any]] = None
    thinking_config: Optional[Dict[str, Any]] = None

@dataclass
class StatelessEvent:
    type: StatelessEventType
    data: Dict[str, Any] = field(default_factory=dict)

@dataclass
class OrchestratorState:
    messages: List[Dict[str, Any]] = field(default_factory=list)
    store_state: Optional[StoreState] = None
    available_agent_ids: List[str] = field(default_factory=list)
    max_turns: int = 1
    language_model: Optional[Any] = None
    thinking_config: Optional[Dict[str, Any]] = None
    discussion_context: Optional[Dict[str, str]] = None
    trigger_agent_id: Optional[str] = None
    user_profile: Optional[UserProfile] = None
    agent_config_overrides: Dict[str, AgentConfig] = field(default_factory=dict)
    current_agent_id: Optional[str] = None
    turn_count: int = 0
    agent_responses: List[AgentTurnSummary] = field(default_factory=list)
    whiteboard_ledger: List[WhiteboardActionRecord] = field(default_factory=list)
    should_end: bool = False
    total_actions: int = 0