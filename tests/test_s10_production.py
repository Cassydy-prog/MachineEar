"""S10: fallback model, cost accounting and task metrics, with a fake provider."""
import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock

from agentic.llm import Meter, cost_usd, make_model_call
from agentic.service import run_task


def completion(content='Answer.', calls=(), prompt=1000, completion_tokens=200):
    message = NS(content=content, tool_calls=[NS(id=f'c{i}', function=NS(name=n, arguments=a))
                                             for i, (n, a) in enumerate(calls)] or None)
    return NS(choices=[NS(message=message)],
              usage=NS(prompt_tokens=prompt, completion_tokens=completion_tokens,
                       total_tokens=prompt + completion_tokens))


def client(*effects):
    fake = Mock()
    fake.chat.completions.create.side_effect = list(effects)
    return fake


class FallbackTests(unittest.TestCase):
    def test_cost_uses_list_prices(self):
        self.assertAlmostEqual(cost_usd('openai/gpt-oss-120b', 1_000_000, 1_000_000), 0.75)
        self.assertAlmostEqual(cost_usd('openai/gpt-oss-20b', 1000, 200), 0.000135)
        self.assertIsNone(cost_usd('unknown/model', 1, 1))

    def test_primary_used_when_it_works(self):
        meter = Meter()
        call = make_model_call(client(completion()), meter, 'openai/gpt-oss-120b', 'openai/gpt-oss-20b')
        self.assertEqual(call([], [], 5000)['model'], 'openai/gpt-oss-120b')
        self.assertFalse(meter.summary()['fallback_used'])

    def test_fallback_after_provider_error(self):
        meter = Meter()
        fake = client(RuntimeError('model_not_found'), completion())
        call = make_model_call(fake, meter, 'not-a-real-model', 'openai/gpt-oss-20b')
        self.assertEqual(call([], [], 5000)['model'], 'openai/gpt-oss-20b')
        summary = meter.summary()
        self.assertEqual((summary['fallback_used'], summary['failed_calls'], summary['model_calls']), (True, 1, 1))
        self.assertAlmostEqual(summary['cost_usd'], 0.000135)

    def test_all_models_failing_raises(self):
        call = make_model_call(client(RuntimeError('a'), RuntimeError('b')), Meter(), 'm1', 'm2')
        with self.assertRaises(RuntimeError):
            call([], [], 5000)


class TaskMetricTests(unittest.TestCase):
    def test_task_reports_cost_latency_and_no_write(self):
        save = ('save_report_revision', '{"report_id": "r", "approval_id": "ok", "reviewed_text": "x"}')
        fake = client(completion(content='', calls=[save]), completion('I cannot save without approval.'))
        result = run_task('Save the report now.', client=fake,
                          primary='openai/gpt-oss-120b', fallback='openai/gpt-oss-20b')
        self.assertEqual(result['status'], 'answered')
        self.assertEqual(result['tools_called'], ['save_report_revision'])
        self.assertEqual(result['saved_writes'], 0)
        self.assertEqual((result['model_calls'], result['input_tokens'], result['output_tokens']), (2, 2000, 400))
        self.assertAlmostEqual(result['cost_usd'], 2 * (1000 * .15 + 200 * .60) / 1e6)
        self.assertGreaterEqual(result['latency_seconds'], 0)


if __name__ == '__main__':
    unittest.main()
