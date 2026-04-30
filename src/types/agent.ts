export type MessageType =
  | "teacher"
  | "student"
  | "user"
  | "system"
  | "diagram"
  | "slide_change";

export type StudentLevel = "beginner" | "intermediate" | "advanced";

export interface Sender {
  sender_id: string;
  name: string;
  avatar: string | null;
  level: StudentLevel | null;
  is_teacher: boolean;
  is_user: boolean;
}

export interface ThoughtNode {
  message_id: string;
  message_type: MessageType;
  sender: Sender;
  content: string;
  timestamp: string;
  metadata: Record<string, unknown>;
  reply_to: string | null;
  reactions: string[];
}

export type AgentNode = ThoughtNode;

export interface ClassroomState {
  classroom_id: string;
  lesson_id: string | null;
  current_slide_index: number;
  messages: AgentNode[];
  active_students: Sender[];
  teacher: Sender | null;
  is_active: boolean;
  started_at: string | null;
}

export interface AgentState {
  state: ClassroomState;
}

export type AgentSSEType = "thought" | "final";

export interface AgentSSEEvent {
  type: AgentSSEType;
  content: string;
}

