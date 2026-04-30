export const MessageTypes = {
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

export const EventSchema = {
  [MessageTypes.AGENT_START]: {
    description: 'Agent开始发言',
    structure: {
      messageId: 'string',
      agentId: 'string',
      agentName: 'string',
      agentAvatar: 'string',
      agentColor: 'string'
    }
  },
  [MessageTypes.AGENT_END]: {
    description: 'Agent发言结束',
    structure: {
      messageId: 'string',
      agentId: 'string'
    }
  },
  [MessageTypes.TEXT_DELTA]: {
    description: '流式文本片段（打字机效果）',
    structure: {
      content: 'string',
      messageId: 'string'
    }
  },
  [MessageTypes.ACTION]: {
    description: '动作指令',
    structure: {
      actionId: 'string',
      actionName: 'string',
      params: 'object',
      agentId: 'string',
      messageId: 'string'
    }
  },
  [MessageTypes.THINKING]: {
    description: '思考过程（不显示给用户）',
    structure: {
      stage: 'string',
      agentId: 'string'
    }
  },
  [MessageTypes.CUE_USER]: {
    description: '提示用户发言',
    structure: {
      fromAgentId: 'string'
    }
  },
  [MessageTypes.FINAL]: {
    description: '最终回复',
    structure: {
      content: 'string',
      agentId: 'string',
      agentName: 'string'
    }
  },
  [MessageTypes.ANSWER]: {
    description: '答案回复',
    structure: {
      content: 'string',
      agentId: 'string',
      agentName: 'string'
    }
  },
  [MessageTypes.TEXT]: {
    description: '普通文本消息',
    structure: {
      content: 'string',
      agentId: 'string',
      agentName: 'string'
    }
  },
  [MessageTypes.ERROR]: {
    description: '错误事件',
    structure: {
      message: 'string'
    }
  },
  [MessageTypes.DONE]: {
    description: '对话完成',
    structure: {
      totalActions: 'number',
      totalAgents: 'number',
      agentHadContent: 'boolean',
      directorState: 'object'
    }
  }
};

export const DisplayTypes = {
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
