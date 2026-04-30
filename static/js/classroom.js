const API_BASE = '/api/v1';

const MessageTypes = {
  AGENT_START: 'AGENT_START',
  AGENT_END: 'AGENT_END',
  TEXT_DELTA: 'TEXT_DELTA',
  ACTION: 'ACTION',
  THINKING: 'THINKING',
  CUE_USER: 'CUE_USER',
  FINAL: 'FINAL',
  ANSWER: 'ANSWER',
  TEXT: 'TEXT',
  ERROR: 'ERROR',
  DONE: 'DONE'
};

const DisplayTypes = {
  VISIBLE: [
    MessageTypes.AGENT_START,
    MessageTypes.TEXT_DELTA,
    MessageTypes.AGENT_END,
    MessageTypes.FINAL,
    MessageTypes.ANSWER,
    MessageTypes.TEXT
  ],
  HIDDEN: [
    MessageTypes.THINKING,
    MessageTypes.ACTION,
    MessageTypes.CUE_USER,
    MessageTypes.DONE
  ]
};

let lessonData = null;
let currentSlideIndex = 0;
let classroomId = null;
let chatHistory = [];
let classState = { slides: [], current_slide_index: 0 };
let pollingInterval = null;
let isPlaying = false;
let currentRole = 'teacher';
let currentStreamingMessageId = null;
let currentStreamingContent = '';
let currentStreamingAgent = null;

const elements = {
    lessonTitle: document.getElementById('lessonTitle'),
    lessonId: document.getElementById('lessonId'),
    prevBtn: document.getElementById('prevBtn'),
    nextBtn: document.getElementById('nextBtn'),
    playBtn: document.getElementById('playBtn'),
    stopBtn: document.getElementById('stopBtn'),
    slideContainer: document.getElementById('slideContainer'),
    uploadPrompt: document.getElementById('uploadPrompt'),
    slideContent: document.getElementById('slideContent'),
    slideNumber: document.getElementById('slideNumber'),
    slideTitle: document.getElementById('slideTitle'),
    bulletPoints: document.getElementById('bulletPoints'),
    slideNotes: document.getElementById('slideNotes'),
    notesContent: document.getElementById('notesContent'),
    chatMessages: document.getElementById('chatMessages'),
    notesContentArea: document.getElementById('notesContentArea'),
    userInput: document.getElementById('userInput'),
    sendBtn: document.getElementById('sendBtn'),
    voiceInputBtn: document.getElementById('voiceInputBtn'),
    voiceOutputBtn: document.getElementById('voiceOutputBtn'),
    loadingOverlay: document.getElementById('loadingOverlay'),
    loadingFill: document.getElementById('loadingFill'),
    lessonFile: document.getElementById('lessonFile'),
    triggerUpload: document.getElementById('triggerUpload'),
    sidebar: document.getElementById('sidebar'),
    sidebarToggle: document.getElementById('sidebarToggle'),
    sidebarToggleMobile: document.getElementById('sidebarToggleMobile'),
    roleSelector: document.getElementById('roleSelector'),
    chatPanel: document.getElementById('chatPanel'),
    chatToggle: document.getElementById('chatToggle'),
    tabChat: document.getElementById('tabChat'),
    tabNotes: document.getElementById('tabNotes'),
    slidesContainer: document.getElementById('slidesContainer'),
    progressFill: document.getElementById('progressFill'),
    progressText: document.getElementById('progressText'),
    agentAvatars: document.getElementById('agentAvatars'),
    speakingIndicator: document.getElementById('speakingIndicator'),
    speakingText: document.getElementById('speakingText'),
    volumeBtn: document.getElementById('volumeBtn'),
    fullscreenBtn: document.getElementById('fullscreenBtn'),
    playbackSpeed: document.getElementById('playbackSpeed'),
    logoText: document.getElementById('logoText'),
    uploadText: document.getElementById('uploadText')
};

