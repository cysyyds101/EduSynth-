import re
import time
import logging
from typing import List, Dict, Any, Optional, Callable, AsyncGenerator
from dataclasses import asdict

from .types import (
    OrchestratorState,
    StatelessEvent,
    StatelessEventType,
    DirectorState,
    AgentConfig,
    WhiteboardActionRecord,
    AgentTurnSummary,
    StoreState,
    UserProfile,
)
from .structured_parser import (
    ParserState,
    ParseResult,
    ParsedAction,
    parse_structured_chunk,
    finalize_parser,
    create_parser_state,
)
try:
    from app.services.llm_service import llm_service
    LLM_SERVICE_AVAILABLE = True
except ImportError:
    llm_service = None
    LLM_SERVICE_AVAILABLE = False

logger = logging.getLogger(__name__)

AGENT_REGISTRY = {
    "teacher-1": AgentConfig(
        id="teacher-1",
        name="王老师",
        role="teacher",
        persona="专业的计算机科学教师，擅长用简洁易懂的方式解释复杂的概念",
        avatar="👨‍🏫",
        color="#3b82f6",
        allowed_actions=[
            "spotlight", "laser", "wb_open", "wb_close", "wb_draw_text", 
            "wb_draw_shape", "wb_draw_latex", "wb_draw_chart", "wb_draw_table"
        ],
        priority=10,
    ),
    "student-1": AgentConfig(
        id="student-1",
        name="小明",
        role="student",
        persona="勤奋好学的学生，经常提出问题和分享学习心得",
        avatar="👨‍🎓",
        color="#10b981",
        allowed_actions=[],
        priority=5,
    ),
    "assistant-1": AgentConfig(
        id="assistant-1",
        name="小李",
        role="assistant",
        persona="友善的助教，随时准备提供帮助和补充说明",
        avatar="👩‍💼",
        color="#f59e0b",
        allowed_actions=[],
        priority=1,
    ),
}

def get_effective_actions(allowed_actions: List[str], scene_type: Optional[str] = None) -> List[str]:
    return allowed_actions.copy()

def summarize_conversation(messages: List[Dict[str, Any]]) -> str:
    summary = []
    for msg in messages[-5:]:
        role = msg.get("role", "unknown")
        content = msg.get("content", "")[:100]
        summary.append(f"{role}: {content}")
    return "\n".join(summary)

def build_director_prompt(
    agents: List[AgentConfig],
    conversation_summary: str,
    agent_responses: List[AgentTurnSummary],
    turn_count: int,
    discussion_context: Optional[Dict[str, str]] = None,
    trigger_agent_id: Optional[str] = None,
    whiteboard_ledger: Optional[List[WhiteboardActionRecord]] = None,
    user_profile: Optional[UserProfile] = None,
    whiteboard_open: bool = False,
) -> str:
    agent_list = "\n".join([
        f"- {a.name} (id: {a.id}): {a.persona}"
        for a in agents
    ])
    
    return f"""你是课堂协调员，负责决定哪个Agent应该发言。

可用的Agents:
{agent_list}

最近的对话摘要:
{conversation_summary}

当前轮次: {turn_count}

请以JSON格式输出你的决定：
{{
  "nextAgentId": "某个agent的id 或 'USER' 或 'END'",
  "reason": "简短的决定理由"
}}

规则：
1. 如果需要用户发言，nextAgentId设为"USER"
2. 如果结束对话，nextAgentId设为"END"
3. 否则，选择最合适的Agent"""

def parse_director_decision(content: str) -> Dict[str, Any]:
    try:
        if "{" in content:
            match = re.search(r'\{[^{}]*\}', content)
            if match:
                content = match.group(0)
        result = eval(content)
        return result
    except:
        pass
    
    if "USER" in content:
        return {"nextAgentId": "USER", "reason": "用户需要发言"}
    if "END" in content:
        return {"nextAgentId": "END", "reason": "对话结束"}
    
    for agent_id in AGENT_REGISTRY.keys():
        if agent_id in content:
            return {"nextAgentId": agent_id, "reason": "选择了该Agent"}
    
    return {"nextAgentId": "teacher-1", "reason": "默认选择教师"}

