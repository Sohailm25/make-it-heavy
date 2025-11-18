import json
from typing import Any, Callable, Dict, List, Optional

import yaml
from openai import OpenAI
from runtime import resolve_runtime_settings
from tool_fallback import extract_tool_call_from_text
from tools import discover_tools


class OpenRouterAgent:
    def __init__(self, config_path="config.yaml", silent=False, event_logger: Optional[Callable[[Dict[str, Any]], None]] = None, runtime_override: Optional[Dict[str, Any]] = None):
        # Load configuration
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        # Silent mode for orchestrator (suppresses debug output)
        self.silent = silent

        # Resolve runtime mode (OpenRouter vs local shim)
        self.runtime = runtime_override or resolve_runtime_settings(self.config)

        # Initialize OpenAI client with resolved runtime
        self.client = OpenAI(
            base_url=self.runtime['base_url'],
            api_key=self.runtime['api_key']
        )
        
        # Discover tools dynamically
        self.discovered_tools = discover_tools(self.config, silent=self.silent)
        
        # Build OpenRouter tools array
        self.tools = [tool.to_openrouter_schema() for tool in self.discovered_tools.values()]
        
        # Build tool mapping
        self.tool_mapping = {name: tool.execute for name, tool in self.discovered_tools.items()}
        self.event_logger = event_logger

    
    def call_llm(self, messages):
        """Make OpenRouter API call with tools"""
        try:
            response = self.client.chat.completions.create(
                model=self.runtime['model'],
                messages=messages,
                tools=self.tools
            )
            return response
        except Exception as e:
            raise Exception(f"LLM call failed: {str(e)}")
    
    def handle_tool_call(self, tool_call):
        """Handle a tool call and return the result message"""
        try:
            # Extract tool name and arguments
            tool_name = tool_call.function.name
            tool_args = json.loads(tool_call.function.arguments)
            
            # Call appropriate tool from tool_mapping
            if tool_name in self.tool_mapping:
                tool_result = self.tool_mapping[tool_name](**tool_args)
            else:
                tool_result = {"error": f"Unknown tool: {tool_name}"}
            
            # Return tool result message
            return {
                "role": "tool",
                "tool_call_id": tool_call.id,
                "name": tool_name,
                "content": json.dumps(tool_result)
            }
        
        except Exception as e:
            return {
                "role": "tool",
                "tool_call_id": tool_call.id,
                "name": tool_name,
                "content": json.dumps({"error": f"Tool execution failed: {str(e)}"})
            }
    
    def run(self, user_input: str):
        """Run the agent with user input and return conversation content plus events"""
        # Initialize messages with system prompt and user input
        messages = [
            {
                "role": "system",
                "content": self.config['system_prompt']
            },
            {
                "role": "user",
                "content": user_input
            }
        ]
        
        # Track all assistant responses for full content capture
        full_response_content = []
        
        events: List[Dict[str, Any]] = []

        # Implement agentic loop from OpenRouter docs
        max_iterations = self.config.get('agent', {}).get('max_iterations', 10)
        iteration = 0
        
        while iteration < max_iterations:
            iteration += 1
            self._log_event(events, {
                "event": "iteration",
                "iteration": iteration,
                "max_iterations": max_iterations,
            })
            if not self.silent:
                print(f"🔄 Agent iteration {iteration}/{max_iterations}")
            
            # Call LLM
            response = self.call_llm(messages)

            # Add the response to messages
            assistant_message = response.choices[0].message
            tool_calls = assistant_message.tool_calls
            if (not tool_calls or len(tool_calls) == 0) and assistant_message.content:
                fallback_call = extract_tool_call_from_text(assistant_message.content)
                if fallback_call:
                    tool_calls = [fallback_call]
            messages.append({
                "role": "assistant",
                "content": assistant_message.content,
                "tool_calls": tool_calls
            })

            # Capture assistant content for full response
            if assistant_message.content:
                full_response_content.append(assistant_message.content)
            
            # Check if there are tool calls
            if tool_calls:
                if not self.silent:
                    print(f"🔧 Agent making {len(tool_calls)} tool call(s)")
                # Handle each tool call
                task_completed = False
                for tool_call in tool_calls:
                    if not self.silent:
                        print(f"   📞 Calling tool: {tool_call.function.name}")
                    tool_result = self.handle_tool_call(tool_call)
                    messages.append(tool_result)
                    self._log_event(events, {
                        "event": "tool_call",
                        "tool": tool_call.function.name,
                        "arguments": self._safe_arguments(tool_call.function.arguments),
                    })
                    self._log_event(events, {
                        "event": "tool_result",
                        "tool": tool_call.function.name,
                        "output": self._summarize_tool_result(tool_result),
                    })

                    # Check if this was the task completion tool
                    if tool_call.function.name == "mark_task_complete":
                        task_completed = True
                        if not self.silent:
                            print("✅ Task completion tool called - exiting loop")
                        # Return FULL conversation content, not just completion message
                        final_output = "\n\n".join(full_response_content)
                        self._log_event(events, {"event": "completion", "content_preview": final_output[:200]})
                        return {"content": final_output, "events": events}
                
                # If task was completed, we already returned above
                if task_completed:
                    return {
                        "content": "\n\n".join(full_response_content),
                        "events": events,
                    }
            else:
                if not self.silent:
                    print("💭 Agent responded without tool calls - continuing loop")

            # Continue the loop regardless of whether there were tool calls or not

        # If max iterations reached, return whatever content we gathered
        final_content = "\n\n".join(full_response_content) if full_response_content else "Maximum iterations reached. The agent may be stuck in a loop."
        self._log_event(events, {"event": "completion", "content_preview": final_content[:200]})
        return {"content": final_content, "events": events}

    def _log_event(self, events: List[Dict[str, Any]], event: Dict[str, Any]):
        events.append(event)
        if self.event_logger:
            try:
                self.event_logger(event)
            except Exception:
                if not self.silent:
                    print("⚠️ Failed to log agent event")

    def _safe_arguments(self, payload: str) -> Any:
        if not payload:
            return {}
        try:
            return json.loads(payload)
        except Exception:
            return payload

    def _summarize_tool_result(self, result: Dict[str, Any]) -> str:
        content = result.get("content")
        if isinstance(content, str):
            return content[:200]
        if isinstance(content, list):
            return json.dumps(content)[:200]
        return json.dumps(result)[:200]