function showLoading(text = '处理中...') {
    const loadingContent = elements.loadingOverlay.querySelector('p');
    if (loadingContent) {
        loadingContent.textContent = text;
    }
    elements.loadingOverlay.style.display = 'flex';
}

function hideLoading() {
    elements.loadingOverlay.style.display = 'none';
}

function updateProgress(current, total) {
    const percent = total > 0 ? (current / total) * 100 : 0;
    if (elements.progressFill) {
        elements.progressFill.style.width = `${percent}%`;
    }
    if (elements.progressText) {
        elements.progressText.textContent = `${current}/${total}`;
    }
}

function toUiMessage(raw) {
    if (raw && raw.message_type) return raw;
    const role = raw && raw.role ? raw.role : 'system';
    const messageType = role === 'assistant' ? 'teacher' : role;
    const senderName = role === 'assistant' ? '教师' : role === 'user' ? '我' : '系统';
    return {
        message_type: messageType,
        sender: { name: senderName },
        content: raw && raw.content ? raw.content : ''
    };
}

function addMessage(messageData) {
    if (!messageData) return;
    
    const msg = toUiMessage(messageData);
    
    if (!shouldShowMessage(msg)) {
        return;
    }

    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${msg.message_type}`;

    let avatarClass = msg.message_type;
    let avatarIcon = '';
    if (msg.message_type === 'teacher') avatarIcon = '👨‍🏫';
    else if (msg.message_type === 'student') avatarIcon = '👨‍🎓';
    else if (msg.message_type === 'user') avatarIcon = '👤';
    else avatarIcon = '🤖';

    const cleanContent = extractContentFromJson(msg.content || '');
    
    const escapedContent = cleanContent
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/\n/g, '<br>');

    const contentHtml = `<div class="message-text">${escapedContent || '暂无内容'}</div>`;

    messageDiv.innerHTML = `
        <div class="avatar ${avatarClass}">${avatarIcon}</div>
        <div class="message-content">
            <div class="sender-name">${(msg.sender && msg.sender.name) || '系统'}</div>
            ${contentHtml}
        </div>
    `;

    elements.chatMessages.appendChild(messageDiv);
    elements.chatMessages.scrollTop = elements.chatMessages.scrollHeight;
}

function filterSlideContent(content) {
    if (!content) return [];
    
    const lines = String(content).split(/\n+/).filter(Boolean);
    
    const filteredLines = lines.filter(line => {
        line = line.trim();
        
        if (!line || line.length < 2) return false;
        
        const patternsToHide = [
            /^\*\*Task:\*\*/i,
            /^\*\*Language:\*\*/i,
            /^\*\*Action:\*\*/i,
            /^\*\*Thought:\*\*/i,
            /^\*\*Step:\*\*/i,
            /^\*\*Instruction:\*\*/i,
            /^\*\*System:\*\*/i,
            /^\d+\.\s*\*\*Identify/i,
            /^\d+\.\s*\*\*Analyze/i,
            /^Extract key entities/i,
            /^I need to scan/i,
            /^I need to analyze/i,
            /^I will extract/i,
            /^My task is to/i,
            /^I should/i,
            /^Let me/i,
            /^First, /i,
            /^Second, /i,
            /^Third, /i,
            /^Finally, /i,
            /^Now I/i,
            /^I'll /i,
            /^I'm /i,
            /^I am /i,
            /^\s*-\s*\*\*Task:\*\*/i,
            /^\s*-\s*\*\*Language:\*\*/i,
            /^\s*-\s*\*\*Step:\*\*/i,
        ];
        
        for (const pattern of patternsToHide) {
            if (pattern.test(line)) {
                return false;
            }
        }
        
        return true;
    });
    
    return filteredLines.length > 0 ? filteredLines : [];
}

function updateSlide(slide) {
    if (!slide || !lessonData || !Array.isArray(lessonData.slides)) return;

    const total = lessonData.slides.length;
    const shownIndex = currentSlideIndex + 1;
    const slideId = slide.slide_id || shownIndex;

    elements.slideNumber.textContent = `${shownIndex} / ${total}`;
    elements.slideTitle.textContent = slide.title || `Slide ${slideId}`;

    elements.bulletPoints.innerHTML = '';
    const lines = filterSlideContent(slide.content);
    
    if (lines.length > 0) {
        lines.forEach((line) => {
            const li = document.createElement('li');
            li.textContent = line;
            elements.bulletPoints.appendChild(li);
        });
    } else {
        const li = document.createElement('li');
        li.textContent = '暂无内容';
        elements.bulletPoints.appendChild(li);
    }

    if (slide.notes) {
        elements.slideNotes.style.display = 'block';
        const cleanedNotes = extractContentFromJson(slide.notes);
        elements.notesContent.textContent = cleanedNotes;
    } else {
        elements.slideNotes.style.display = 'none';
    }

    updateProgress(shownIndex, total);
    updateSlideList();

    elements.prevBtn.disabled = currentSlideIndex <= 0;
    elements.nextBtn.disabled = currentSlideIndex >= total - 1;
}

function updateSlideList() {
    if (!lessonData || !Array.isArray(lessonData.slides)) {
        elements.slidesContainer.innerHTML = '<div class="empty-slides"><p>暂无幻灯片</p></div>';
        return;
    }

    const slides = lessonData.slides;
    elements.slidesContainer.innerHTML = slides.map((slide, index) => `
        <div class="slide-item ${index === currentSlideIndex ? 'active' : ''}" data-index="${index}">
            <div class="slide-thumbnail">${index + 1}</div>
            <div class="slide-info">
                <div class="slide-title-text">${slide.title || `Slide ${index + 1}`}</div>
                <div class="slide-number-text">${index + 1}/${slides.length}</div>
            </div>
        </div>
    `).join('');

    document.querySelectorAll('.slide-item').forEach(item => {
        item.addEventListener('click', () => {
            const index = parseInt(item.dataset.index);
            if (index !== currentSlideIndex) {
                navigateSlideTo(index);
            }
        });
    });
}

function updateAgentStatus(agentId, status) {
    const agentAvatar = document.querySelector(`[data-agent="${agentId}"]`);
    if (agentAvatar) {
        const statusElement = agentAvatar.querySelector('.agent-status');
        if (statusElement) {
            statusElement.className = `agent-status ${status}`;
        }
    }
}

function showAgentSpeaking(agentName, text) {
    elements.speakingText.textContent = `${agentName}: ${text}`;
    elements.speakingIndicator.style.display = 'flex';
    updateAgentStatus('teacher', 'speaking');
}

function hideAgentSpeaking() {
    elements.speakingIndicator.style.display = 'none';
    updateAgentStatus('teacher', 'offline');
}

function buildStatePayload(index) {
    return {
        slides: (lessonData && Array.isArray(lessonData.slides)) ? lessonData.slides : [],
        current_slide_index: index
    };
}

function shouldShowMessage(msg) {
    const msgType = msg.type;
    
    if (msgType) {
        const upperType = msgType.toUpperCase();
        
        if (DisplayTypes.HIDDEN.includes(upperType)) {
            return false;
        }
        
        if (DisplayTypes.VISIBLE.includes(upperType)) {
            return true;
        }
    }
    
    if (!msgType) {
        const messageType = msg.message_type || msg.role;
        if (messageType && ['teacher', 'student', 'assistant', 'user', 'system'].includes(messageType)) {
            return true;
        }
    }
    
    return false;
}

function extractContentFromJson(content) {
    if (!content) return '';
    
    if (typeof content === 'object') {
        if (content.summary) return String(content.summary);
        if (content.content) return String(content.content);
        if (content.text) return String(content.text);
        if (content.answer) return String(content.answer);
        if (content.result) return String(content.result);
        
        let textParts = [];
        for (const key in content) {
            if (content.hasOwnProperty(key)) {
                const value = content[key];
                if (typeof value === 'string' && value.trim()) {
                    textParts.push(`${key}: ${value}`);
                } else if (typeof value === 'number' || typeof value === 'boolean') {
                    textParts.push(`${key}: ${value}`);
                }
            }
        }
        
        return textParts.length > 0 ? textParts.join('\n') : JSON.stringify(content, null, 2);
    }
    
    if (typeof content === 'string') {
        try {
            const parsed = JSON.parse(content);
            if (parsed.summary) return String(parsed.summary);
            if (parsed.content) return String(parsed.content);
            if (parsed.text) return String(parsed.text);
            if (parsed.answer) return String(parsed.answer);
            if (parsed.result) return String(parsed.result);
            
            let textParts = [];
            for (const key in parsed) {
                if (parsed.hasOwnProperty(key)) {
                    const value = parsed[key];
                    if (typeof value === 'string' && value.trim()) {
                        textParts.push(`${key}: ${value}`);
                    } else if (typeof value === 'number' || typeof value === 'boolean') {
                        textParts.push(`${key}: ${value}`);
                    }
                }
            }
            
            return textParts.length > 0 ? textParts.join('\n') : content;
        } catch {
            return content;
        }
    }
    
    return String(content);
}

function applyServerContext(ctx) {
    if (!ctx) return;

    const messages = Array.isArray(ctx.messages) ? ctx.messages : [];
    const state = ctx.state && typeof ctx.state === 'object' ? ctx.state : null;

    if (messages.length > 0) {
        const known = new Set(chatHistory.map((m) => `${m.role || m.message_type}:${m.content}`));
        messages.forEach((m) => {
            if (!shouldShowMessage(m)) {
                return;
            }
            const key = `${m.role || m.message_type}:${m.content}`;
            if (!known.has(key)) addMessage(m);
        });
        chatHistory = messages;
    }

    if (state) {
        classState = state;
        if (Array.isArray(state.slides)) {
            lessonData = { ...(lessonData || {}), slides: state.slides };
        }
        if (state.current_slide && typeof state.current_slide.index === 'number') {
            currentSlideIndex = state.current_slide.index;
        } else if (typeof state.current_slide_index === 'number') {
            currentSlideIndex = state.current_slide_index;
        }
        if (lessonData && lessonData.slides && lessonData.slides[currentSlideIndex]) {
            updateSlide(lessonData.slides[currentSlideIndex]);
        }
    }
}

async function checkParsingStatus() {
    if (!classroomId) return;
    
    try {
        const response = await fetch(`${API_BASE}/parsing-status`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ classroom_id: classroomId })
        });
        
        const data = await response.json();
        if (!response.ok) return;
        
        const status = data.data;
        const completed = status.completed || 0;
        const total = status.total || 0;
        
        if (status.status === 'parsing') {
            showLoading(`正在解析文档... (${completed}/${total})`);
            
            const loadResponse = await fetch(`${API_BASE}/load-lesson`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ classroom_id: classroomId })
            });
            
            const loadData = await loadResponse.json();
            if (loadResponse.ok && loadData.data.lessonData) {
                lessonData = loadData.data.lessonData;
                if (lessonData.slides && lessonData.slides[currentSlideIndex]) {
                    updateSlide(lessonData.slides[currentSlideIndex]);
                }
            }
        } else if (status.status === 'completed') {
            clearInterval(pollingInterval);
            pollingInterval = null;
            
            const loadResponse = await fetch(`${API_BASE}/load-lesson`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ classroom_id: classroomId })
            });
            
            const loadData = await loadResponse.json();
            if (loadResponse.ok && loadData.data.lessonData) {
                lessonData = loadData.data.lessonData;
                classState = {
                    slides: lessonData.slides || [],
                    current_slide_index: lessonData.current_slide_index || 0
                };
                
                currentSlideIndex = classState.current_slide_index || 0;
                if (lessonData.slides && lessonData.slides[currentSlideIndex]) {
                    updateSlide(lessonData.slides[currentSlideIndex]);
                }
            }
            
            addMessage({ role: 'system', content: `文档解析完成！共 ${total} 页幻灯片。` });
            hideLoading();
        } else if (status.status === 'error') {
            clearInterval(pollingInterval);
            pollingInterval = null;
            hideLoading();
            addMessage({ role: 'system', content: '后台解析出现错误，但前3页已可用。' });
        }
    } catch (error) {
        console.error('轮询状态错误:', error);
    }
}

async function uploadAndParseLesson() {
    const fileInput = elements.lessonFile;
    if (!fileInput.files || fileInput.files.length === 0) {
        alert('请先选择文件');
        return;
    }

    const file = fileInput.files[0];
    const formData = new FormData();
    formData.append('file', file);

    showLoading('正在解析文档...');

    try {
        const response = await fetch(`${API_BASE}/parse-document`, {
            method: 'POST',
            body: formData
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || '解析失败');
        }

        lessonData = data.data.lessonData;
        classroomId = lessonData.classroom_id;
        const status = data.data.status;
        const total = data.data.total || 0;
        const completed = data.data.completed || 0;

        elements.lessonTitle.textContent = '智能教育课堂';
        elements.lessonId.textContent = `Classroom: ${classroomId || ''}`;
        elements.uploadPrompt.style.display = 'none';
        elements.slideContent.style.display = 'block';

        classState = {
            slides: lessonData.slides || [],
            current_slide_index: lessonData.current_slide_index || 0
        };

        currentSlideIndex = classState.current_slide_index || 0;
        if (lessonData.slides && lessonData.slides[currentSlideIndex]) {
            updateSlide(lessonData.slides[currentSlideIndex]);
        }

        elements.playBtn.disabled = false;
        elements.stopBtn.disabled = false;
        elements.userInput.disabled = false;
        elements.sendBtn.disabled = false;
        elements.playbackSpeed.disabled = false;
        elements.roleSelector.disabled = false;

        if (status === 'parsing' && total > 3) {
            addMessage({ role: 'system', content: `前 ${completed} 页已加载，后台正在解析剩余内容...` });
            showLoading(`正在解析文档... (${completed}/${total})`);
            pollingInterval = setInterval(checkParsingStatus, 2000);
        } else {
            addMessage({ role: 'system', content: '课程加载完成，点击开始课堂。' });
            hideLoading();
        }
    } catch (error) {
        alert('错误: ' + error.message);
        hideLoading();
    }
}

async function startClassroom() {
    if (!lessonData) {
        alert('请先上传课程文档');
        return;
    }

    showLoading('正在启动课堂...');

    try {
        const response = await fetch(`${API_BASE}/start-classroom`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                messages: [],
                state: { slides: lessonData.slides, current_slide_index: 0 }
            })
        });

        const data = await response.json();
        if (!response.ok) {
            throw new Error(data.error || '启动失败');
        }

        applyServerContext(data.data);
        elements.playBtn.disabled = false;
        hideLoading();
    } catch (error) {
        alert('错误: ' + error.message);
        hideLoading();
    }
}

async function navigateSlide(direction) {
    showLoading('加载中...');

    try {
        const endpoint = direction === 'next' ? '/next-slide' : '/prev-slide';
        const currentIndex = typeof currentSlideIndex === 'number' ? currentSlideIndex : 0;
        const response = await fetch(`${API_BASE}${endpoint}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                messages: [],
                state: { slides: lessonData.slides, current_slide_index: currentIndex }
            })
        });

        const data = await response.json();
        if (!response.ok) {
            throw new Error(data.error || '导航失败');
        }

        applyServerContext(data.data);
        hideLoading();
    } catch (error) {
        alert('错误: ' + error.message);
        hideLoading();
    }
}

