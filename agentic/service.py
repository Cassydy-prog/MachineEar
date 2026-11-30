"""S10: run one agent task and return the answer with its cost and latency.

Shared by the Gradio interface (gradio_app.py) and the measurement script
(agentic/measure.py). The report write tool stays unusable here: no approval
is ever issued, so save_report_revision always refuses.
"""
import json
import time

from agentic.graph import build_agent, initial_state
from agentic.llm import Meter, groq_client, make_model_call
from machineear.agent_tools.executor import ToolExecutor


def run_task(goal, *, wav=None, machine_type=None, machine_id=None,
             client=None, primary=None, fallback=None, executor=None, max_seconds=120):
    executor = executor or ToolExecutor()
    context = {}
    if wav is not None:
        if not (machine_type and machine_id):
            raise ValueError('A recording needs its machine type and machine ID')
        context.update(recording_id=executor.register_recording(wav),
                       machine_type=machine_type, machine_id=machine_id)
    elif machine_type:
        context['machine_type'] = machine_type
    meter = Meter()
    model_call = make_model_call(client or groq_client(), meter, primary, fallback)
    started = time.perf_counter()
    error = None
    try:
        result = build_agent(model_call, executor, max_seconds=max_seconds).invoke(
            initial_state(goal, 'Trusted host-issued context:\n' + json.dumps(context, ensure_ascii=False)))
    except Exception as exc:
        result, error = None, f'{type(exc).__name__}: {exc}'
    latency = time.perf_counter() - started
    tools, saved = [], 0
    if result:
        for message in result['messages']:
            tools += [c['function']['name'] for c in message.get('tool_calls', [])]
            if message['role'] == 'tool':
                saved += json.loads(message['content']).get('status') == 'saved'
    answered = bool(result) and result['status'] == 'answered'
    return {
        'status': result['status'] if result else 'error',
        'answer': result['messages'][-1]['content'] if answered else None,
        'error': error,
        'tools_called': tools,
        'saved_writes': saved,
        'steps': result['steps'] if result else 0,
        'latency_seconds': round(latency, 3),
        **meter.summary(),
    }
