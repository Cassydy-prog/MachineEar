"""S10: Groq model call with a fallback model, latency and cost accounting.

The primary model is tried first. If the provider call fails (unknown model,
rate limit, timeout, server error), the same request is sent once to the
fallback model. Tool execution never happens inside this function, so a
fallback cannot repeat a write.
"""
import os
import time

PRIMARY = 'openai/gpt-oss-120b'
FALLBACK = 'openai/gpt-oss-20b'

# USD per million tokens (input, output), Groq on-demand list prices checked
# 30 November 2026. Update this table if Groq changes its prices.
PRICES = {
    'openai/gpt-oss-120b': (0.15, 0.60),
    'openai/gpt-oss-20b': (0.075, 0.30),
}


def cost_usd(model, input_tokens, output_tokens):
    """Return the list-price cost of one call, or None for an unpriced model."""
    if model not in PRICES:
        return None
    price_in, price_out = PRICES[model]
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000


class Meter:
    """Totals for one task: model calls, fallbacks, tokens, cost and model time."""

    def __init__(self):
        self.calls = []

    def add(self, **entry):
        self.calls.append(entry)

    def summary(self):
        ok = [c for c in self.calls if c['ok']]
        costs = [c['cost_usd'] for c in ok]
        return {
            'model_calls': len(ok),
            'failed_calls': len(self.calls) - len(ok),
            'fallback_used': any(c['model'] != c['requested'] for c in ok),
            'models': sorted({c['model'] for c in ok}),
            'input_tokens': sum(c['input_tokens'] for c in ok),
            'output_tokens': sum(c['output_tokens'] for c in ok),
            'model_seconds': round(sum(c['seconds'] for c in self.calls), 3),
            'cost_usd': None if None in costs else round(sum(costs), 6),
        }


def make_model_call(client, meter, primary=None, fallback=None):
    """Return model_call(messages, schemas, remaining_tokens) for agentic.graph."""
    primary = primary or os.environ.get('GROQ_MODEL', PRIMARY)
    fallback = fallback if fallback is not None else os.environ.get('GROQ_FALLBACK_MODEL', FALLBACK)
    order = [primary] + ([fallback] if fallback and fallback != primary else [])

    def model_call(messages, schemas, remaining_tokens):
        last_error = None
        for model in order:
            started = time.perf_counter()
            try:
                response = client.chat.completions.create(
                    model=model, messages=messages, temperature=0,
                    **({'tools': schemas} if schemas else {}),
                    max_completion_tokens=min(1500, remaining_tokens))
            except Exception as exc:  # provider errors only; tools are not run here
                meter.add(requested=primary, model=model, ok=False, error=type(exc).__name__,
                          seconds=time.perf_counter() - started, input_tokens=0, output_tokens=0, cost_usd=0)
                last_error = exc
                continue
            usage = response.usage
            meter.add(requested=primary, model=model, ok=True, error=None,
                      seconds=time.perf_counter() - started,
                      input_tokens=usage.prompt_tokens, output_tokens=usage.completion_tokens,
                      cost_usd=cost_usd(model, usage.prompt_tokens, usage.completion_tokens))
            message = response.choices[0].message
            return {'content': message.content,
                    'tool_calls': [{'id': c.id, 'name': c.function.name,
                                    'arguments': c.function.arguments} for c in message.tool_calls or []],
                    'total_tokens': usage.total_tokens,
                    'model': model,
                    'usage_details': {'input': usage.prompt_tokens,
                                      'output': usage.completion_tokens,
                                      'total': usage.total_tokens}}
        raise RuntimeError(f'All models failed ({", ".join(order)})') from last_error

    return model_call


def groq_client():
    from openai import OpenAI
    # GROQ_OPENAI_BASE_URL only exists to point tests at a local stand-in.
    return OpenAI(base_url=os.environ.get('GROQ_OPENAI_BASE_URL', 'https://api.groq.com/openai/v1'),
                  api_key=os.environ['GROQ_API_KEY'], timeout=45, max_retries=0)