async function navigateSlideTo(index) {
    if (index < 0 || index >= (lessonData.slides?.length || 0)) return;
    showLoading('加载中...');

    try {
        currentSlideIndex = index;
        if (lessonData.slides && lessonData.slides[currentSlideIndex]) {
            updateSlide(lessonData.slides[currentSlideIndex]);
        }
        hideLoading();
    } catch (error) {
        alert('错误: ' + error.message);
        hideLoading();
    }
}

async function sendUserMessage() {
    const message = elements.userInput.value.trim();
    if (!message) return;

    addMessage({ role: 'user', content: message });
    chatHistory = [...chatHistory, { role: 'user', content: message }];
    elements.userInput.value = '';

    currentStreamingMessageId = null;
    currentStreamingContent = '';
    currentStreamingAgent = null;

    try {
        const response = await fetch(`${API_BASE}/chat`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                role: currentRole,
                messages: [{ role: 'user', content: message }],
                stream: true
            })
        });

        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.error || '发送失败');
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder('utf-8');

        while (true) {
            const { done, value } = await reader.read();
            
            if (done) {
                break;
            }

            const chunk = decoder.decode(value, { stream: true });
            const lines = chunk.split('\n\n');

            for (const line of lines) {
                if (!line.trim()) continue;
                
                if (line.startsWith('data: ')) {
                    const jsonStr = line.slice(6);
                    try {
                        const event = JSON.parse(jsonStr);
                        await handleStreamEvent(event);
                    } catch (e) {
                        console.warn('Failed to parse SSE event:', e);
                    }
                }
            }
        }

        if (currentStreamingMessageId && currentStreamingContent) {
            const finalMsg = {
                role: currentStreamingAgent?.role || 'assistant',
                agent_id: currentStreamingAgent?.id || 'unknown',
                agent_name: currentStreamingAgent?.name || 'AI助手',
                content: currentStreamingContent,
                type: MessageTypes.FINAL
            };
            addMessage(finalMsg);
            chatHistory = [...chatHistory, finalMsg];
        }

        currentStreamingMessageId = null;
        currentStreamingContent = '';
        currentStreamingAgent = null;

    } catch (error) {
        console.error('Error:', error);
        alert('错误: ' + error.message);
        currentStreamingMessageId = null;
        currentStreamingContent = '';
        currentStreamingAgent = null;
    }
}

