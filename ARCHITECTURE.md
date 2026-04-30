# EduSynth - OpenMAIC Style Interactive Classroom

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                         Frontend (React)                         │
│  ┌─────────────────────┐    ┌────────────────────────────────┐ │
│  │   Slide Viewer       │    │   Chat Interface                │ │
│  │   (Left Panel)       │    │   - Teacher Avatar              │ │
│  │                      │    │   - Student Avatars            │ │
│  │   - JSON Slides      │    │   - User Input                 │ │
│  │   - Whiteboard       │    │   - Voice I/O                  │ │
│  └─────────────────────┘    └────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Backend (Flask + LangChain)                   │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────────┐  │
│  │ Document     │───▶│ Lesson       │───▶│ Multi-Agent      │  │
│  │ Parser      │    │ Generator    │    │ Orchestrator     │  │
│  │ (PDF/TXT)   │    │ (LLM)        │    │                  │  │
│  └──────────────┘    └──────────────┘    │ ┌──────────────┐ │  │
│                                            │ │ Teacher     │ │  │
│                                            │ │ Agent       │ │  │
│                                            │ └──────────────┘ │  │
│                                            │ ┌──────────────┐ │  │
│                                            │ │ Student      │ │  │
│                                            │ │ Agents       │ │  │
│                                            │ └──────────────┘ │  │
│                                            └──────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    External APIs                                 │
│  - LLM API (Qwen3.6-35B-A3B-AWQ)                                 │
│  - TTS/STT APIs (Optional)                                       │
│  - Drawing APIs (Mermaid/Draw.io)                                │
└─────────────────────────────────────────────────────────────────┘
```

## Project Structure

```
edusynth/
├── app/
│   ├── main.py                    # Flask entry point
│   ├── __init__.py
│   ├── api/
│   │   ├── routes.py              # API endpoints
│   │   └── websocket.py           # WebSocket for real-time
│   ├── core/
│   │   ├── document_parser.py      # PDF/TXT parsing
│   │   ├── lesson_generator.py     # LLM lesson generation
│   │   ├── agents/
│   │   │   ├── __init__.py
│   │   │   ├── teacher.py          # Teacher agent
│   │   │   ├── student.py          # Student agent
│   │   │   └── orchestrator.py     # Multi-agent orchestration
│   │   └── message_loop.py         # Message circulation
│   ├── models/
│   │   ├── lesson.py              # Lesson data models
│   │   └── messages.py            # Message models
│   └── utils/
│       ├── drawing.py             # Diagram generation
│       └── speech.py              # TTS/STT utilities
├── templates/
│   └── classroom.html             # Main classroom interface
├── static/
│   ├── css/
│   │   └── classroom.css
│   └── js/
│       └── classroom.js
├── config.py
└── requirements.txt
```

## Core Features

### 1. Document Parser
- Input: PDF, TXT, DOCX files
- Output: Structured JSON with:
  - Title
  - Learning objectives
  - Key concepts
  - Content sections
  - Quizzes
  - References

### 2. Teacher Agent
- System Prompt: Professional educator with 10+ years experience
- Capabilities:
  - Explain concepts clearly
  - Draw diagrams on whiteboard
  - Answer questions
  - Guide discussions
  - Provide examples

### 3. Student Agents
- Multiple student personas (3-5 students)
- Different levels: beginner, intermediate, advanced
- Capabilities:
  - Ask questions based on context
  - Express confusion
  - Provide answers
  - Engage in discussions

### 4. Message Loop
- Teacher outputs content
- Randomly trigger student interruptions
- Wait for user input
- Update state
- Continue circulation

### 5. Frontend Interface
- Split screen:
  - Left: Slide viewer with whiteboard
  - Right: Chat interface with avatars
- Voice input/output support
- Real-time updates via WebSocket

## API Endpoints

### POST /api/parse-document
Upload and parse document into structured JSON.

### POST /api/generate-lesson
Generate complete lesson from document.

### WebSocket /ws/classroom
Real-time classroom interaction.

### POST /api/tts
Text-to-speech conversion.

### POST /api/stt
Speech-to-text conversion.
