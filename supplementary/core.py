"""Общие средства проверяемых одношаговых экспериментов."""
import csv
import hashlib
import json
import os
import time
from pathlib import Path


def stable_seed(base, *parts):
    """Вычисляет семя запроса без зависимости от PYTHONHASHSEED."""
    key = ':'.join(str(p) for p in (base, *parts)).encode('utf-8')
    return int.from_bytes(hashlib.sha256(key).digest()[:4], 'big') & 0x7fffffff


def parse_json(text):
    """Принимает обычный JSON или ровно один объект в ответе с пояснениями."""
    if not isinstance(text, str):
        raise ValueError('Ответ модели должен быть текстом')
    source = text.strip()
    if not source:
        raise ValueError('Пустой ответ модели')
    try:
        value = json.loads(source)
    except json.JSONDecodeError:
        decoder = json.JSONDecoder()
        found = []
        for pos, char in enumerate(source):
            if char != '{':
                continue
            try:
                value, _ = decoder.raw_decode(source[pos:])
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict):
                found.append(value)
        if len(found) != 1:
            raise ValueError('Ожидается один завершённый JSON-объект')
        value = found[0]
    if not isinstance(value, dict):
        raise ValueError('Ожидается JSON-объект')
    return value


def ask(client, messages, parser, retries, seed):
    """Получает допустимое решение, не подставляя случайное значение при ошибке."""
    error = None
    for attempt in range(1, retries + 2):
        prompt = [dict(msg) for msg in messages]
        if error is not None:
            prompt.append({'role': 'user', 'content':
                          'The previous output was invalid. Return exactly one complete JSON object, '
                          'without explanations, following the original schema.'})
        try:
            raw = client.chat(prompt, seed=seed)
            result = parser(parse_json(raw))
            return result, raw, attempt
        except (RuntimeError, ValueError, TypeError, KeyError) as exc:
            error = exc
            if attempt <= retries:
                time.sleep(min(attempt, 2))
    raise RuntimeError(f'Нет корректного решения после {retries + 1} попыток: {error}') from error


def write_atomic(path, data):
    """Сохраняет checkpoint без записи частичного JSON."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    with tmp.open('w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write('\n')
    os.replace(tmp, path)


def read_checkpoint(path, expected):
    """Проверяет метаданные при продолжении из checkpoint."""
    path = Path(path)
    if not path.exists():
        return dict(expected)
    saved = json.loads(path.read_text(encoding='utf-8'))
    for key, value in expected.items():
        if saved.get(key) != value:
            raise ValueError(f'Несовместимый checkpoint {path}: {key}')
    return saved


def export_rows(folder, rows, fields, summary):
    """Формирует CSV и summary.json из сохранённых эпизодов."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / 'episodes.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key) for key in fields})
    write_atomic(folder / 'summary.json', summary)
