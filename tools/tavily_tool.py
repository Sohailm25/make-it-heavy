# ABOUTME: Provides a Tavily-powered web search tool for agentic workflows.
# ABOUTME: Calls Tavily's REST API and returns concise search findings.

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

import requests

from .base_tool import BaseTool


class TavilySearchTool(BaseTool):
    def __init__(self, config: dict):
        self.config = config or {}
        tavily_cfg = self.config.get('tavily', {}) if isinstance(self.config, dict) else {}
        self.api_key = os.environ.get('TAVILY_API_KEY') or tavily_cfg.get('api_key')
        self.endpoint = tavily_cfg.get('endpoint', 'https://api.tavily.com/search')
        self.default_depth = tavily_cfg.get('search_depth', 'basic')
        self.default_images = bool(tavily_cfg.get('include_images', False))
        self.default_max_results = tavily_cfg.get('max_results')

    @property
    def name(self) -> str:
        return 'tavily.search'

    @property
    def description(self) -> str:
        return 'Perform a Tavily web search and return curated snippets, optionally including images.'

    @property
    def parameters(self) -> Dict[str, Any]:
        return {
            'type': 'object',
            'properties': {
                'query': {
                    'type': 'string',
                    'description': 'Search query or question to research'
                },
                'search_depth': {
                    'type': 'string',
                    'enum': ['basic', 'advanced'],
                    'description': 'Use advanced for deeper multi-source searches'
                },
                'include_images': {
                    'type': 'boolean',
                    'description': 'Whether to request image URLs along with textual results'
                },
                'max_results': {
                    'type': 'integer',
                    'minimum': 1,
                    'maximum': 10,
                    'description': 'Limit the number of search results Tavily should return'
                }
            },
            'required': ['query']
        }

    def execute(
        self,
        query: str,
        search_depth: Optional[str] = None,
        include_images: Optional[bool] = None,
        max_results: Optional[int] = None
    ) -> Dict[str, Any]:
        if not self.api_key:
            return {'error': 'Tavily API key not configured. Set TAVILY_API_KEY or config.tavily.api_key.'}

        payload: Dict[str, Any] = {
            'api_key': self.api_key,
            'query': query,
            'search_depth': (search_depth or self.default_depth or 'basic'),
            'include_images': self.default_images if include_images is None else include_images,
        }
        final_max = max_results if max_results is not None else self.default_max_results
        if final_max is not None:
            payload['max_results'] = final_max

        try:
            response = requests.post(
                self.endpoint,
                json=payload,
                timeout=20,
            )
            if response.status_code != 200:
                return {'error': f'Tavily request failed: HTTP {response.status_code}', 'details': response.text}
            data = response.json()
        except Exception as exc:
            return {'error': f'Tavily request error: {exc}'}

        return {
            'answer': data.get('answer') or data.get('summary'),
            'results': self._simplify_results(data.get('results', [])),
            'images': data.get('images') if payload['include_images'] else None,
        }

    @staticmethod
    def _simplify_results(results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        simplified: List[Dict[str, Any]] = []
        for item in results:
            simplified.append({
                'title': item.get('title'),
                'url': item.get('url'),
                'snippet': item.get('content') or item.get('snippet'),
                'published': item.get('published_date')
            })
        return simplified
