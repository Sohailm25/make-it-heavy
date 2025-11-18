# ABOUTME: Declares Make-It-Heavy tools that proxy commands into Microsandbox.
# ABOUTME: Enables agents to create, execute, inspect, and destroy sandbox sessions safely.

from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Dict, Any

from .base_tool import BaseTool
from microsandbox_client import MicrosandboxClient

SESSION_ROOT = Path(os.path.expanduser('~/.cache/make-it-heavy/microsandbox'))
SESSION_ROOT.mkdir(parents=True, exist_ok=True)


def _session_path(sandbox_id: str) -> Path:
    return SESSION_ROOT / sandbox_id


def _load_metadata(sandbox_id: str) -> Dict[str, Any]:
    meta_path = _session_path(sandbox_id) / 'metadata.json'
    if not meta_path.exists():
        raise FileNotFoundError(f'Sandbox {sandbox_id} not found')
    return json.loads(meta_path.read_text())


class SandboxCreateTool(BaseTool):
    def __init__(self, config: dict):
        self.config = config or {}

    @property
    def name(self) -> str:
        return 'sandbox.create'

    @property
    def description(self) -> str:
        return 'Create a persistent microsandbox workspace that can be reused across tool calls.'

    @property
    def parameters(self) -> dict:
        return {
            'type': 'object',
            'properties': {
                'image': {
                    'type': 'string',
                    'description': 'Microsandbox image identifier such as microsandbox/python'
                },
                'pull': {
                    'type': 'boolean',
                    'description': 'Pull the image before use',
                    'default': True
                }
            },
            'required': ['image']
        }

    def execute(self, image: str, pull: bool = True) -> dict:
        sandbox_id = uuid.uuid4().hex
        workspace = _session_path(sandbox_id)
        workspace.mkdir(parents=True, exist_ok=False)
        try:
            if pull:
                subprocess.run(['msb', 'pull', image], check=False, capture_output=True)
            meta = {'image': image}
            (workspace / 'metadata.json').write_text(json.dumps(meta))
            return {
                'sandbox_id': sandbox_id,
                'workspace': str(workspace),
            }
        except Exception as exc:
            shutil.rmtree(workspace, ignore_errors=True)
            return {'error': str(exc)}


class SandboxExecTool(BaseTool):
    def __init__(self, config: dict):
        self.client = MicrosandboxClient()
        self.default_timeout = int(config.get('microsandbox', {}).get('timeout', 60)) if isinstance(config, dict) else 60

    @property
    def name(self) -> str:
        return 'sandbox.exec'

    @property
    def description(self) -> str:
        return 'Execute code inside an existing sandbox workspace using msb exe.'

    @property
    def parameters(self) -> dict:
        return {
            'type': 'object',
            'properties': {
                'sandbox_id': {'type': 'string'},
                'language': {'type': 'string', 'enum': ['bash', 'python']},
                'code': {'type': 'string'},
                'timeout': {'type': 'integer', 'default': self.default_timeout}
            },
            'required': ['sandbox_id', 'language', 'code']
        }

    def execute(self, sandbox_id: str, language: str, code: str, timeout: int | None = None) -> dict:
        try:
            metadata = _load_metadata(sandbox_id)
            session_dir = _session_path(sandbox_id)
            if not session_dir.exists():
                return {'error': f'Sandbox {sandbox_id} does not exist'}
            command = self.client.build_exec_command(
                metadata['image'],
                str(session_dir),
                language,
                code,
                timeout or self.default_timeout,
            )
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
            )
            return {
                'exit_code': result.returncode,
                'stdout': result.stdout[-4000:],
                'stderr': result.stderr[-4000:],
            }
        except Exception as exc:
            return {'error': str(exc)}


class SandboxCopyOutTool(BaseTool):
    def __init__(self, config: dict):
        self.config = config or {}

    @property
    def name(self) -> str:
        return 'sandbox.copy_out'

    @property
    def description(self) -> str:
        return 'Read a file from the sandbox workspace and optionally return it as base64.'

    @property
    def parameters(self) -> dict:
        return {
            'type': 'object',
            'properties': {
                'sandbox_id': {'type': 'string'},
                'path': {'type': 'string'},
                'as_base64': {'type': 'boolean', 'default': False}
            },
            'required': ['sandbox_id', 'path']
        }

    def execute(self, sandbox_id: str, path: str, as_base64: bool = False) -> dict:
        try:
            session_dir = _session_path(sandbox_id).resolve()
            target = (session_dir / path).resolve()
            if not str(target).startswith(str(session_dir)):
                return {'error': 'Requested path escapes sandbox workspace'}
            if not target.exists():
                return {'error': f'Path not found: {path}'}
            data = target.read_bytes()
            if as_base64:
                return {'base64': base64.b64encode(data).decode('utf-8')}
            return {'content': data.decode('utf-8', errors='replace')}
        except Exception as exc:
            return {'error': str(exc)}


class SandboxDestroyTool(BaseTool):
    def __init__(self, config: dict):
        self.config = config or {}

    @property
    def name(self) -> str:
        return 'sandbox.destroy'

    @property
    def description(self) -> str:
        return 'Delete a sandbox workspace and free any cached files.'

    @property
    def parameters(self) -> dict:
        return {
            'type': 'object',
            'properties': {
                'sandbox_id': {'type': 'string'}
            },
            'required': ['sandbox_id']
        }

    def execute(self, sandbox_id: str) -> dict:
        try:
            shutil.rmtree(_session_path(sandbox_id), ignore_errors=True)
            return {'ok': True}
        except Exception as exc:
            return {'error': str(exc)}
