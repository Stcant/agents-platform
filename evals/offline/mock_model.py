"""Local model endpoint that records requests and replays scripted replies.

Speaks three wire formats: Anthropic Messages (Claude Code), OpenAI chat completions
(OpenCode, `/chat/completions`) and OpenAI Responses (Codex, `/responses`).

Requests that offer tools are agent-loop calls: each one pops the first scripted step
whose optional "when" / "unless" text matches the request, either
{"tool": name, "args": {...}} or {"text": "..."}. Other requests get a fixed text.
Nothing reaches a real provider.
"""
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class MockModel:
    def __init__(self):
        self.steps, self.requests, self.lock = [], [], threading.Lock()
        mock = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def do_GET(self):
                self._json({"data": [], "has_more": False})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))) or b"{}")
                path = self.path.split("?")[0]
                if path.endswith("/count_tokens"):
                    return self._json({"input_tokens": 1})
                with mock.lock:
                    mock.requests.append(body)
                    step = mock.next_step(body)
                if path.endswith("/chat/completions"):
                    self._chat(body, step)
                elif path.endswith("/responses"):
                    self._responses(body, step)
                else:
                    self._reply(body, step)

            def _json(self, payload):
                data = json.dumps(payload).encode()
                self.send_response(200)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _sse(self, events):
                self.send_response(200)
                self.send_header("content-type", "text/event-stream")
                self.send_header("connection", "close")
                self.end_headers()
                for name, data in events:
                    prefix = f"event: {name}\n" if name else ""
                    self.wfile.write(f"{prefix}data: {json.dumps(data)}\n\n".encode())
                self.wfile.flush()
                self.close_connection = True

            def _chat(self, body, step):
                call_id = f"call_{len(mock.requests)}"
                if "tool" in step:
                    delta = {"role": "assistant", "tool_calls": [{"index": 0, "id": call_id, "type": "function",
                             "function": {"name": step["tool"], "arguments": json.dumps(step["args"])}}]}
                    finish = "tool_calls"
                else:
                    delta, finish = {"role": "assistant", "content": step["text"]}, "stop"
                base = {"id": "c", "object": "chat.completion.chunk", "created": 0, "model": "mock"}
                self._sse([
                    (None, {**base, "choices": [{"index": 0, "delta": delta, "finish_reason": None}]}),
                    (None, {**base, "choices": [{"index": 0, "delta": {}, "finish_reason": finish}],
                            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}),
                ])
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()

            def _responses(self, body, step):
                number = len(mock.requests)
                if "tool" in step:
                    # Codex names a spawned agent at run time: "<agent_id>" stands for the last one.
                    ids = re.findall(r'agent_id\\*":\\*"([^"\\]+)', json.dumps(body))
                    step = {**step, "args": json.loads(json.dumps(step["args"]).replace("<agent_id>", ids[-1] if ids else ""))}
                    item = {"type": "function_call", "id": f"fc_{number}", "call_id": f"call_{number}",
                            "name": step["tool"], "arguments": json.dumps(step["args"]), "status": "completed"}
                    if "namespace" in step:
                        item["namespace"] = step["namespace"]
                elif "custom" in step:   # a freeform tool, such as Codex's apply_patch
                    item = {"type": "custom_tool_call", "id": f"ctc_{number}", "call_id": f"call_{number}",
                            "name": step["custom"], "input": step["input"], "status": "completed"}
                else:
                    item = {"type": "message", "id": f"msg_{number}", "role": "assistant", "status": "completed",
                            "content": [{"type": "output_text", "text": step["text"], "annotations": []}]}
                response = {"id": f"resp_{number}", "object": "response", "model": body.get("model", "mock"),
                            "status": "completed", "output": [item],
                            "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2,
                                      "input_tokens_details": {"cached_tokens": 0},
                                      "output_tokens_details": {"reasoning_tokens": 0}}}
                self._sse([
                    ("response.created", {"type": "response.created", "response": {**response, "status": "in_progress", "output": []}}),
                    ("response.output_item.done", {"type": "response.output_item.done", "output_index": 0, "item": item}),
                    ("response.completed", {"type": "response.completed", "response": response}),
                ])

            def _reply(self, body, step):
                if "tool" in step:
                    block = {"type": "tool_use", "id": f"toolu_{len(mock.requests)}", "name": step["tool"], "input": {}}
                    delta = {"type": "input_json_delta", "partial_json": json.dumps(step["args"])}
                    stop = "tool_use"
                else:
                    block, delta, stop = {"type": "text", "text": ""}, {"type": "text_delta", "text": step["text"]}, "end_turn"
                message = {"id": "msg_mock", "type": "message", "role": "assistant", "model": body.get("model", "mock"),
                           "content": [], "stop_reason": None, "stop_sequence": None,
                           "usage": {"input_tokens": 1, "output_tokens": 1}}
                if not body.get("stream"):
                    content = dict(block, input=step["args"]) if "tool" in step else {"type": "text", "text": step["text"]}
                    return self._json({**message, "content": [content], "stop_reason": stop})
                events = [
                    ("message_start", {"type": "message_start", "message": message}),
                    ("content_block_start", {"type": "content_block_start", "index": 0, "content_block": block}),
                    ("content_block_delta", {"type": "content_block_delta", "index": 0, "delta": delta}),
                    ("content_block_stop", {"type": "content_block_stop", "index": 0}),
                    ("message_delta", {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None},
                                       "usage": {"output_tokens": 1}}),
                    ("message_stop", {"type": "message_stop"}),
                ]
                self._sse(events)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def next_step(self, body):
        if not body.get("tools"):
            return {"text": "ok"}
        text = json.dumps(body)
        for index, step in enumerate(self.steps):
            if step.get("when", "") in text and not (step.get("unless") and step["unless"] in text):
                return self.steps.pop(index)
        return {"text": "ok"}

    def script(self, steps):
        with self.lock:
            self.steps, self.requests = list(steps), []

    def agent_calls(self):
        return [body for body in self.requests if body.get("tools")]