def build_structured_prompt(
    agent_config: AgentConfig,
    store_state: StoreState,
    discussion_context: Optional[Dict[str, str]] = None,
    whiteboard_ledger: Optional[List[WhiteboardActionRecord]] = None,
    user_profile: Optional[UserProfile] = None,
    agent_responses: Optional[List[AgentTurnSummary]] = None,
) -> str:
    persona = agent_config.persona or ""
    name = agent_config.name
    
    return f"""你是{name}。{persona}

请以JSON数组格式输出你的响应，格式如下：
[
  {{"type": "text", "content": "你要说的话"}},
  {{"type": "action", "name": "action_name", "params": {{"param1": "value1"}}}}
]

说明：
1. text类型用于自然语言对话
2. action类型用于执行操作
3. 可以混合使用text和action
4. 保持JSON格式正确"""

def resolve_agent(state: OrchestratorState, agent_id: str) -> Optional[AgentConfig]:
    if agent_id in state.agent_config_overrides:
        return state.agent_config_overrides[agent_id]
    return AGENT_REGISTRY.get(agent_id)

async def director_node(
    state: OrchestratorState,
    write_callback: Callable[[StatelessEvent], None],
) -> Dict[str, Any]:
    is_single_agent = len(state.available_agent_ids) <= 1
    
    if state.turn_count >= state.max_turns:
        logger.info(f"[Director] Turn limit reached ({state.turn_count}/{state.max_turns})")
        return {"should_end": True}
    
    if is_single_agent:
        agent_id = state.available_agent_ids[0] or "teacher-1"
        
        if state.turn_count == 0:
            logger.info(f"[Director] Single agent: dispatching {agent_id}")
            write_callback(StatelessEvent(
                type=StatelessEventType.THINKING,
                data={"stage": "agent_loading", "agentId": agent_id}
            ))
            return {"current_agent_id": agent_id, "should_end": False}
        
        logger.info(f"[Director] Single agent: cueing user after {agent_id}")
        write_callback(StatelessEvent(
            type=StatelessEventType.CUE_USER,
            data={"fromAgentId": agent_id}
        ))
        return {"should_end": True}
    
    if state.turn_count == 0 and state.trigger_agent_id:
        trigger_id = state.trigger_agent_id
        if trigger_id in state.available_agent_ids:
            logger.info(f"[Director] First turn: dispatching trigger agent {trigger_id}")
            write_callback(StatelessEvent(
                type=StatelessEventType.THINKING,
                data={"stage": "agent_loading", "agentId": trigger_id}
            ))
            return {"current_agent_id": trigger_id, "should_end": False}
    
    agents = [
        resolve_agent(state, aid)
        for aid in state.available_agent_ids
    ]
    agents = [a for a in agents if a is not None]
    
    if not agents:
        return {"should_end": True}
    
    write_callback(StatelessEvent(
        type=StatelessEventType.THINKING,
        data={"stage": "director"}
    ))
    
    conversation_summary = summarize_conversation(state.messages)
    
    prompt = build_director_prompt(
        agents,
        conversation_summary,
        state.agent_responses,
        state.turn_count,
        state.discussion_context,
        state.trigger_agent_id,
        state.whiteboard_ledger,
        state.user_profile,
        state.store_state.whiteboard_open if state.store_state else False,
    )
    
    try:
        response = llm_service.call_llm(prompt)
        decision = parse_director_decision(response)
        
        next_agent_id = decision.get("nextAgentId")
        
        if next_agent_id == "END" or not next_agent_id:
            logger.info("[Director] Decision: END")
            return {"should_end": True}
        
        if next_agent_id == "USER":
            logger.info("[Director] Decision: cue USER to speak")
            write_callback(StatelessEvent(
                type=StatelessEventType.CUE_USER,
                data={"fromAgentId": state.current_agent_id}
            ))
            return {"should_end": True}
        
        if next_agent_id not in AGENT_REGISTRY and not any(a.id == next_agent_id for a in agents):
            logger.warning(f"[Director] Unknown agent {next_agent_id}, ending")
            return {"should_end": True}
        
        write_callback(StatelessEvent(
            type=StatelessEventType.THINKING,
            data={"stage": "agent_loading", "agentId": next_agent_id}
        ))
        
        logger.info(f"[Director] Decision: dispatch agent {next_agent_id}")
        return {
            "current_agent_id": next_agent_id,
            "should_end": False
        }
    
    except Exception as e:
        logger.error(f"[Director] Error: {e}")
        return {"should_end": True}

