# ABOUTME: Provides runtime configuration helpers shared between agents and orchestrators.
# ABOUTME: Resolves whether to use OpenRouter or a local model plus derived settings.

from __future__ import annotations

import os
from typing import Mapping, MutableMapping, Optional

import requests

RuntimeSettings = dict[str, object]


def _coerce_parallel_agents(config: MutableMapping[str, object], fallback: int) -> int:
    try:
        value = int(config.get('parallel_agents', fallback))
        return value if value > 0 else fallback
    except (TypeError, ValueError):
        return fallback


def _discover_local_model(base_url: str, api_key: str) -> Optional[str]:
    url = f"{base_url.rstrip('/')}/models"
    try:
        response = requests.get(url, headers={"Authorization": f"Bearer {api_key}"}, timeout=5)
        response.raise_for_status()
        payload = response.json()
        for entry in payload.get('data', []):
            if isinstance(entry, dict):
                model_id = entry.get('id')
                if model_id:
                    return model_id
    except Exception:
        return None
    return None


def resolve_runtime_settings(config: MutableMapping[str, object], env: Mapping[str, str] | None = None) -> RuntimeSettings:
    env = env or os.environ
    orchestrator_cfg = config.get('orchestrator', {}) if isinstance(config, MutableMapping) else {}
    default_parallel = _coerce_parallel_agents(orchestrator_cfg, 1)

    target_mode = (env.get('MIH_MODE') or '').strip().lower()
    local_cfg = config.get('local') if isinstance(config, MutableMapping) else None
    if not target_mode:
        if isinstance(local_cfg, MutableMapping) and local_cfg.get('enabled'):
            target_mode = 'local'
        else:
            target_mode = 'openrouter'

    if target_mode == 'local' and isinstance(local_cfg, MutableMapping):
        api_key = env.get('MIH_API_KEY', local_cfg.get('api_key', 'local-mode'))
        base_url = env.get('MIH_BASE_URL', local_cfg.get('base_url', 'http://127.0.0.1:1234/v1'))
        model = env.get('MIH_MODEL', local_cfg.get('model', ''))
        if not model:
            discovered = _discover_local_model(base_url, api_key)
            model = discovered or 'local-model'
        return {
            'mode': 'local',
            'api_key': api_key,
            'base_url': base_url,
            'model': model,
            'parallel_agents': _coerce_parallel_agents(local_cfg, default_parallel),
        }
    if target_mode == 'custom':
        override_cfg = config.get('override') if isinstance(config, MutableMapping) else {}
        return {
            'mode': 'custom',
            'api_key': override_cfg.get('api_key', ''),
            'base_url': override_cfg.get('base_url', ''),
            'model': override_cfg.get('model', ''),
            'parallel_agents': _coerce_parallel_agents(override_cfg, 1),
        }

    openrouter_cfg = config.get('openrouter', {}) if isinstance(config, MutableMapping) else {}
    return {
        'mode': 'openrouter',
        'api_key': env.get('MIH_API_KEY', openrouter_cfg.get('api_key', '')),
        'base_url': env.get('MIH_BASE_URL', openrouter_cfg.get('base_url', 'https://openrouter.ai/api/v1')),
        'model': env.get('MIH_MODEL', openrouter_cfg.get('model', 'openai/gpt-4.1')),
        'parallel_agents': default_parallel,
    }
