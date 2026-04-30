'use client';

import { useState, useEffect, useRef, useCallback } from 'react';
import { cn } from '@/lib/utils';
import {
  ChevronLeft,
  ChevronRight,
  Play,
  Pause,
  RotateCcw,
  Users,
  MessageSquare,
  BookOpen,
  Brain,
  ChevronDown,
  Send,
  Mic,
  Volume2,
  VolumeX,
  Maximize2,
  Minimize2,
  PanelLeftClose,
  PanelRightClose,
  X,
  Sparkles,
  Loader2,
  User,
  GraduationCap,
  Bot
} from 'lucide-react';

const API_BASE = 'http://localhost:5000/api';

interface Message {
  role: string;
  content: string;
  agent_id?: string;
  agent_name?: string;
  type?: string;
}

interface Slide {
  slide_id: number;
  content: string;
}

interface Agent {
  id: string;
  name: string;
  role: string;
  avatar: string;
  color: string;
}

const DEFAULT_AGENTS: Agent[] = [
  { id: 'teacher-1', name: '王老师', role: 'teacher', avatar: 'teacher', color: '#6366f1' },
  { id: 'student-1', name: '小明', role: 'student', avatar: 'student', color: '#22c55e' },
  { id: 'student-2', name: '小红', role: 'student', avatar: 'student', color: '#ef4444' },
  { id: 'assistant-1', name: '助教小李', role: 'assistant', avatar: 'assistant', color: '#f59e0b' },
];

