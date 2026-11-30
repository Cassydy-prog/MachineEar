"""S10: simple Gradio interface on top of the MachineEar agent.

Each answer is shown with the model that produced it, whether the fallback
model was used, the number of model calls, tokens, list-price cost and
latency. The interface cannot save reports: no approval is ever issued here.

    python gradio_app.py            # http://127.0.0.1:7860
"""
import os

import gradio as gr

from agentic.llm import FALLBACK, PRIMARY
from agentic.service import run_task

NOTICE = ('Requests, tool definitions and returned manual passages are sent to Groq. '
          'An audio anomaly is not a diagnosed fault; a technician validates every answer.')


def ask(question, machine_type, machine_id, wav_path):
    if not question or not question.strip():
        return 'Enter a question.', {}
    if not os.environ.get('GROQ_API_KEY'):
        return 'GROQ_API_KEY is not set on the server.', {}
    try:
        result = run_task(question.strip(), wav=wav_path or None,
                          machine_type=machine_type or None,
                          machine_id=machine_id if wav_path else None)
    except ValueError as exc:
        return f'Input error: {exc}', {}
    answer = result['answer'] or (
        f'No final answer (status: {result["status"]}). '
        + (result['error'] or 'Do not treat a partial tool result as a report.'))
    metrics = {key: result[key] for key in (
        'status', 'models', 'fallback_used', 'model_calls', 'failed_calls', 'tools_called',
        'input_tokens', 'output_tokens', 'cost_usd', 'latency_seconds')}
    return answer, metrics


with gr.Blocks(title='MachineEar agent') as demo:
    gr.Markdown('# MachineEar agent\n' + NOTICE)
    with gr.Row():
        with gr.Column():
            question = gr.Textbox(label='Question', lines=3,
                                  placeholder='Find the fan bearing lubrication instructions and show me the manual pages.')
            machine_type = gr.Radio(['fan', 'pump'], value='fan', label='Machine type')
            machine_id = gr.Dropdown(['id_00', 'id_02', 'id_04', 'id_06'], value='id_00',
                                     label='Trained machine ID (only used with a recording)')
            wav = gr.Audio(label='Recording (optional WAV)', type='filepath', sources=['upload'])
            submit = gr.Button('Ask the agent', variant='primary')
        with gr.Column():
            answer = gr.Markdown(label='Answer')
            metrics = gr.JSON(label='Cost and latency of this task')
    gr.Markdown(f'Primary model: `{os.environ.get("GROQ_MODEL", PRIMARY)}` · fallback: '
                f'`{os.environ.get("GROQ_FALLBACK_MODEL", FALLBACK)}`')
    submit.click(ask, [question, machine_type, machine_id, wav], [answer, metrics])


if __name__ == '__main__':
    demo.queue(default_concurrency_limit=1).launch(
        server_name=os.environ.get('GRADIO_SERVER_NAME', '127.0.0.1'), server_port=7860)
