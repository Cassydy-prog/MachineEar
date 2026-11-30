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


CSS = """
.gradio-container {background: #f4f6f8 !important; max-width: 1200px !important;}
#hero {background: #16213b; color: #fff; border-radius: 14px; padding: 28px 32px;}
#hero h1 {color: #fff; font-size: 2rem; margin: 0;}
#hero h1 span {color: #5fb3bd;}
#hero p {color: #c8d3e0; margin: 8px 0 0;}
#hero .kicker {color: #5fb3bd; letter-spacing: .18em; font-size: .72rem; font-weight: 700;}
.card {background: #fff !important; border: 1px solid #e3e8ee !important; border-radius: 14px !important; padding: 18px !important;}
.card h3 {color: #16213b; margin: 0 0 6px;}
#ask {background: #2f6f78 !important; color: #fff !important; border: none !important; font-weight: 600;}
#ask:hover {background: #24585f !important;}
#footer {color: #6b7a8c; font-size: .8rem;}
"""

THEME = gr.themes.Soft(primary_hue='cyan', neutral_hue='slate',
                       font=[gr.themes.GoogleFont('Inter'), 'sans-serif'])

with gr.Blocks(title='MachineEar agent') as demo:
    gr.HTML('<div id="hero"><div class="kicker">MACHINEEAR · AGENT</div>'
            '<h1>Machine<span>Ear</span> assistant</h1>'
            '<p>Ask about a fan or pump: the agent analyses the recording and searches the maintenance '
            'manuals, then shows what the answer cost and how long it took.</p></div>')
    with gr.Row(equal_height=False):
        with gr.Column(scale=3, elem_classes='card'):
            gr.Markdown('### 1 · Your request')
            question = gr.Textbox(label='Question', lines=3, show_label=False,
                                  placeholder='Find the fan bearing lubrication instructions and show me the manual pages.')
            with gr.Row():
                machine_type = gr.Radio(['fan', 'pump'], value='fan', label='Machine type')
                machine_id = gr.Dropdown(['id_00', 'id_02', 'id_04', 'id_06'], value='id_00',
                                         label='Trained machine ID (with a recording)')
            wav = gr.Audio(label='Recording (optional WAV)', type='filepath', sources=['upload'])
            submit = gr.Button('Ask the agent', elem_id='ask')
        with gr.Column(scale=4, elem_classes='card'):
            gr.Markdown('### 2 · Answer')
            answer = gr.Markdown('The answer will appear here.')
            gr.Markdown('### 3 · Cost and latency of this task')
            metrics = gr.JSON(label='Metrics', show_label=False)
    gr.Markdown(f'{NOTICE}<br>Primary model `{os.environ.get("GROQ_MODEL", PRIMARY)}` · fallback '
                f'`{os.environ.get("GROQ_FALLBACK_MODEL", FALLBACK)}`', elem_id='footer')
    submit.click(ask, [question, machine_type, machine_id, wav], [answer, metrics])


if __name__ == '__main__':
    demo.queue(default_concurrency_limit=1).launch(
        server_name=os.environ.get('GRADIO_SERVER_NAME', '127.0.0.1'), server_port=7860,
        theme=THEME, css=CSS)