export function ClassroomUI() {
  const [slides, setSlides] = useState<Slide[]>([]);
  const [currentSlideIndex, setCurrentSlideIndex] = useState(0);
  const [messages, setMessages] = useState<Message[]>([]);
  const [inputValue, setInputValue] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isPlaying, setIsPlaying] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [chatCollapsed, setChatCollapsed] = useState(false);
  const [chatWidth, setChatWidth] = useState(340);
  const [activeTab, setActiveTab] = useState<'lecture' | 'chat'>('lecture');
  const [isDragging, setIsDragging] = useState(false);
  const [showThoughts, setShowThoughts] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [isPresenting, setIsPresenting] = useState(false);
  const [classroomId, setClassroomId] = useState<string | null>(null);
  const [parsingStatus, setParsingStatus] = useState<'idle' | 'parsing' | 'completed'>('idle');
  const [parsingProgress, setParsingProgress] = useState({ completed: 0, total: 0 });
  const [uploadedFile, setUploadedFile] = useState<File | null>(null);

  const chatEndRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const loadDefaultLesson = useCallback(async () => {
    try {
      setIsLoading(true);
      const response = await fetch(`${API_BASE}/parse-document`, {
        method: 'POST',
        body: JSON.stringify({ classroom_id: 'demo-classroom' }),
        headers: { 'Content-Type': 'application/json' },
      });
      const data = await response.json();
      if (data.data) {
        setSlides(data.data.lessonData.slides);
        setClassroomId(data.data.lessonData.classroom_id);
        if (data.data.status === 'parsing') {
          setParsingStatus('parsing');
          setParsingProgress({ completed: data.data.completed, total: data.data.total });
          pollParsingStatus(data.data.lessonData.classroom_id);
        } else {
          setParsingStatus('completed');
        }
      }
    } catch (error) {
      console.error('Failed to load lesson:', error);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDefaultLesson();
  }, [loadDefaultLesson]);

  const pollParsingStatus = useCallback(async (classroomId: string) => {
    const interval = setInterval(async () => {
      try {
        const response = await fetch(`${API_BASE}/parsing-status`, {
          method: 'POST',
          body: JSON.stringify({ classroom_id: classroomId }),
          headers: { 'Content-Type': 'application/json' },
        });
        const data = await response.json();
        if (data.data) {
          setParsingProgress({ completed: data.data.completed, total: data.data.total });
          if (data.data.status === 'completed') {
            setParsingStatus('completed');
            clearInterval(interval);
            refreshSlides(classroomId);
          }
        }
      } catch (error) {
        console.error('Failed to poll parsing status:', error);
        clearInterval(interval);
      }
    }, 3000);
    return () => clearInterval(interval);
  }, []);

  const refreshSlides = useCallback(async (classroomId: string) => {
    try {
      const response = await fetch(`${API_BASE}/load-lesson`, {
        method: 'POST',
        body: JSON.stringify({ classroom_id: classroomId }),
        headers: { 'Content-Type': 'application/json' },
      });
      const data = await response.json();
      if (data.data?.lessonData?.slides) {
        setSlides(data.data.lessonData.slides);
      }
    } catch (error) {
      console.error('Failed to refresh slides:', error);
    }
  }, []);

  const handleFileUpload = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    
    setUploadedFile(file);
    setIsLoading(true);
    
    try {
      const formData = new FormData();
      formData.append('file', file);
      
      const response = await fetch(`${API_BASE}/parse-document`, {
        method: 'POST',
        body: formData,
      });
      
      const data = await response.json();
      if (data.data) {
        setSlides(data.data.lessonData.slides);
        setCurrentSlideIndex(0);
        setClassroomId(data.data.lessonData.classroom_id);
        setMessages([]);
        
        if (data.data.status === 'parsing') {
          setParsingStatus('parsing');
          setParsingProgress({ completed: data.data.completed, total: data.data.total });
          pollParsingStatus(data.data.lessonData.classroom_id);
        } else {
          setParsingStatus('completed');
        }
      }
    } catch (error) {
      console.error('Failed to upload file:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const startClassroom = async () => {
    if (!classroomId || slides.length === 0) return;
    
    setIsLoading(true);
    try {
      const response = await fetch(`${API_BASE}/start-classroom`, {
        method: 'POST',
        body: JSON.stringify({
          messages: [],
          state: { slides, current_slide_index: 0 },
        }),
        headers: { 'Content-Type': 'application/json' },
      });
      const data = await response.json();
      if (data.data) {
        setMessages(data.data.messages);
        setIsPlaying(true);
      }
    } catch (error) {
      console.error('Failed to start classroom:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const nextSlide = async () => {
    if (currentSlideIndex >= slides.length - 1) return;
    
    const nextIndex = currentSlideIndex + 1;
    setCurrentSlideIndex(nextIndex);
    
    setIsLoading(true);
    try {
      const response = await fetch(`${API_BASE}/next-slide`, {
        method: 'POST',
        body: JSON.stringify({
          messages: messages,
          state: { slides, current_slide_index: nextIndex },
        }),
        headers: { 'Content-Type': 'application/json' },
      });
      const data = await response.json();
      if (data.data) {
        setMessages(data.data.messages);
      }
    } catch (error) {
      console.error('Failed to go to next slide:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const prevSlide = async () => {
    if (currentSlideIndex <= 0) return;
    
    const prevIndex = currentSlideIndex - 1;
    setCurrentSlideIndex(prevIndex);
    
    setIsLoading(true);
    try {
      const response = await fetch(`${API_BASE}/prev-slide`, {
        method: 'POST',
        body: JSON.stringify({
          messages: messages,
          state: { slides, current_slide_index: prevIndex },
        }),
        headers: { 'Content-Type': 'application/json' },
      });
      const data = await response.json();
      if (data.data) {
        setMessages(data.data.messages);
      }
    } catch (error) {
      console.error('Failed to go to prev slide:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const sendMessage = async () => {
    if (!inputValue.trim() || !classroomId) return;
    
    setIsLoading(true);
    try {
      const response = await fetch(`${API_BASE}/user-input`, {
        method: 'POST',
        body: JSON.stringify({
          messages: messages,
          state: { slides, current_slide_index: currentSlideIndex },
          message: inputValue.trim(),
        }),
        headers: { 'Content-Type': 'application/json' },
      });
      const data = await response.json();
      if (data.data) {
        setMessages(data.data.messages);
      }
      setInputValue('');
    } catch (error) {
      console.error('Failed to send message:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const handleDragStart = useCallback((e: React.MouseEvent) => {
    e.preventDefault();
    setIsDragging(true);
    const startX = e.clientX;
    const startWidth = chatWidth;

    const handleMouseMove = (me: MouseEvent) => {
      const delta = startX - me.clientX;
      const newWidth = Math.min(560, Math.max(240, startWidth + delta));
      setChatWidth(newWidth);
    };

    const handleMouseUp = () => {
      setIsDragging(false);
      document.removeEventListener('mousemove', handleMouseMove);
      document.removeEventListener('mouseup', handleMouseUp);
      document.body.style.cursor = '';
      document.body.style.userSelect = '';
    };

    document.body.style.cursor = 'col-resize';
    document.body.style.userSelect = 'none';
    document.addEventListener('mousemove', handleMouseMove);
    document.addEventListener('mouseup', handleMouseUp);
  }, [chatWidth]);

  const togglePresentation = async () => {
    if (!document.fullscreenElement) {
      await document.documentElement.requestFullscreen();
      setIsPresenting(true);
    } else {
      await document.exitFullscreen();
      setIsPresenting(false);
    }
  };

  const getAgent = (agentId: string | undefined): Agent | undefined => {
    return DEFAULT_AGENTS.find(a => a.id === agentId);
  };

  const shouldShowMessage = (msg: Message): boolean => {
    const hiddenTypes = new Set(['thought', 'action', 'critique', 'observation']);
    if (msg.type && hiddenTypes.has(msg.type)) {
      return false;
    }
    return true;
  };

  const currentSlide = slides[currentSlideIndex];

  return (
    <div className="h-screen flex bg-gray-50 dark:bg-gray-900 overflow-hidden">
      {/* Scene Sidebar */}
      <div
        className={cn(
          'bg-white dark:bg-gray-800 border-r border-gray-200 dark:border-gray-700 transition-all duration-300',
          sidebarCollapsed ? 'w-12' : 'w-64'
        )}
      >
        {/* Sidebar Header */}
        <div className="h-16 flex items-center justify-between px-4 border-b border-gray-200 dark:border-gray-700">
          <div className={cn('flex items-center gap-2', sidebarCollapsed && 'justify-center w-full')}>
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-purple-500 to-indigo-600 flex items-center justify-center">
              <GraduationCap className="w-5 h-5 text-white" />
            </div>
            {!sidebarCollapsed && (
              <span className="font-semibold text-gray-900 dark:text-white">EduSynth</span>
            )}
          </div>
          <button
            onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
            className="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
          >
            <ChevronLeft className={cn('w-5 h-5 text-gray-500', sidebarCollapsed && 'rotate-180')} />
          </button>
        </div>

        {/* File Upload */}
        <div className={cn('p-3', sidebarCollapsed && 'p-2')}>
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.docx,.txt"
            onChange={handleFileUpload}
            className="hidden"
          />
          <button
            onClick={() => fileInputRef.current?.click()}
            className={cn(
              'w-full p-3 rounded-xl border-2 border-dashed border-gray-300 dark:border-gray-600 hover:border-purple-400 dark:hover:border-purple-500 transition-colors flex items-center gap-2',
              sidebarCollapsed && 'justify-center py-4'
            )}
          >
            <Sparkles className="w-5 h-5 text-purple-500" />
            {!sidebarCollapsed && <span className="text-sm text-gray-600 dark:text-gray-400">上传文档</span>}
          </button>
          {uploadedFile && !sidebarCollapsed && (
            <p className="text-xs text-gray-500 mt-2 truncate">{uploadedFile.name}</p>
          )}
        </div>

        {/* Parsing Progress */}
        {parsingStatus === 'parsing' && !sidebarCollapsed && (
          <div className="px-3 mb-3">
            <div className="text-xs text-gray-500 mb-1">解析进度</div>
            <div className="h-1.5 bg-gray-200 dark:bg-gray-700 rounded-full overflow-hidden">
              <div
                className="h-full bg-gradient-to-r from-purple-500 to-indigo-500 transition-all duration-300"
                style={{ width: `${(parsingProgress.completed / parsingProgress.total) * 100}%` }}
              />
            </div>
            <div className="text-xs text-gray-400 mt-1">
              {parsingProgress.completed} / {parsingProgress.total}
            </div>
          </div>
        )}

        {/* Slides List */}
        <div className="overflow-y-auto flex-1 px-2 pb-4">
          {slides.map((slide, index) => (
            <button
              key={slide.slide_id}
              onClick={() => setCurrentSlideIndex(index)}
              className={cn(
                'w-full text-left p-3 rounded-lg mb-1 transition-all duration-200',
                index === currentSlideIndex
                  ? 'bg-purple-50 dark:bg-purple-900/30 border border-purple-200 dark:border-purple-500/50'
                  : 'hover:bg-gray-100 dark:hover:bg-gray-700'
              )}
            >
              <div className={cn('flex items-center gap-2', sidebarCollapsed && 'justify-center')}>
                <span className={cn(
                  'w-6 h-6 rounded-full flex items-center justify-center text-xs font-medium',
                  index === currentSlideIndex
                    ? 'bg-purple-500 text-white'
                    : 'bg-gray-200 dark:bg-gray-600 text-gray-600 dark:text-gray-300'
                )}>
                  {index + 1}
                </span>
                {!sidebarCollapsed && (
                  <span className="text-sm text-gray-700 dark:text-gray-300 truncate line-clamp-1">
                    {slide.content.slice(0, 40)}...
                  </span>
                )}
              </div>
            </button>
          ))}
          {slides.length === 0 && !sidebarCollapsed && (
            <div className="text-center py-8 text-gray-400 text-sm">
              <BookOpen className="w-12 h-12 mx-auto mb-2 opacity-50" />
              <p>暂无幻灯片</p>
              <p className="text-xs mt-1">上传文档开始学习</p>
            </div>
          )}
        </div>
      </div>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Header */}
        {!isPresenting && (
          <header className="h-16 bg-white dark:bg-gray-800 border-b border-gray-200 dark:border-gray-700 px-6 flex items-center justify-between">
            <div className="flex items-center gap-4">
              <button
                onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
                className="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
              >
                <PanelLeftClose className="w-5 h-5 text-gray-500" />
              </button>
              <h1 className="text-lg font-semibold text-gray-900 dark:text-white">
                {currentSlide?.content?.slice(0, 50) || '智能教育课堂'}
              </h1>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() => setIsMuted(!isMuted)}
                className="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
              >
                {isMuted ? (
                  <VolumeX className="w-5 h-5 text-gray-500" />
                ) : (
                  <Volume2 className="w-5 h-5 text-gray-500" />
                )}
              </button>
              <button
                onClick={togglePresentation}
                className="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
              >
                {isPresenting ? (
                  <Minimize2 className="w-5 h-5 text-gray-500" />
                ) : (
                  <Maximize2 className="w-5 h-5 text-gray-500" />
                )}
              </button>
            </div>
          </header>
        )}

        {/* Slide Viewer */}
        <main className="flex-1 bg-gradient-to-br from-gray-100 dark:from-gray-800 to-gray-200 dark:to-gray-900 flex items-center justify-center p-8">
          {currentSlide ? (
            <div className="max-w-4xl w-full bg-white dark:bg-gray-800 rounded-2xl shadow-2xl p-8 border border-gray-200 dark:border-gray-700">
              {/* Slide Header */}
              <div className="flex items-center justify-between mb-6">
                <span className="text-sm text-gray-500 dark:text-gray-400">
                  第 {currentSlideIndex + 1} / {slides.length} 页
                </span>
                <div className="flex items-center gap-2">
                  <span className="px-3 py-1 rounded-full bg-purple-100 dark:bg-purple-900/30 text-purple-600 dark:text-purple-400 text-xs font-medium">
                    幻灯片
                  </span>
                </div>
              </div>
              
              {/* Slide Content */}
              <div className="prose prose-lg max-w-none">
                <h2 className="text-2xl font-bold text-gray-900 dark:text-white mb-6">
                  {currentSlide.content.split('\n')[0]}
                </h2>
                <div className="text-gray-600 dark:text-gray-300 space-y-3">
                  {currentSlide.content.split('\n').slice(1).map((line, i) => (
                    <p key={i} className={line.startsWith('-') ? 'list-disc ml-4' : ''}>
                      {line.startsWith('-') ? line.slice(2) : line}
                    </p>
                  ))}
                </div>
              </div>

              {/* Progress Bar */}
              <div className="mt-8">
                <div className="h-1 bg-gray-200 dark:bg-gray-700 rounded-full overflow-hidden">
                  <div
                    className="h-full bg-gradient-to-r from-purple-500 to-indigo-500 transition-all duration-500"
                    style={{ width: `${((currentSlideIndex + 1) / slides.length) * 100}%` }}
                  />
                </div>
              </div>
            </div>
          ) : (
            <div className="text-center">
              <div className="w-24 h-24 rounded-full bg-gray-200 dark:bg-gray-700 flex items-center justify-center mx-auto mb-4">
                <BookOpen className="w-12 h-12 text-gray-400" />
              </div>
              <h2 className="text-xl font-semibold text-gray-900 dark:text-white mb-2">
                欢迎来到智能课堂
              </h2>
              <p className="text-gray-500 dark:text-gray-400 mb-6">
                上传文档开始学习之旅
              </p>
              <button
                onClick={loadDefaultLesson}
                disabled={isLoading}
                className="px-6 py-3 bg-gradient-to-r from-purple-500 to-indigo-500 text-white rounded-xl font-medium hover:from-purple-600 hover:to-indigo-600 transition-all shadow-lg shadow-purple-500/25 disabled:opacity-50"
              >
                {isLoading ? (
                  <span className="flex items-center gap-2">
                    <Loader2 className="w-5 h-5 animate-spin" />
                    加载中...
                  </span>
                ) : (
                  '加载演示课程'
                )}
              </button>
            </div>
          )}
        </main>

        {/* Roundtable Controls */}
        {currentSlide && (
          <div className="h-20 bg-white dark:bg-gray-800 border-t border-gray-200 dark:border-gray-700 flex items-center justify-center gap-4 px-6">
            <button
              onClick={prevSlide}
              disabled={currentSlideIndex === 0 || isLoading}
              className="p-3 rounded-xl hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <ChevronLeft className="w-6 h-6 text-gray-600 dark:text-gray-400" />
            </button>
            
            <button
              onClick={slides.length > 0 ? startClassroom : loadDefaultLesson}
              disabled={isLoading}
              className="flex items-center gap-2 px-6 py-3 bg-gradient-to-r from-purple-500 to-indigo-500 text-white rounded-xl font-medium hover:from-purple-600 hover:to-indigo-600 transition-all shadow-lg shadow-purple-500/25 disabled:opacity-50"
            >
              {isLoading ? (
                <>
                  <Loader2 className="w-5 h-5 animate-spin" />
                  处理中...
                </>
              ) : slides.length === 0 ? (
                <>
                  <Sparkles className="w-5 h-5" />
                  加载课程
                </>
              ) : isPlaying ? (
                <>
                  <Pause className="w-5 h-5" />
                  暂停
                </>
              ) : (
                <>
                  <Play className="w-5 h-5" />
                  开始课堂
                </>
              )}
            </button>
            
            <button
              onClick={nextSlide}
              disabled={currentSlideIndex === slides.length - 1 || isLoading}
              className="p-3 rounded-xl hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <ChevronRight className="w-6 h-6 text-gray-600 dark:text-gray-400" />
            </button>
            
            <button
              onClick={() => setCurrentSlideIndex(0)}
              className="p-3 rounded-xl hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
            >
              <RotateCcw className="w-6 h-6 text-gray-600 dark:text-gray-400" />
            </button>
          </div>
        )}
      </div>

      {/* Chat Area */}
      <div
        style={{ width: chatCollapsed ? 0 : chatWidth }}
        className={cn(
          'bg-white/80 dark:bg-gray-900/80 backdrop-blur-xl border-l border-gray-100 dark:border-gray-800 shadow-[-2px_0_24px_rgba(0,0,0,0.02)] flex flex-col shrink-0 z-20 relative overflow-hidden transition-all duration-300',
          isDragging && 'transition-none'
        )}
      >
        {/* Drag Handle */}
        {!chatCollapsed && (
          <div
            onMouseDown={handleDragStart}
            className="absolute left-0 top-0 bottom-0 w-1.5 cursor-col-resize z-50 group hover:bg-purple-400/30 dark:hover:bg-purple-600/30 active:bg-purple-500/40 dark:active:bg-purple-500/40 transition-colors"
          >
            <div className="absolute left-0.5 top-1/2 -translate-y-1/2 w-0.5 h-8 rounded-full bg-gray-300 dark:bg-gray-600 group-hover:bg-purple-400 dark:group-hover:bg-purple-500 transition-colors" />
          </div>
        )}

        <div className={cn('flex flex-col w-full h-full', chatCollapsed && 'hidden')}>
          {/* Tab Header */}
          <div className="h-10 flex items-center gap-1 px-3 mt-3">
            <div className="flex-1 flex bg-gray-100 dark:bg-gray-800 rounded-lg p-1">
              <button
                onClick={() => setActiveTab('lecture')}
                className={cn(
                  'flex-1 flex items-center justify-center gap-1 text-xs py-1.5 rounded-md transition-all',
                  activeTab === 'lecture'
                    ? 'bg-white dark:bg-gray-700 text-gray-900 dark:text-white shadow-sm'
                    : 'text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-200'
                )}
              >
                <BookOpen className="w-3.5 h-3.5" />
                讲义
              </button>
              <button
                onClick={() => setActiveTab('chat')}
                className={cn(
                  'flex-1 flex items-center justify-center gap-1 text-xs py-1.5 rounded-md transition-all relative',
                  activeTab === 'chat'
                    ? 'bg-white dark:bg-gray-700 text-gray-900 dark:text-white shadow-sm'
                    : 'text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-200'
                )}
              >
                <MessageSquare className="w-3.5 h-3.5" />
                讨论
                {messages.length > 0 && (
                  <span className="absolute -top-0.5 -right-0.5 flex h-2 w-2">
                    <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-amber-400 opacity-75" />
                    <span className="relative inline-flex rounded-full h-2 w-2 bg-amber-500" />
                  </span>
                )}
              </button>
            </div>
            <button
              onClick={() => setChatCollapsed(true)}
              className="w-7 h-7 flex items-center justify-center rounded-lg bg-gray-100 dark:bg-gray-800 text-gray-500 dark:text-gray-400 hover:bg-gray-200 dark:hover:bg-gray-700 transition-colors"
            >
              <PanelRightClose className="w-4 h-4" />
            </button>
          </div>

          {/* Chat Content */}
          <div className="flex-1 overflow-y-auto p-3 space-y-3 scrollbar-thin">
            {activeTab === 'lecture' ? (
              <div className="space-y-4">
                {slides.length > 0 ? (
                  slides.map((slide, index) => (
                    <div
                      key={slide.slide_id}
                      className={cn(
                        'p-3 rounded-lg border transition-colors',
                        index === currentSlideIndex
                          ? 'bg-purple-50 dark:bg-purple-900/30 border-purple-200 dark:border-purple-500/50'
                          : 'bg-gray-50 dark:bg-gray-800 border-gray-200 dark:border-gray-700'
                      )}
                    >
                      <div className="flex items-center gap-2 mb-2">
                        <span className={cn(
                          'w-5 h-5 rounded-full flex items-center justify-center text-xs',
                          index === currentSlideIndex
                            ? 'bg-purple-500 text-white'
                            : 'bg-gray-300 dark:bg-gray-600 text-gray-600 dark:text-gray-300'
                        )}>
                          {index + 1}
                        </span>
                        <span className="text-xs font-medium text-gray-500 dark:text-gray-400">幻灯片 {index + 1}</span>
                      </div>
                      <p className="text-sm text-gray-700 dark:text-gray-300 line-clamp-2">
                        {slide.content}
                      </p>
                    </div>
                  ))
                ) : (
                  <div className="text-center py-8 text-gray-400">
                    <BookOpen className="w-12 h-12 mx-auto mb-2 opacity-50" />
                    <p className="text-sm">暂无讲义内容</p>
                  </div>
                )}
              </div>
            ) : (
              <div className="space-y-3">
                {messages.length > 0 ? (
                  messages.filter(shouldShowMessage).map((msg, index) => {
                    const agent = msg.agent_id ? getAgent(msg.agent_id) : null;
                    const isUser = msg.role === 'user';
                    
                    return (
                      <div
                        key={index}
                        className={cn(
                          'flex gap-3',
                          isUser ? 'flex-row-reverse' : ''
                        )}
                      >
                        <div className={cn(
                          'w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0',
                          isUser ? 'bg-blue-500' : agent ? agent.color : 'bg-gray-400'
                        )}>
                          {isUser ? (
                            <User className="w-4 h-4 text-white" />
                          ) : agent?.role === 'teacher' ? (
                            <GraduationCap className="w-4 h-4 text-white" />
                          ) : agent?.role === 'student' ? (
                            <User className="w-4 h-4 text-white" />
                          ) : (
                            <Bot className="w-4 h-4 text-white" />
                          )}
                        </div>
                        <div className={cn(
                          'max-w-[80%]',
                          isUser ? 'text-right' : ''
                        )}>
                          <div className={cn(
                            'text-xs font-medium mb-1',
                            isUser ? 'text-gray-500 dark:text-gray-400' : 'text-gray-600 dark:text-gray-300'
                          )}>
                            {isUser ? '我' : agent?.name || '助教'}
                          </div>
                          <div className={cn(
                            'px-3 py-2 rounded-xl text-sm',
                            isUser
                              ? 'bg-blue-500 text-white rounded-tr-none'
                              : 'bg-gray-100 dark:bg-gray-800 text-gray-700 dark:text-gray-300 rounded-tl-none'
                          )}>
                            {msg.content}
                          </div>
                        </div>
                      </div>
                    );
                  })
                ) : (
                  <div className="text-center py-8 text-gray-400">
                    <MessageSquare className="w-12 h-12 mx-auto mb-2 opacity-50" />
                    <p className="text-sm">开始对话</p>
                    <p className="text-xs mt-1">点击下方输入框发送消息</p>
                  </div>
                )}
                <div ref={chatEndRef} />
              </div>
            )}
          </div>

          {/* Thought Toggle */}
          {activeTab === 'chat' && (
            <div className="px-3 pb-2">
              <button
                onClick={() => setShowThoughts(!showThoughts)}
                className="w-full flex items-center gap-2 text-xs text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-200 transition-colors"
              >
                <Brain className="w-3.5 h-3.5" />
                <span>显示思考过程</span>
                <ChevronDown className={cn('w-3.5 h-3.5 ml-auto transition-transform', showThoughts && 'rotate-180')} />
              </button>
            </div>
          )}

          {/* Input Area */}
          {activeTab === 'chat' && (
            <div className="p-3 border-t border-gray-200 dark:border-gray-700">
              <div className="flex items-center gap-2">
                <button className="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors">
                  <Mic className="w-5 h-5 text-gray-500" />
                </button>
                <input
                  type="text"
                  value={inputValue}
                  onChange={(e) => setInputValue(e.target.value)}
                  onKeyPress={handleKeyPress}
                  placeholder="输入消息..."
                  className="flex-1 px-4 py-2 bg-gray-100 dark:bg-gray-800 border-none rounded-xl text-sm text-gray-900 dark:text-white placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-purple-500/50"
                />
                <button
                  onClick={sendMessage}
                  disabled={!inputValue.trim() || isLoading}
                  className="p-2 bg-purple-500 text-white rounded-lg hover:bg-purple-600 transition-colors disabled:opacity-50"
                >
                  <Send className="w-5 h-5" />
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Expand Button */}
        {chatCollapsed && (
          <button
            onClick={() => setChatCollapsed(false)}
            className="absolute left-0 top-1/2 -translate-y-1/2 -translate-x-1/2 w-8 h-16 bg-white dark:bg-gray-800 rounded-r-lg shadow-lg flex items-center justify-center hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
          >
            <ChevronLeft className="w-5 h-5 text-gray-600 dark:text-gray-400" />
          </button>
        )}
      </div>

      {/* Presentation Overlay */}
      {isPresenting && (
        <div className="fixed top-4 right-4 z-50 flex items-center gap-2">
          <button
            onClick={togglePresentation}
            className="px-4 py-2 bg-black/50 text-white rounded-lg text-sm flex items-center gap-2 hover:bg-black/70 transition-colors"
          >
            <Minimize2 className="w-4 h-4" />
            退出演示
          </button>
        </div>
      )}
    </div>
  );
}