async function handleStreamEvent(event) {
    const eventType = event.type;

    if (DisplayTypes.HIDDEN.includes(eventType)) {
        return;
    }

    switch (eventType) {
        case MessageTypes.AGENT_START:
            currentStreamingMessageId = event.data?.messageId;
            currentStreamingAgent = {
                id: event.data?.agentId,
                name: event.data?.agentName,
                avatar: event.data?.agentAvatar,
                color: event.data?.agentColor,
                role: 'assistant'
            };
            currentStreamingContent = '';
            break;

        case MessageTypes.TEXT_DELTA:
            if (event.data?.content) {
                currentStreamingContent += event.data.content;
                updateStreamingMessage(currentStreamingContent);
            }
            break;

        case MessageTypes.AGENT_END:
            break;

        case MessageTypes.FINAL:
            if (event.data?.content) {
                addMessage({
                    role: 'assistant',
                    agent_id: event.data.agentId || 'unknown',
                    agent_name: event.data.agentName || 'AI助手',
                    content: event.data.content,
                    type: MessageTypes.FINAL
                });
            }
            break;

        case MessageTypes.ERROR:
            console.error('Stream error:', event.data?.message);
            break;

        case MessageTypes.DONE:
            break;

        default:
            break;
    }
}

function updateStreamingMessage(content) {
    const messagesContainer = elements.chatMessages;
    const lastMessage = messagesContainer.lastElementChild;
    
    if (lastMessage && !lastMessage.classList.contains('user')) {
        const messageText = lastMessage.querySelector('.message-text');
        if (messageText) {
            messageText.innerHTML = content.replace(/\n/g, '<br>');
        }
    } else {
        if (currentStreamingAgent) {
            const messageDiv = document.createElement('div');
            messageDiv.className = `message assistant`;
            
            const avatarIcon = currentStreamingAgent.avatar || '🤖';
            const escapedContent = content
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
                .replace(/\n/g, '<br>');

            messageDiv.innerHTML = `
                <div class="avatar assistant">${avatarIcon}</div>
                <div class="message-content">
                    <div class="sender-name">${currentStreamingAgent.name || 'AI助手'}</div>
                    <div class="message-text">${escapedContent}</div>
                </div>
            `;
            messagesContainer.appendChild(messageDiv);
        }
    }
    
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

function togglePlayback() {
    if (!lessonData) {
        alert('请先上传课程文档');
        return;
    }

    if (isPlaying) {
        stopPlayback();
    } else {
        startPlayback();
    }
}

function startPlayback() {
    isPlaying = true;
    elements.playBtn.innerHTML = `
        <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="6" y="4" width="4" height="16"/>
            <rect x="14" y="4" width="4" height="16"/>
        </svg>
    `;
    updateAgentStatus('teacher', 'speaking');
}

function stopPlayback() {
    isPlaying = false;
    elements.playBtn.innerHTML = `
        <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <polygon points="5 3 19 12 5 21 5 3"/>
        </svg>
    `;
    hideAgentSpeaking();
    updateAgentStatus('teacher', 'offline');
}

function toggleSidebar() {
    elements.sidebar.classList.toggle('collapsed');
}

function toggleChatPanel() {
    elements.chatPanel.classList.toggle('collapsed');
}

function toggleTab(tabName) {
    if (tabName === 'chat') {
        elements.tabChat.classList.add('active');
        elements.tabNotes.classList.remove('active');
        elements.chatMessages.style.display = 'flex';
        elements.notesContentArea.style.display = 'none';
    } else {
        elements.tabNotes.classList.add('active');
        elements.tabChat.classList.remove('active');
        elements.chatMessages.style.display = 'none';
        elements.notesContentArea.style.display = 'block';
    }
}

function toggleFullscreen() {
    if (!document.fullscreenElement) {
        document.documentElement.requestFullscreen();
    } else {
        document.exitFullscreen();
    }
}

function toggleMute() {
    const icon = elements.volumeBtn.querySelector('svg');
    if (icon.querySelector('line')) {
        icon.innerHTML = `
            <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/>
            <line x1="23" x2="16" y1="9" y2="15"/>
            <line x1="16" x2="23" y1="9" y2="15"/>
        `;
    } else {
        icon.innerHTML = `
            <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/>
            <path d="M15.54 8.46a5 5 0 0 1 0 7.07"/>
            <path d="M19.07 4.93a10 10 0 0 1 0 14.14"/>
        `;
    }
}

elements.lessonFile.addEventListener('change', uploadAndParseLesson);

if (elements.triggerUpload) {
    elements.triggerUpload.addEventListener('click', () => {
        elements.lessonFile.click();
    });
}

elements.playBtn.addEventListener('click', togglePlayback);
elements.stopBtn.addEventListener('click', stopPlayback);
elements.prevBtn.addEventListener('click', () => navigateSlide('prev'));
elements.nextBtn.addEventListener('click', () => navigateSlide('next'));

elements.userInput.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') {
        sendUserMessage();
    }
});

elements.sendBtn.addEventListener('click', sendUserMessage);

if (elements.sidebarToggle) {
    elements.sidebarToggle.addEventListener('click', toggleSidebar);
}

if (elements.sidebarToggleMobile) {
    elements.sidebarToggleMobile.addEventListener('click', () => {
        elements.sidebar.classList.toggle('visible');
    });
}

if (elements.chatToggle) {
    elements.chatToggle.addEventListener('click', toggleChatPanel);
}

if (elements.tabChat) {
    elements.tabChat.addEventListener('click', () => toggleTab('chat'));
}

if (elements.tabNotes) {
    elements.tabNotes.addEventListener('click', () => toggleTab('notes'));
}

if (elements.volumeBtn) {
    elements.volumeBtn.addEventListener('click', toggleMute);
}

if (elements.fullscreenBtn) {
    elements.fullscreenBtn.addEventListener('click', toggleFullscreen);
}

if (elements.roleSelector) {
    elements.roleSelector.addEventListener('change', (e) => {
        currentRole = e.target.value;
        console.log('当前角色已切换为:', currentRole);
    });
}