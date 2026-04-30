import asyncio
from typing import List, Dict, Any, Generator
from .director import stateless_generate as async_stateless_generate

def stateless_generate_sync(
    request: Dict[str, Any],
) -> Generator[Dict[str, Any], None, None]:
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    async def _run():
        events = []
        try:
            async for event in async_stateless_generate(request):
                events.append(event)
        except Exception as e:
            events.append({
                "type": "error",
                "data": {"message": str(e)}
            })
        return events
    
    events = loop.run_until_complete(_run())
    
    for event in events:
        yield event
    
    loop.close()
