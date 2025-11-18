# ABOUTME: Runs the Make-It-Heavy orchestrator in single-shot mode for ChatSH integration.
# ABOUTME: Accepts a prompt via CLI arguments and prints the synthesized result.

from __future__ import annotations

import argparse
import json
import sys

from orchestrator import TaskOrchestrator


def main() -> int:
    parser = argparse.ArgumentParser(description='Run Make-It-Heavy once with a provided prompt.')
    parser.add_argument('--prompt', required=True, help='User prompt to analyze')
    parser.add_argument('--json', action='store_true', help='Return a JSON wrapper with metadata')
    parser.add_argument('--quiet', action='store_true', help='Suppress agent-level logging')
    parser.add_argument('--agent-models', help='Comma-separated list of models to assign per agent (overrides config)')
    args = parser.parse_args()

    model_overrides = None
    if args.agent_models:
        model_overrides = [slot.strip() for slot in args.agent_models.split(',') if slot.strip()]

    orchestrator = TaskOrchestrator(silent=True, agent_models=model_overrides)
    runtime = getattr(orchestrator, 'runtime', {})
    if not args.quiet:
        mode = runtime.get('mode', 'unknown')
        model = runtime.get('model', 'unknown')
        print(f"[heavy] prompt: {args.prompt}")
        print(f"[heavy] runtime: {mode} ({model}), agents={orchestrator.num_agents}")

    result = orchestrator.orchestrate(args.prompt)

    if not args.quiet:
        for entry in orchestrator.get_agent_results():
            agent_id = entry.get('agent_id', -1)
            status = entry.get('status')
            duration = entry.get('execution_time')
            print(
                f"[heavy] agent {agent_id + 1 if isinstance(agent_id, int) else agent_id}: {status}"
                + (f" ({duration:.2f}s)" if isinstance(duration, (int, float)) else '')
            )
            for event in entry.get('events', []):
                if event.get('event') == 'tool_call':
                    args_preview = json.dumps(event.get('arguments'))[:200]
                    print(f"[heavy]   tool → {event.get('tool')}: args={args_preview}")
                elif event.get('event') == 'tool_result':
                    output = event.get('output')
                    print(f"[heavy]   result ← {event.get('tool')}: {output}")

    if args.json:
        payload = {'prompt': args.prompt, 'result': result}
        print(json.dumps(payload, ensure_ascii=False))
    else:
        print(result)
    return 0


if __name__ == '__main__':
    sys.exit(main())
