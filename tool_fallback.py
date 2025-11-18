# ABOUTME: Parses structured tool instructions emitted as plain text when tool calls are unsupported.
# ABOUTME: Provides a bridge so local models without tool metadata can still trigger tools.

from __future__ import annotations

import json
import uuid
from typing import Any, Dict


def extract_tool_call_from_text(content: str) -> Dict[str, Any] | None:
    content = (content or '').strip()
    if not content.startswith('{'):
        return None
    try:
        payload = json.loads(content)
    except json.JSONDecodeError:
        return None

    tool_name = payload.get('tool')
    arguments = payload.get('arguments')
    if not isinstance(tool_name, str) or not isinstance(arguments, dict):
        return None

    return {
        'id': f'fallback-{uuid.uuid4().hex}',
        'type': 'function',
        'function': {
            'name': tool_name,
            'arguments': json.dumps(arguments),
        },
    }
