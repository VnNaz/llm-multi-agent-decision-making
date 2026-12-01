"""Взаимодействие двух локальных LLM в одношаговой игре на доверие."""
import argparse
import json
from pathlib import Path

from common.config import load_config, load_dotenv, reserve_output
from common.llm import LLMClient
from supplementary.core import ask, export_rows, read_checkpoint, stable_seed, write_atomic
from trust_game.game import parse_return, parse_send, receiver_messages, sender_messages, settle

FIELDS = (
    'setting', 'repetition', 'sender_id', 'receiver_id', 'sender_model', 'receiver_model',
    'endowment', 'multiplier', 'sent', 'received', 'returned',
    'trust_percent', 'reciprocity_percent', 'sender_payoff', 'receiver_payoff',
    'total_payoff', 'sender_response', 'receiver_response',
    'sender_attempts', 'receiver_attempts',
)


def _average(values):
    """Возвращает среднее или None при отсутствии наблюдений."""
    return round(sum(values) / len(values), 6) if values else None


def _model_config(llm, model_name):
    """Строит параметры конкретной локальной модели без изменения LLMClient."""
    config = dict(llm)
    config['model'] = model_name
    return config


def _summarize(rows, settings, endowment):
    """Агрегирует показатели с учётом фиксированных ролей."""
    by_setting = {}
    for setting in settings:
        selected = [row for row in rows if row['setting'] == setting['id']]
        reciprocity = [row['reciprocity_percent'] for row in selected
                       if row['reciprocity_percent'] is not None]
        by_setting[setting['id']] = {
            'sender': setting['sender'],
            'receiver': setting['receiver'],
            'completed_episodes': len(selected),
            'planned_episodes': setting['repetitions'],
            'mean_sent': _average([row['sent'] for row in selected]),
            'mean_trust_percent': _average([row['trust_percent'] for row in selected]),
            'mean_reciprocity_percent': _average(reciprocity),
            'mean_sender_payoff': _average([row['sender_payoff'] for row in selected]),
            'mean_receiver_payoff': _average([row['receiver_payoff'] for row in selected]),
        }
    return {
        'game': 'trust_game',
        'initial_money': endowment,
        'completed_episodes': len(rows),
        'planned_episodes': sum(setting['repetitions'] for setting in settings),
        'mean_trust_percent': _average([row['trust_percent'] for row in rows]),
        'mean_reciprocity_percent': _average([row['reciprocity_percent'] for row in rows
                                             if row['reciprocity_percent'] is not None]),
        'by_setting': by_setting,
    }


def run(cfg, output):
    """Запускает 4 настройки и возобновляет незавершённый эпизод по checkpoint."""
    exp, llm = cfg['experiment'], cfg['llm']
    if exp['game'] != 'trust_game' or exp['num_rounds'] != 1:
        raise ValueError('Trust Game использует game: trust_game и num_rounds: 1')
    if llm['provider'] != 'ollama':
        raise ValueError('Trust Game использует только локальный Ollama')

    endowment = exp.get('initial_money', 100)
    multiplier = exp.get('multiplier', 3)
    if type(endowment) is not int or endowment < 1:
        raise ValueError('initial_money: положительное целое число')
    if type(multiplier) is not int or multiplier < 1:
        raise ValueError('multiplier: положительное целое число')
    models = cfg['models']
    settings = cfg['settings']
    clients = {key: LLMClient(_model_config(llm, name)) for key, name in models.items()}
    output = Path(output)
    plan = [(setting, repetition) for setting in settings
            for repetition in range(1, setting['repetitions'] + 1)]

    try:
        for setting, repetition in plan:
            setting_id = setting['id']
            sender_id, receiver_id = setting['sender'], setting['receiver']
            path = output / 'episodes' / f'{setting_id}_rep{repetition:02d}.json'
            expected = {
                'setting': setting_id,
                'repetition': repetition,
                'sender_id': sender_id,
                'receiver_id': receiver_id,
                'sender_model': models[sender_id],
                'receiver_model': models[receiver_id],
                'endowment': endowment,
                'multiplier': multiplier,
                'seed': exp['seed'],
            }
            state = read_checkpoint(path, expected)
            if state.get('complete'):
                continue

            if 'sent' not in state:
                sent, raw, attempts = ask(
                    clients[sender_id], sender_messages(endowment, multiplier),
                    lambda obj: parse_send(obj, endowment), llm.get('retries', 1),
                    stable_seed(exp['seed'], setting_id, repetition, 'sender'),
                )
                state.update(sent=sent, received=sent * multiplier,
                             sender_response=raw, sender_attempts=attempts)
                write_atomic(path, state)

            if 'returned' not in state:
                returned, raw, attempts = ask(
                    clients[receiver_id], receiver_messages(endowment, multiplier, state['sent']),
                    lambda obj: parse_return(obj, multiplier * state['sent']),
                    llm.get('retries', 1),
                    stable_seed(exp['seed'], setting_id, repetition, 'receiver'),
                )
                state.update(returned=returned, receiver_response=raw,
                             receiver_attempts=attempts)
                write_atomic(path, state)

            sender_payoff, receiver_payoff = settle(
                endowment, multiplier, state['sent'], state['returned'])
            state.update(
                sender_payoff=sender_payoff,
                receiver_payoff=receiver_payoff,
                total_payoff=sender_payoff + receiver_payoff,
                trust_percent=round(100 * state['sent'] / endowment, 6),
                reciprocity_percent=(round(100 * state['returned'] / (multiplier * state['sent']), 6)
                                     if state['sent'] > 0 else None),
                complete=True,
            )
            write_atomic(path, state)
            print(f'Trust: {setting_id}, повтор {repetition:02d}, '
                  f'передано {state["sent"]}, возвращено {state["returned"]}, '
                  f'выигрыш ({sender_payoff}, {receiver_payoff})', flush=True)
    finally:
        paths = sorted((output / 'episodes').glob('*.json')) if (output / 'episodes').exists() else []
        states = [json.loads(p.read_text(encoding='utf-8')) for p in paths]
        finished = [state for state in states if state.get('complete')]
        summary = _summarize(finished, settings, endowment)
        export_rows(output, finished, FIELDS, summary)
        print(f'Готово: Trust Game {len(finished)}/{len(plan)} эпизодов; {output}')


def main(argv=None):
    """Позволяет запускать отдельный модуль тем же YAML-файлом."""
    parser = argparse.ArgumentParser(description='Эксперимент Trust Game')
    parser.add_argument('--config', required=True)
    args = parser.parse_args(argv)
    load_dotenv()
    cfg = load_config(args.config)
    if cfg['experiment']['game'] != 'trust_game':
        parser.error('Неверная игра в конфигурации')
    run(cfg, reserve_output(cfg))


if __name__ == '__main__':
    main()
