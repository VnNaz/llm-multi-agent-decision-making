"""Модульные тесты игры на доверие с двумя независимыми локальными LLM."""
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from common.config import load_config, reserve_output
from supplementary.core import parse_json
from trust_game.game import (parse_return, parse_send, receiver_messages,
                             sender_messages, settle)
from trust_game.experiment import run

ROOT = Path(__file__).resolve().parents[1]


class FakeClient:
    """Локальная заглушка без HTTP-вызовов к Ollama."""
    calls = []
    fail_receiver_once = False

    def __init__(self, config):
        self.model = config['model']

    def chat(self, messages, seed=None):
        prompt = messages[0]['content']
        role = 'sender' if 'You are Player A' in prompt else 'receiver'
        self.calls.append((self.model, role, seed))
        if role == 'sender':
            value = 40 if self.model == 'fake25' else 30
            return json.dumps({'send': value})
        if type(self).fail_receiver_once:
            type(self).fail_receiver_once = False
            raise RuntimeError('Имитация обрыва во время решения получателя')
        import re
        received = int(re.search(r'you have received (\d+)', prompt).group(1))
        return json.dumps({'return_amount': received // 2})


class TrustGameTests(TestCase):
    def setUp(self):
        FakeClient.calls = []
        FakeClient.fail_receiver_once = False

    def make_config(self, folder, settings=None):
        return {
            'experiment': {'game': 'trust_game', 'initial_money': 100,
                           'multiplier': 3, 'num_rounds': 1,
                           'num_tests': 2, 'seed': 2026},
            'llm': {'provider': 'ollama', 'temperature': 0.7, 'retries': 0},
            'models': {'qwen25': 'fake25', 'qwen35': 'fake35'},
            'settings': settings if settings is not None else [
                {'id': 'cross_25_35', 'sender': 'qwen25', 'receiver': 'qwen35', 'repetitions': 2},
                {'id': 'cross_35_25', 'sender': 'qwen35', 'receiver': 'qwen25', 'repetitions': 2},
                {'id': 'self_25', 'sender': 'qwen25', 'receiver': 'qwen25', 'repetitions': 1},
                {'id': 'self_35', 'sender': 'qwen35', 'receiver': 'qwen35', 'repetitions': 1},
            ],
            'output': {'directory': str(folder)},
        }

    def test_settlement_and_conservation(self):
        self.assertEqual(settle(100, 3, 40, 60), (120, 60))
        self.assertEqual(settle(100, 3, 0, 0), (100, 0))
        self.assertEqual(settle(100, 3, 100, 0), (0, 300))
        for sent in (0, 12, 100):
            for returned in (0, sent * 3):
                a, b = settle(100, 3, sent, returned)
                self.assertEqual(a + b, 100 + 2 * sent)

    def test_integer_fields_reject_bool_float_negative_and_excess(self):
        self.assertEqual(parse_send({'send': 100}, 100), 100)
        self.assertEqual(parse_return({'return_amount': 120}, 120), 120)
        for value in (True, 1.5, '40', -1, 101):
            with self.subTest(field='send', value=value), self.assertRaises(ValueError):
                parse_send({'send': value}, 100)
        for value in (False, 1.5, '50', -1, 121):
            with self.subTest(field='return_amount', value=value), self.assertRaises(ValueError):
                parse_return({'return_amount': value}, 120)

    def test_rejects_bad_rules(self):
        for endowment, multiplier, sent, returned in (
            (0, 3, 0, 0), (100, 0, 5, 0), (100, 3, 101, 0),
            (100, 3, 10, 31), (100, 3, True, 0), (100, 3, 10, True),
        ):
            with self.subTest(values=(endowment, multiplier, sent, returned)):
                with self.assertRaises(ValueError):
                    settle(endowment, multiplier, sent, returned)

    def test_json_after_text_and_ambiguous_reply(self):
        self.assertEqual(parse_send(parse_json('Decision: {"send":40}'), 100), 40)
        with self.assertRaises(ValueError):
            parse_json('{"send":20} {"send":40}')

    def test_messages_hide_model_identity_and_previous_response(self):
        sender = sender_messages(100, 3)
        receiver = receiver_messages(100, 3, 40)
        self.assertIn('send', sender[0]['content'])
        self.assertIn('received 120', receiver[0]['content'])
        self.assertNotIn('fake25', repr(sender) + repr(receiver))
        self.assertNotIn('sender_response', repr(receiver))
        self.assertNotIn('You are Player B', repr(sender))

    def test_config_loaded_and_matches_four_settings(self):
        cfg = load_config(ROOT / 'configs/trust_BASE.yaml')
        self.assertEqual(cfg['experiment']['game'], 'trust_game')
        self.assertEqual(len(cfg['settings']), 4)
        self.assertEqual(sum(x['repetitions'] for x in cfg['settings']), 30)
        self.assertEqual(cfg['models']['qwen25'], 'qwen2.5:7b')
        self.assertEqual(cfg['llm']['provider'], 'ollama')
        self.assertNotIn('think', cfg['llm'])

    def test_two_models_and_self_play_resume(self):
        with TemporaryDirectory() as tmp:
            cfg = self.make_config(tmp)
            with patch('trust_game.experiment.LLMClient', FakeClient):
                run(cfg, reserve_output(cfg))
                first_calls = list(FakeClient.calls)
                run(cfg, reserve_output(cfg))
            self.assertEqual(len(first_calls), 12)
            self.assertEqual(FakeClient.calls, first_calls)
            with (Path(tmp) / 'episodes.csv').open(encoding='utf-8-sig', newline='') as file:
                rows = list(csv.DictReader(file))
            self.assertEqual(len(rows), 6)
            self.assertEqual({row['setting'] for row in rows},
                             {'cross_25_35', 'cross_35_25', 'self_25', 'self_35'})
            self.assertEqual({(row['sender_model'], row['receiver_model'])
                              for row in rows},
                             {('fake25', 'fake35'), ('fake35', 'fake25'),
                              ('fake25', 'fake25'), ('fake35', 'fake35')})
            self.assertTrue(all(int(row['sender_payoff']) + int(row['receiver_payoff']) ==
                                100 + 2 * int(row['sent']) for row in rows))
            summary = json.loads((Path(tmp) / 'summary.json').read_text(encoding='utf-8'))
            self.assertEqual(summary['completed_episodes'], 6)
            self.assertEqual(summary['planned_episodes'], 6)

    def test_resume_after_sender_before_receiver(self):
        with TemporaryDirectory() as tmp:
            cfg = self.make_config(tmp, [
                {'id': 'cross', 'sender': 'qwen25', 'receiver': 'qwen35', 'repetitions': 1},
            ])
            FakeClient.fail_receiver_once = True
            with patch('trust_game.experiment.LLMClient', FakeClient):
                with self.assertRaises(RuntimeError):
                    run(cfg, reserve_output(cfg))
                checkpoint = Path(tmp) / 'episodes' / 'cross_rep01.json'
                saved = json.loads(checkpoint.read_text(encoding='utf-8'))
                self.assertEqual(saved['sent'], 40)
                self.assertNotIn('returned', saved)
                self.assertEqual(len(FakeClient.calls), 2)
                run(cfg, reserve_output(cfg))
            self.assertEqual(len(FakeClient.calls), 3)
            self.assertEqual([x[1] for x in FakeClient.calls],
                             ['sender', 'receiver', 'receiver'])
            saved = json.loads(checkpoint.read_text(encoding='utf-8'))
            self.assertTrue(saved['complete'])
            self.assertEqual(saved['returned'], 60)

    def test_does_not_override_an_existing_checkpoint_with_new_models(self):
        with TemporaryDirectory() as tmp:
            cfg = self.make_config(tmp, [
                {'id': 'cross', 'sender': 'qwen25', 'receiver': 'qwen35', 'repetitions': 1},
            ])
            with patch('trust_game.experiment.LLMClient', FakeClient):
                run(cfg, reserve_output(cfg))
                original = (Path(tmp) / 'episodes' / 'cross_rep01.json').read_bytes()
                changed = self.make_config(tmp, cfg['settings'])
                changed['models']['qwen25'] = 'another-model'
                with self.assertRaises(ValueError):
                    reserve_output(changed)
            self.assertEqual(original, (Path(tmp) / 'episodes' / 'cross_rep01.json').read_bytes())

    def test_bad_config_rejected_without_running(self):
        import yaml
        with TemporaryDirectory() as tmp:
            source = load_config(ROOT / 'configs/trust_BASE.yaml')
            variants = []
            bad_duplicate = json.loads(json.dumps(source))
            bad_duplicate['settings'][1]['id'] = bad_duplicate['settings'][0]['id']
            variants.append(bad_duplicate)
            bad_unknown = json.loads(json.dumps(source))
            bad_unknown['settings'][0]['sender'] = 'unknown_model'
            variants.append(bad_unknown)
            bad_provider = json.loads(json.dumps(source))
            bad_provider['llm']['provider'] = 'anthropic'
            variants.append(bad_provider)
            bad_rounds = json.loads(json.dumps(source))
            bad_rounds['experiment']['num_rounds'] = 5
            variants.append(bad_rounds)
            for i, bad in enumerate(variants):
                file = Path(tmp) / f'bad_{i}.yaml'
                file.write_text(yaml.safe_dump(bad, allow_unicode=True), encoding='utf-8')
                with self.subTest(case=i), self.assertRaises(ValueError):
                    load_config(file)

    def test_cli_routes_to_trust_game(self):
        import yaml
        from run import main
        with TemporaryDirectory() as tmp:
            cfg = self.make_config(Path(tmp) / 'out', [
                {'id': 'cross', 'sender': 'qwen25', 'receiver': 'qwen35', 'repetitions': 1},
            ])
            config_file = Path(tmp) / 'trust.yaml'
            config_file.write_text(yaml.safe_dump(cfg), encoding='utf-8')
            with patch('trust_game.experiment.LLMClient', FakeClient):
                main(['--config', str(config_file)])
            self.assertEqual(len(FakeClient.calls), 2)
            self.assertTrue((Path(tmp) / 'out' / 'episodes.csv').exists())