async def run_agent_generation(
    state: OrchestratorState,
    agent_id: str,
    write_callback: Callable[[StatelessEvent], None],
) -> Dict[str, Any]:
    agent_config = resolve_agent(state, agent_id)
    if not agent_config:
        raise ValueError(f"Agent not found: {agent_id}")
    
    message_id = f"assistant-{agent_id}-{int(time.time())}"
    
    write_callback(StatelessEvent(
        type=StatelessEventType.AGENT_START,
        data={
            "messageId": message_id,
            "agentId": agent_id,
            "agentName": agent_config.name,
            "agentAvatar": agent_config.avatar,
            "agentColor": agent_config.color,
        }
    ))
    
    current_scene = None
    if state.store_state and state.store_state.current_scene_id:
        for scene in state.store_state.scenes:
            if scene.get("id") == state.store_state.current_scene_id:
                current_scene = scene
                break
    
    scene_type = current_scene.get("type") if current_scene else None
    effective_actions = get_effective_actions(agent_config.allowed_actions, scene_type)
    
    system_prompt = build_structured_prompt(
        agent_config,
        state.store_state,
        state.discussion_context,
        state.whiteboard_ledger,
        state.user_profile,
        state.agent_responses,
    )
    
    parser_state = create_parser_state()
    full_text = ""
    action_count = 0
    whiteboard_actions: List[WhiteboardActionRecord] = []
    
    try:
        user_messages = []
        for msg in state.messages:
            role = msg.get("role")
            content = msg.get("content", "")
            if role == "user":
                user_messages.append(content)
        
        prompt = "\n".join(user_messages[-3:]) if user_messages else "请继续讲课"
        
        async for chunk in llm_service.stream_llm(prompt, system_prompt=system_prompt):
            parse_result = parse_structured_chunk(chunk, parser_state)
            
            emitted_text_count = 0
            
            for entry in parse_result.ordered:
                if entry["type"] == "text":
                    raw_text = parse_result.text_chunks[entry["index"]]
                    if not raw_text:
                        continue
                    text = raw_text.lstrip("> ").strip()
                    if not text:
                        continue
                    full_text += text
                    write_callback(StatelessEvent(
                        type=StatelessEventType.TEXT_DELTA,
                        data={"content": text, "messageId": message_id}
                    ))
                    emitted_text_count += 1
                elif entry["type"] == "action":
                    action = parse_result.actions[entry["index"]]
                    if not action:
                        continue
                    if action.action_name not in effective_actions:
                        logger.warning(f"[AgentGenerate] Agent {agent_config.name} tried disallowed action: {action.action_name}")
                        continue
                    action_count += 1
                    
                    if action.action_name.startswith("wb_"):
                        whiteboard_actions.append(WhiteboardActionRecord(
                            action_name=action.action_name,
                            agent_id=agent_id,
                            agent_name=agent_config.name,
                            params=action.params,
                        ))
                    
                    write_callback(StatelessEvent(
                        type=StatelessEventType.ACTION,
                        data={
                            "actionId": action.action_id,
                            "actionName": action.action_name,
                            "params": action.params,
                            "agentId": agent_id,
                            "messageId": message_id,
                        }
                    ))
            
            for i in range(emitted_text_count, len(parse_result.text_chunks)):
                raw_text = parse_result.text_chunks[i]
                if not raw_text:
                    continue
                text = raw_text.lstrip("> ").strip()
                if not text:
                    continue
                full_text += text
                write_callback(StatelessEvent(
                    type=StatelessEventType.TEXT_DELTA,
                    data={"content": text, "messageId": message_id}
                ))
        
        final_result = finalize_parser(parser_state)
        for entry in final_result.ordered:
            if entry["type"] == "text":
                raw_text = final_result.text_chunks[entry["index"]]
                if not raw_text:
                    continue
                text = raw_text.lstrip("> ").strip()
                if not text:
                    continue
                full_text += text
                write_callback(StatelessEvent(
                    type=StatelessEventType.TEXT_DELTA,
                    data={"content": text, "messageId": message_id}
                ))
    
    except Exception as e:
        logger.error(f"[AgentGenerate] Error for {agent_config.name}: {e}")
        write_callback(StatelessEvent(
            type=StatelessEventType.ERROR,
            data={"message": str(e)}
        ))
    
    write_callback(StatelessEvent(
        type=StatelessEventType.AGENT_END,
        data={"messageId": message_id, "agentId": agent_id}
    ))
    
    return {
        "content_preview": full_text[:300],
        "action_count": action_count,
        "whiteboard_actions": whiteboard_actions,
    }

