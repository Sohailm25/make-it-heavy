import types

import tools.tavily_tool as tavily_module
from tools.tavily_tool import TavilySearchTool


def test_reports_error_when_key_missing(monkeypatch):
    tool = TavilySearchTool(config={})
    result = tool.execute(query='test')
    assert 'error' in result
    assert 'Tavily API key' in result['error']


def test_returns_simplified_results(monkeypatch):
    tool = TavilySearchTool(config={'tavily': {'api_key': 'key', 'endpoint': 'https://api.tavily.com/search'}})

    class DummyResponse:
        status_code = 200

        def json(self):
            return {
                'answer': '42',
                'results': [
                    {
                        'title': 'Example',
                        'url': 'https://example.com',
                        'content': 'Snippet text'
                    }
                ]
            }

    def fake_post(url, json=None, timeout=None):
        assert json['query'] == 'hello'
        assert json['api_key'] == 'key'
        return DummyResponse()

    monkeypatch.setattr(tavily_module.requests, 'post', fake_post)

    result = tool.execute(query='hello')
    assert result['answer'] == '42'
    assert result['results'][0]['title'] == 'Example'
