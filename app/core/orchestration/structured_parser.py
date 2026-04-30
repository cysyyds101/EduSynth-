import json
import re
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from functools import lru_cache

@dataclass
class ParserState:
    buffer: str = ""
    json_started: bool = False
    last_parsed_item_count: int = 0
    last_partial_text_length: int = 0
    is_done: bool = False

@dataclass
class ParsedAction:
    action_id: str
    action_name: str
    params: Dict[str, Any] = field(default_factory=dict)

@dataclass
class ParseResult:
    text_chunks: List[str] = field(default_factory=list)
    actions: List[ParsedAction] = field(default_factory=list)
    is_done: bool = False
    ordered: List[Dict[str, Any]] = field(default_factory=list)

def create_parser_state() -> ParserState:
    return ParserState()

def _repair_json(s: str) -> str:
    if not s:
        return s
    try:
        json.loads(s)
        return s
    except json.JSONDecodeError:
        pass
    
    balance = 0
    result = []
    in_string = False
    escape_next = False
    
    for char in s:
        if escape_next:
            result.append(char)
            escape_next = False
            continue
        
        if char == '\\' and in_string:
            result.append(char)
            escape_next = True
            continue
        
        if char == '"':
            in_string = not in_string
            result.append(char)
            continue
        
        if in_string:
            result.append(char)
            continue
        
        if char == '[':
            balance += 1
        elif char == ']':
            balance -= 1
        
        result.append(char)
    
    while balance > 0:
        result.append(']')
        balance -= 1
    
    return ''.join(result)

def _parse_partial_json(s: str) -> Any:
    if not s:
        return None
    
    try:
        return json.loads(_repair_json(s))
    except json.JSONDecodeError:
        if s.endswith('}') or s.endswith(']'):
            try:
                return json.loads(s)
            except:
                pass
        
        if '[' in s:
            balance = 0
            for i, c in enumerate(s):
                if c == '[':
                    balance += 1
                elif c == ']':
                    balance -= 1
            
            temp = s
            while balance > 0:
                temp += ']'
                balance -= 1
            
            try:
                return json.loads(temp)
            except:
                pass
    
    return None

def parse_structured_chunk(chunk: str, state: ParserState) -> ParseResult:
    result = ParseResult()
    
    if state.is_done:
        return result
    
    state.buffer += chunk
    
    if not state.json_started:
        bracket_pos = state.buffer.find('[')
        if bracket_pos == -1:
            return result
        state.buffer = state.buffer[bracket_pos:]
        state.json_started = True
    
    trimmed = state.buffer.rstrip()
    is_array_closed = trimmed.endswith(']') and len(trimmed) > 1
    
    parsed = None
    try:
        repaired = _repair_json(state.buffer)
        parsed = json.loads(repaired)
    except json.JSONDecodeError:
        try:
            parsed = _parse_partial_json(state.buffer)
        except:
            pass
    
    if not isinstance(parsed, list):
        return result
    
    complete_up_to = len(parsed) if is_array_closed else max(0, len(parsed) - 1)
    
    text_segment_index = 0
    action_segment_index = 0
    for i in range(state.last_parsed_item_count):
        if i < len(parsed):
            item = parsed[i]
            if isinstance(item, dict) and item.get('type') == 'text':
                text_segment_index += 1
            elif isinstance(item, dict) and item.get('type') == 'action':
                action_segment_index += 1
    
    for i in range(state.last_parsed_item_count, complete_up_to):
        item = parsed[i]
        if not isinstance(item, dict):
            continue
        
        if i == state.last_parsed_item_count and state.last_partial_text_length > 0 and item.get('type') == 'text':
            content = item.get('content', '')
            remaining = content[state.last_partial_text_length:]
            if remaining:
                result.text_chunks.append(remaining)
                result.ordered.append({'type': 'text', 'index': len(result.text_chunks) - 1})
            text_segment_index += 1
            state.last_partial_text_length = 0
            continue
        
        if item.get('type') == 'text':
            content = item.get('content', '')
            if content:
                result.text_chunks.append(content)
                result.ordered.append({'type': 'text', 'index': len(result.text_chunks) - 1})
            text_segment_index += 1
        elif item.get('type') == 'action':
            action_id = item.get('action_id', item.get('tool_name', f'action-{id(item)}'))
            action_name = item.get('name', item.get('tool_name', ''))
            params = item.get('params', item.get('parameters', {}))
            
            action = ParsedAction(
                action_id=action_id,
                action_name=action_name,
                params=params
            )
            result.actions.append(action)
            result.ordered.append({'type': 'action', 'index': len(result.actions) - 1})
            action_segment_index += 1
    
    state.last_parsed_item_count = complete_up_to
    
    if not is_array_closed and len(parsed) > complete_up_to:
        last_item = parsed[-1]
        if isinstance(last_item, dict) and last_item.get('type') == 'text':
            content = last_item.get('content', '')
            if len(content) > state.last_partial_text_length:
                result.text_chunks.append(content[state.last_partial_text_length:])
                state.last_partial_text_length = len(content)
    
    if is_array_closed:
        state.is_done = True
        result.is_done = True
        state.last_parsed_item_count = len(parsed)
        state.last_partial_text_length = 0
    
    return result

def finalize_parser(state: ParserState) -> ParseResult:
    result = ParseResult(is_done=True)
    
    if state.is_done:
        return result
    
    content = state.buffer.strip()
    if not content:
        return result
    
    if not state.json_started:
        result.text_chunks.append(content)
        result.ordered.append({'type': 'text', 'index': 0})
    else:
        final_chunk = parse_structured_chunk('', state)
        result.text_chunks.extend(final_chunk.text_chunks)
        result.actions.extend(final_chunk.actions)
        result.ordered.extend(final_chunk.ordered)
        
        if len(result.text_chunks) == 0 and len(result.actions) == 0:
            bracket_pos = content.find('[')
            raw = content[bracket_pos + 1:].strip()
            if raw:
                result.text_chunks.append(raw)
                result.ordered.append({'type': 'text', 'index': 0})
    
    state.is_done = True
    return result