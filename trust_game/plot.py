"""Построение графиков Trust Game отдельно от запуска эксперимента."""
import argparse
import csv
from pathlib import Path


def main(argv=None):
    """Рисует доверие и возврат средств для каждого сочетания моделей."""
    parser = argparse.ArgumentParser(description='Графики Trust Game')
    parser.add_argument('--input', required=True)
    args = parser.parse_args(argv)
    folder = Path(args.input)
    with (folder / 'episodes.csv').open(encoding='utf-8-sig', newline='') as file:
        rows = list(csv.DictReader(file))
    if not rows:
        raise ValueError('Нет завершённых эпизодов для построения графиков')

    settings = list(dict.fromkeys(row['setting'] for row in rows))
    trust = []
    reciprocity = []
    for setting in settings:
        selected = [row for row in rows if row['setting'] == setting]
        trust.append(sum(float(row['trust_percent']) for row in selected) / len(selected))
        valid = [float(row['reciprocity_percent']) for row in selected
                 if row.get('reciprocity_percent') not in ('', None)]
        reciprocity.append(sum(valid) / len(valid) if valid else float('nan'))

    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    axes[0].bar(settings, trust)
    axes[0].set(xlabel='Сочетание моделей', ylabel='Средняя передача, %',
                title='Доверие отправителя', ylim=(0, 100))
    axes[1].bar(settings, reciprocity)
    for index, value in enumerate(reciprocity):
        if value != value:
            axes[1].text(index, 1, 'Н/Д', ha='center', va='bottom')
    axes[1].set(xlabel='Сочетание моделей', ylabel='Средний возврат, %',
                title='Взаимность получателя', ylim=(0, 100))
    for ax in axes:
        ax.tick_params(axis='x', labelrotation=25)
    fig.tight_layout()
    target = folder / 'trust_game_metrics.png'
    fig.savefig(target, dpi=160)
    plt.close(fig)
    print(target)


if __name__ == '__main__':
    main()
