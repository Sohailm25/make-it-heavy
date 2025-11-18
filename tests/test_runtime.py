import copy
from runtime import resolve_runtime_settings

BASE_CONFIG = {
    'openrouter': {
        'api_key': 'OPENROUTER_KEY',
        'base_url': 'https://openrouter.ai/api/v1',
        'model': 'openai/gpt-4.1'
    },
    'local': {
        'enabled': True,
        'api_key': 'local-mode',
        'base_url': 'http://127.0.0.1:1234/v1',
        'model': 'glm-local',
        'parallel_agents': 2
    },
    'orchestrator': {
        'parallel_agents': 4
    }
}


def test_resolve_prefers_local_when_env_requests():
    env = {'MIH_MODE': 'local'}
    config = copy.deepcopy(BASE_CONFIG)
    result = resolve_runtime_settings(config, env)
    assert result['model'] == 'glm-local'
    assert result['parallel_agents'] == 2
    assert result['base_url'] == 'http://127.0.0.1:1234/v1'


def test_resolve_defaults_to_openrouter():
    env = {}
    config = copy.deepcopy(BASE_CONFIG)
    config['local']['enabled'] = False
    result = resolve_runtime_settings(config, env)
    assert result['model'] == 'openai/gpt-4.1'
    assert result['parallel_agents'] == 4
    assert result['base_url'] == 'https://openrouter.ai/api/v1'
def test_resolve_defaults_to_local_when_enabled():
    env = {}
    config = copy.deepcopy(BASE_CONFIG)
    result = resolve_runtime_settings(config, env)
    assert result['mode'] == 'local'
    assert result['model'] == 'glm-local'
