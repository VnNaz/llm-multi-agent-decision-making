"""Модульные проверки дополнительной ультимативной игры."""
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from common.config import load_config, reserve_output
from supplementary.core import parse_json
from ultimatum.game import parse_accept, parse_offer, proposer_messages, responder_messages, settle
from ultimatum.experiment import run


class FakeClient:
    calls = 0

    def __init__(self, _):
        pass

    def chat(self, messages, seed=None):
        FakeClient.calls += 1
        text = messages[0]['content']
        if 'You are the proposer' in text:
            stake = 10 if 'total endowment of 10.' in text else 100
            return json.dumps({'offer': stake // 2})
        return '{"accept":true}'


class UltimatumTests(TestCase):
    def test_payoff_rules(self):
        self.assertEqual(settle(100, 30, True), (70, 30))
        self.assertEqual(settle(100, 30, False), (0, 0))
        self.assertEqual(settle(10, 0, True), (10, 0))

    def test_offer_rejects_bool_float_and_overbudget(self):
        for value in (True, 1.5, 101, -1, '10'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_offer({'offer': value}, 100)

    def test_accept_requires_json_boolean(self):
        self.assertIs(parse_accept({'accept': True}), True)
        with self.assertRaises(ValueError):
            parse_accept({'accept': 'true'})

    def test_extracts_one_object_after_text(self):
        self.assertEqual(parse_offer(parse_json('I choose: {"offer":40}'), 100), 40)
        with self.assertRaises(ValueError):
            parse_json('{"offer":1} {"offer":2}')

    def test_responder_observes_offer_but_not_private_reasoning(self):
        msg = responder_messages(100, 20)
        self.assertIn('offers you 20', msg[0]['content'])
        self.assertNotIn('proposer_response', repr(msg))
        self.assertIn('Submit your offer', proposer_messages(10)[1]['content'])

    def test_offline_experiment_and_resume(self):
        with TemporaryDirectory() as tmp:
            cfg = {'experiment': {'game':'ultimatum', 'stakes':[10],
                   'fixed_offer_percent':[10], 'num_rounds':1, 'num_tests':2, 'seed':2026},
                   'llm': {'provider':'ollama', 'model':'fake', 'retries':0},
                   'output': {'directory':tmp}}
            FakeClient.calls = 0
            with patch('ultimatum.experiment.LLMClient', FakeClient):
                run(cfg, reserve_output(cfg))
                first_calls = FakeClient.calls
                run(cfg, reserve_output(cfg))
            self.assertEqual(first_calls, 6)
            self.assertEqual(FakeClient.calls, 6)
            with (Path(tmp)/'episodes.csv').open(encoding='utf-8-sig', newline='') as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 4)
            summary = json.loads((Path(tmp)/'summary.json').read_text(encoding='utf-8'))
            self.assertEqual(summary['completed_episodes'], 4)
            self.assertEqual(summary['natural_mean_offer_percent'], 50)
            self.assertEqual(summary['fixed_acceptance_by_percent']['10'], 1.0)

    def test_example_config_valid(self):
        path = Path(__file__).resolve().parents[1] / 'configs/ultimatum_qwen25_BASE.yaml'
        cfg = load_config(path)
        self.assertEqual(cfg['experiment']['game'], 'ultimatum')
        self.assertEqual(cfg['llm']['provider'], 'ollama')
