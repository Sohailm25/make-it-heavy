# ABOUTME: Provides a tiny helper for constructing microsandbox CLI invocations.
# ABOUTME: Keeps Make-It-Heavy tools decoupled from the actual msb command syntax.

from __future__ import annotations

import os
from typing import List


class MicrosandboxClient:
    def __init__(self, binary: str = 'msb') -> None:
        self.binary = binary

    def build_exec_command(
        self,
        image: str,
        session_dir: str,
        language: str,
        code: str,
        timeout: int = 30,
    ) -> List[str]:
        if not image:
            raise ValueError('image is required')
        session_dir = os.path.abspath(session_dir)
        if language not in {'bash', 'python'}:
            raise ValueError(f'Unsupported language: {language}')

        base_cmd = [
            self.binary,
            'exe',
            image,
            '--volume',
            f'{session_dir}:/session',
            '--workdir',
            '/session',
            '--timeout',
            str(timeout),
        ]

        if language == 'bash':
            return base_cmd + ['--exec', 'bash', '--', '-lc', code]
        return base_cmd + ['--exec', 'python', '--', '-c', code]
