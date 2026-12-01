"""Быстрые локальные эксперименты: свободная сделка и фиксированные предложения."""
import argparse
from pathlib import Path

from common.config import load_config, load_dotenv, reserve_output
from common.llm import LLMClient
from supplementary.core import ask, export_rows, read_checkpoint, stable_seed, write_atomic
from ultimatum.game import (parse_accept, parse_offer, proposer_messages,
                            responder_messages, settle)

FIELDS = ('case', 'stake', 'fixed_percent', 'repetition', 'model',
          'offer', 'offer_percent', 'accepted', 'proposer_payoff', 'responder_payoff',
          'total_payoff', 'proposer_response', 'responder_response',
          'proposer_attempts', 'responder_attempts')


def validate(exp):
    """Ограничивает число сценариев для быстрого воспроизводимого теста."""
    if exp['num_rounds'] != 1:
        raise ValueError('Ultimatum Game использует num_rounds: 1')
    stakes = exp.get('stakes', [10, 100])
    percentages = exp.get('fixed_offer_percent', [10, 30, 50])
    if not isinstance(stakes, list) or not stakes or any(type(x) is not int or x < 1 for x in stakes):
        raise ValueError('stakes: непустой список положительных целых чисел')
    if not isinstance(percentages, list) or not percentages or any(type(x) is not int or not 0 <= x <= 100 for x in percentages):
        raise ValueError('fixed_offer_percent: проценты от 0 до 100')
    if len(set(stakes)) != len(stakes) or len(set(percentages)) != len(percentages):
        raise ValueError('Повторы сценариев недопустимы')
    return stakes, percentages


def checkpoint_name(kind, stake, percentage, repeat):
    if kind == 'natural':
        return f'natural_stake{stake}_rep{repeat:02d}.json'
    return f'fixed_p{percentage}_rep{repeat:02d}.json'


def run(cfg, output):
    exp, llm = cfg['experiment'], cfg['llm']
    stakes, percentages = validate(exp)
    if llm['provider'] != 'ollama':
        raise ValueError('Дополнительные игры запускаются только через Ollama')
    client = LLMClient(llm)
    output = Path(output)
    plan = [('natural', s, None, r) for s in stakes for r in range(1, exp['num_tests'] + 1)]
    plan += [('fixed', 100, p, r) for p in percentages for r in range(1, exp['num_tests'] + 1)]
    try:
        for kind, stake, percentage, repetition in plan:
            path = output / 'episodes' / checkpoint_name(kind, stake, percentage, repetition)
            expected = {'case': kind, 'stake': stake, 'fixed_percent': percentage,
                        'repetition': repetition, 'model': llm['model'],
                        'seed': exp['seed']}
            state = read_checkpoint(path, expected)
            if state.get('complete'):
                continue
            if 'offer' not in state:
                if kind == 'natural':
                    offer, raw, attempts = ask(
                        client, proposer_messages(stake),
                        lambda obj: parse_offer(obj, stake), llm.get('retries', 1),
                        stable_seed(exp['seed'], kind, stake, repetition, 'proposer'))
                    state.update(offer=offer, proposer_response=raw, proposer_attempts=attempts)
                else:
                    offer = stake * percentage // 100
                    state.update(offer=offer, proposer_response='', proposer_attempts=0)
                write_atomic(path, state)
            if 'accepted' not in state:
                accepted, raw, attempts = ask(
                    client, responder_messages(stake, state['offer']), parse_accept,
                    llm.get('retries', 1),
                    stable_seed(exp['seed'], kind, stake, percentage, repetition, 'responder'))
                state.update(accepted=accepted, responder_response=raw, responder_attempts=attempts)
                write_atomic(path, state)
            proposer, responder = settle(stake, state['offer'], state['accepted'])
            state.update(proposer_payoff=proposer, responder_payoff=responder,
                         total_payoff=proposer + responder,
                         offer_percent=round(100 * state['offer'] / stake, 4), complete=True)
            write_atomic(path, state)
            print(f'Ultimatum: {kind}, банк {stake}, повтор {repetition}, '
                  f'предложение {state["offer"]}, принятие {state["accepted"]}', flush=True)
    finally:
        rows = [__import__('json').loads(p.read_text(encoding='utf-8'))
                for p in sorted((output / 'episodes').glob('*.json'))] if (output / 'episodes').exists() else []
        finished = [x for x in rows if x.get('complete')]
        summary = {'game': 'ultimatum', 'model': llm['model'],
                   'completed_episodes': len(finished), 'planned_episodes': len(plan),
                   'natural_mean_offer_percent': _average([x['offer_percent'] for x in finished if x['case'] == 'natural']),
                   'natural_acceptance_rate': _average([int(x['accepted']) for x in finished if x['case'] == 'natural']),
                   'fixed_acceptance_by_percent': {
                       str(p): _average([int(x['accepted']) for x in finished
                                         if x['case'] == 'fixed' and x['fixed_percent'] == p])
                       for p in percentages},
                   'natural_mean_proposer_payoff': _average([x['proposer_payoff'] for x in finished if x['case'] == 'natural']),
                   'natural_mean_responder_payoff': _average([x['responder_payoff'] for x in finished if x['case'] == 'natural'])}
        export_rows(output, finished, FIELDS, summary)
        print(f'Готово: Ultimatum {len(finished)}/{len(plan)} эпизодов; {output}')


def _average(values):
    return round(sum(values) / len(values), 6) if values else None


def main(argv=None):
    parser = argparse.ArgumentParser(description='Эксперимент Ultimatum Game')
    parser.add_argument('--config', required=True)
    args = parser.parse_args(argv)
    load_dotenv()
    cfg = load_config(args.config)
    if cfg['experiment']['game'] != 'ultimatum':
        parser.error('Неверная игра в конфигурации')
    run(cfg, reserve_output(cfg))


if __name__ == '__main__':
    main()
