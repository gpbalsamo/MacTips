"""Offline tests for the OpenAI-compatible adapter in benchmark_ollama_agent.py.

No model server is contacted: HTTP is mocked.
    python3 -m unittest scripts/test_benchmark_openai_adapter.py
"""
import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import benchmark_ollama_agent as b  # noqa: E402


class OpenAIAdapterTests(unittest.TestCase):
    def test_endpoint_is_loopback_only(self):
        self.assertEqual(b.openai_endpoint('http://127.0.0.1:8080/v1'),
                         'http://127.0.0.1:8080/v1/chat/completions')
        self.assertEqual(b.openai_endpoint('http://localhost:8080/v1/'),
                         'http://localhost:8080/v1/chat/completions')
        for bad in ('https://127.0.0.1:8080/v1', 'http://192.168.1.5:8080/v1',
                    'http://example.com/v1', 'http://0.0.0.0:8080/v1', 'http://127.0.0.1:8080/v1?x=1'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                b.openai_endpoint(bad)

    def test_history_pairs_tool_results_with_call_ids(self):
        history = [
            {'role': 'system', 'content': 'sys'},
            {'role': 'user', 'content': 'q'},
            {'role': 'assistant', 'content': '', 'tool_calls': [
                {'function': {'name': 'grep', 'arguments': {'pattern': 'x'}}},
                {'function': {'name': 'read_file', 'arguments': '{"path": "a"}'}}]},
            {'role': 'tool', 'content': 'grep result'},
            {'role': 'tool', 'content': 'file a'},
            {'role': 'assistant', 'content': '', 'tool_calls': [
                {'function': {'name': 'list_dir', 'arguments': {}}}]},
            {'role': 'tool', 'content': 'listing'},
        ]
        out = b.to_openai_messages(history)
        first = out[2]['tool_calls']
        self.assertEqual([c['id'] for c in first], ['call_1', 'call_2'])
        self.assertEqual(json.loads(first[0]['function']['arguments']), {'pattern': 'x'})
        self.assertEqual(first[1]['function']['arguments'], '{"path": "a"}')   # strings kept
        self.assertEqual([m.get('tool_call_id') for m in out[3:5]], ['call_1', 'call_2'])
        self.assertEqual(out[5]['tool_calls'][0]['id'], 'call_3')
        self.assertEqual(out[6]['tool_call_id'], 'call_3')
        self.assertIsNone(out[2]['content'])

    def test_reply_parsing(self):
        reply = {'choices': [{'message': {'content': None, 'tool_calls': [
            {'id': 'x', 'type': 'function',
             'function': {'name': 'search', 'arguments': '{"text": "tolerance"}'}}]}}]}
        msg = b.from_openai_reply(reply)['message']
        self.assertEqual(msg['content'], '')
        self.assertEqual(msg['tool_calls'],
                         [{'function': {'name': 'search', 'arguments': {'text': 'tolerance'}}}])
        plain = b.from_openai_reply({'choices': [{'message': {'content': '{"stage": "x"}'}}]})
        self.assertIsNone(plain['message']['tool_calls'])

    def test_chat_routes_to_openai_server_with_options(self):
        response = MagicMock()
        response.__enter__.return_value = io.BytesIO(json.dumps(
            {'choices': [{'message': {'content': '{"a": 1}'}}]}).encode())
        opener = MagicMock()
        opener.open.return_value = response
        with patch.object(b, 'OPENAI_URL', 'http://127.0.0.1:8080/v1'), \
             patch.object(b.urllib.request, 'build_opener', return_value=opener):
            out = b.chat('m', [{'role': 'user', 'content': 'hi'}],
                         {'temperature': 0.3, 'seed': 2, 'num_ctx': 16384}, 5, b.FIXED_TOOL_SPECS)
        req = opener.open.call_args.args[0]
        body = json.loads(req.data)
        self.assertEqual(req.full_url, 'http://127.0.0.1:8080/v1/chat/completions')
        self.assertEqual((body['temperature'], body['seed'], body['model']), (0.3, 2, 'm'))
        self.assertNotIn('num_ctx', body)
        self.assertEqual(out['message']['content'], '{"a": 1}')


if __name__ == '__main__':
    unittest.main()
