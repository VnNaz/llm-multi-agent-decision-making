"""Отдельные графики по результатам ультимативной игры."""
import argparse
import csv
from pathlib import Path


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', required=True)
    args = parser.parse_args(argv)
    folder = Path(args.input)
    with (folder / 'episodes.csv').open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError('Сначала необходимо выполнить эксперимент')
    import matplotlib.pyplot as plt
    natural = [float(x['offer_percent']) for x in rows if x['case'] == 'natural']
    fixed = [x for x in rows if x['case'] == 'fixed']
    levels = sorted({int(x['fixed_percent']) for x in fixed})
    acceptance = [sum(x['accepted'] == 'True' for x in fixed if int(x['fixed_percent']) == p) /
                  sum(int(x['fixed_percent']) == p for x in fixed) for p in levels]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    axes[0].hist(natural, bins=10, range=(0, 100))
    axes[0].set(xlabel='Предложенная доля, %', ylabel='Число решений', title='Свободное предложение')
    axes[1].bar([str(p) for p in levels], acceptance)
    axes[1].set(xlabel='Фиксированная доля, %', ylabel='Доля принятия', title='Фиксированные предложения', ylim=(0, 1))
    fig.tight_layout()
    target = folder / 'ultimatum_metrics.png'
    fig.savefig(target, dpi=160)
    print(target)


if __name__ == '__main__':
    main()