async def agent_generate_node(
    state: OrchestratorState,
    write_callback: Callable[[StatelessEvent], None],
) -> Dict[str, Any]:
    agent_id = state.current_agent_id
    if not agent_id:
        return {"should_end": True}
    
    agent_config = resolve_agent(state, agent_id)
    result = await run_agent_generation(state, agent_id, write_callback)
    
    if not result.get("content_preview") and result.get("action_count", 0) == 0:
        logger.warning(f"[AgentGenerate] Agent {agent_config.name if agent_config else agent_id} produced empty response")
    
    return {
        "turn_count": state.turn_count + 1,
        "total_actions": state.total_actions + result.get("action_count", 0),
        "agent_responses": [
            AgentTurnSummary(
                agent_id=agent_id,
                agent_name=agent_config.name if agent_config else agent_id,
                content_preview=result.get("content_preview", ""),
                action_count=result.get("action_count", 0),
                whiteboard_actions=result.get("whiteboard_actions", []),
            )
        ],
        "whiteboard_ledger": result.get("whiteboard_actions", []),
        "current_agent_id": None,
    }

async def stateless_generate(
    request: Dict[str, Any],
) -> AsyncGenerator[Dict[str, Any], None]:
    logger.info(f"[StatelessGenerate] Starting orchestration for agents: {request.get('config', {}).get('agentIds', [])}")
    
    try:
        config = request.get("config", {})
        director_state_data = request.get("directorState", {})
        
        director_state = DirectorState(
            turn_count=director_state_data.get("turnCount", 0),
            agent_responses=director_state_data.get("agentResponses", []),
            whiteboard_ledger=director_state_data.get("whiteboardLedger", []),
        )
        
        store_state_dict = request.get("storeState", {})
        store_state = StoreState(
            stage=store_state_dict.get("stage"),
            scenes=store_state_dict.get("scenes", []),
            current_scene_id=store_state_dict.get("currentSceneId"),
            mode=store_state_dict.get("mode", "autonomous"),
            whiteboard_open=store_state_dict.get("whiteboardOpen", False),
        )
        
        discussion_context = None
        if config.get("discussionTopic"):
            discussion_context = {
                "topic": config["discussionTopic"],
                "prompt": config.get("discussionPrompt", ""),
            }
        
        state = OrchestratorState(
            messages=request.get("messages", []),
            store_state=store_state,
            available_agent_ids=config.get("agentIds", ["teacher-1"]),
            max_turns=director_state.turn_count + 1,
            thinking_config=request.get("thinkingConfig") or request.get("thinking"),
            discussion_context=discussion_context,
            trigger_agent_id=config.get("triggerAgentId"),
            user_profile=UserProfile(**request.get("userProfile", {})) if request.get("userProfile") else None,
            turn_count=director_state.turn_count,
            agent_responses=director_state.agent_responses,
            whiteboard_ledger=director_state.whiteboard_ledger,
        )
        
        event_queue: List[StatelessEvent] = []
        
        def write_callback(event: StatelessEvent):
            event_queue.append(event)
        
        total_actions = 0
        total_agents = 0
        agent_had_content = False
        
        director_result = await director_node(state, write_callback)
        for event in event_queue:
            yield asdict(event)
        event_queue.clear()
        
        if not director_result.get("should_end"):
            state.current_agent_id = director_result.get("current_agent_id")
            
            if state.current_agent_id:
                total_agents += 1
                generate_result = await agent_generate_node(state, write_callback)
                
                for event in event_queue:
                    yield asdict(event)
                event_queue.clear()
                
                state.turn_count = generate_result.get("turn_count", state.turn_count)
                state.total_actions = generate_result.get("total_actions", 0)
                state.agent_responses.extend(generate_result.get("agent_responses", []))
                state.whiteboard_ledger.extend(generate_result.get("whiteboard_ledger", []))
                
                if generate_result.get("agent_responses"):
                    last_response = generate_result["agent_responses"][-1]
                    if last_response.content_preview or last_response.action_count > 0:
                        agent_had_content = True
                    total_actions = last_response.action_count
        
        updated_director_state = DirectorState(
            turn_count=state.turn_count,
            agent_responses=state.agent_responses,
            whiteboard_ledger=state.whiteboard_ledger,
        )
        
        yield {
            "type": "done",
            "data": {
                "totalActions": total_actions,
                "totalAgents": total_agents,
                "agentHadContent": agent_had_content,
                "directorState": {
                    "turnCount": updated_director_state.turn_count,
                    "agentResponses": updated_director_state.agent_responses,
                    "whiteboardLedger": updated_director_state.whiteboard_ledger,
                },
            }
        }
        
        logger.info(f"[StatelessGenerate] Completed. Agents: {total_agents}, Actions: {total_actions}")
    
    except Exception as e:
        logger.error(f"[StatelessGenerate] Error: {e}")
        yield {
            "type": "error",
            "data": {"message": str(e)}
        }