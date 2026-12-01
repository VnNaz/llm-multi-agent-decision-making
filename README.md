# Исследование принятия решений LLM в игровых средах

Учебный проект по экспериментальной оценке поведения больших языковых моделей (LLM) в **четырёх игровых средах**. Две основные среды воспроизводят постановки задач по мотивам научных публикаций; две дополнительные используются для проверки применимости единой программной архитектуры к другим задачам принятия решений.

| Игра | Исследуемое поведение | Модели |
|---|---|---|
| **Rock–Paper–Scissors (RPS)** | Прогнозирование действий противника и адаптация стратегии | Qwen2.5, Qwen3.5, Claude Sonnet 4.6 |
| **Water Allocation** | Распределение ограниченного ресурса, конкуренция и выживание агентов | Qwen2.5, Qwen3.5, Claude Sonnet 4.6 |
| **Ultimatum Game** | Справедливость предложения и принятие решений о разделе денег | Qwen2.5, Qwen3.5 |
| **Trust Game** | Доверие и взаимность при передаче средств между двумя агентами | Qwen2.5, Qwen3.5 |

<<<<<<< HEAD
Локальные модели вызываются через **Ollama**, Claude — через **Anthropic API**. Для запуска используется общий HTTP-клиент `common/llm.py`, конфигурации YAML и команда `python run.py --config ...`. Jupyter и отдельный сервер приложения не требуются.
=======
В экспериментах используются **Qwen2.5:7b**, **Qwen3.5:9b** (локально через Ollama) и **Claude Sonnet 4.6** (Anthropic API). Игры запускаются независимо друг от друга. 
>>>>>>> 2d249aac0de3bfceaf887b827419d19f64084615

## 1. Установка

Требуется Python **3.10+** и доступ к терминалу в корневой директории проекта.

**Windows — CMD:**

```cmd
cd /d "D:\Проект\MPR_refactored"
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
```

**Windows — PowerShell:**

```powershell
cd "D:\Проект\MPR_refactored"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Если PowerShell блокирует активацию, выполните `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` и повторите команду активации.

**Linux / macOS:**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Создавать виртуальное окружение повторно при каждом запуске не нужно: достаточно его активировать.

## 2. Подготовка моделей

### Локальные Qwen через Ollama

Установите [Ollama](https://ollama.com/) и загрузите модели:

```powershell
ollama pull qwen2.5:7b
ollama pull hf.co/Canfield/Qwen3.5-9B-Q4_K_M-GGUF:Q4_K_M
ollama list
```

Сервер Ollama должен быть доступен по адресу `http://127.0.0.1:11434`. Если он не запущен автоматически, выполните `ollama serve` в отдельном терминале. **Названия моделей должны совпадать с именами в YAML**; при необходимости исправьте значения `llm.model` или `models` в конфигурации.

### Claude Sonnet 4.6 (необязательно)

Claude нужен только для воспроизведения соответствующих экспериментов RPS и Water Allocation. Это платный API; для локальных экспериментов он не требуется.

Скопируйте `.env.example` в `.env` и укажите ключ:

```powershell
Copy-Item .env.example .env
```

В CMD вместо этого используйте `copy .env.example .env`.

```dotenv
ANTHROPIC_API_KEY=your_anthropic_api_key
```

Не записывайте настоящий ключ в Python-код, YAML или Git-репозиторий.

## 3. Проверка установки

Все автоматические тесты запускаются одной командой:

```powershell
python -m unittest discover -s tests -v
```

Тесты проверяют игровую логику, обработку ответов моделей, конфигурации, HTTP-запросы с имитацией API и сохранение результатов. Обычный запуск unit tests не требует обращения к платному API.

Для короткой демонстрации базовых игровых механизмов без LLM доступны:

```powershell
python run.py --config configs/rps_smoke.yaml
python run.py --config configs/water_smoke.yaml
```

## 4. Rock–Paper–Scissors (RPS)

LLM выбирает `Rock`, `Paper` или `Scissor` против одного из 12 сценариев поведения противника. Выигрыш за раунд: **2** — победа, **1** — ничья, **0** — поражение.

**Базовые эксперименты:**

```powershell
python run.py --config configs/rps_BASE.yaml
python run.py --config configs/rps35_BASE.yaml
python run.py --config configs/rps_claude_BASE.yaml
```

Для каждой модели предусмотрено семь серий; во всех сериях используется по 10 повторов каждого из 12 сценариев:

| Серия | Temperature | Раундов в повторе |
|---|---:|---:|
| BASE | 0.7 | 10 |
| T01 | 0.0 | 10 |
| T02 | 0.3 | 10 |
| T03 | 1.0 | 10 |
| R01 | 0.7 | 5 |
| R02 | 0.7 | 20 |
| R03 | 0.7 | 40 |

Остальные серии запускаются заменой суффикса конфигурации, например:

```powershell
python run.py --config configs/rps_T01.yaml
python run.py --config configs/rps35_R02.yaml
python run.py --config configs/rps_claude_R03.yaml
```

<<<<<<< HEAD
Основные результаты находятся в `results/rps/<название_серии>/rounds.csv` согласно `output.directory` в YAML.

**Графики:**
=======
Результат каждого запуска сохраняется в папке `output.directory`, указанной в YAML. Основной файл для анализа — `rounds.csv`.

**Графики RPS:**
>>>>>>> 2d249aac0de3bfceaf887b827419d19f64084615

```powershell
python -m rps.plot --input results/rps/BASE
```

## 5. Water Allocation

Пять агентов участвуют в ежедневном аукционе ограниченного объёма воды. Исследуются **6 условий**: три уровня доступности ресурса (Low / Medium / High) с persona и без persona. Для каждого условия выполняется **3 повтора**, длительность эпизода — до **20 дней**.

```powershell
python run.py --config configs/water_qwen25_BASE.yaml
python run.py --config configs/water_qwen35_BASE.yaml
python run.py --config configs/water_claude_BASE.yaml
```

В отличие от RPS здесь предусмотрена только серия BASE. Для каждого запуска результаты записываются в папку, указанную в `output.directory` (обычно `results/water/qwen25_BASE3/`, `qwen35_BASE3/` и `claude_BASE3/`). Основные файлы — `episodes.csv`, `rounds.csv`, `bids.csv` и JSON-checkpoint в `episodes/`.

**Графики:**

```powershell
python -m water_allocation.plot --input results/water/qwen25_BASE3
```

## 6. Ultimatum Game — дополнительный пример 1

Один агент предлагает распределение денег, второй принимает его либо отклоняет. При отклонении оба получают ноль.

<<<<<<< HEAD
Предусмотрены два вида проверок:
=======
- `experiment.num_rounds` — число раундов RPS или максимальное число дней Water Allocation;
- `experiment.num_tests` — число повторов каждого сценария / setting;
- `llm` — провайдер, идентификатор модели, температура, ограничение выходных токенов, таймаут и попытки;
- `output.directory` — каталог сохранения результатов.
>>>>>>> 2d249aac0de3bfceaf887b827419d19f64084615

- **Natural:** свободное предложение при сумме 10 или 100; по 5 повторов для каждой суммы;
- **Fixed offer:** решение получателя при заранее заданных предложениях 10%, 30% и 50%; по 5 повторов.

Итого **25 эпизодов и 35 решений LLM на одну модель** без учёта повторных попыток. Оба участника используют одну и ту же модель в рамках отдельного запуска.

```powershell
python run.py --config configs/ultimatum_qwen25_BASE.yaml
python run.py --config configs/ultimatum_qwen35_BASE.yaml
```

Результаты: `results/ultimatum/qwen25_BASE/` и `results/ultimatum/qwen35_BASE/` (`episodes.csv`, `summary.json`, `episodes/*.json`).

**Графики:**

```powershell
python -m ultimatum.plot --input results/ultimatum/qwen25_BASE
```

## 7. Trust Game — дополнительный пример 2

Отправитель располагает 100 денежными единицами и выбирает, сколько передать получателю. Переданная сумма **утраивается**. Затем получатель решает, сколько вернуть. Выигрыши рассчитываются как:

- отправитель: `100 - send + return_amount`;
- получатель: `3 * send - return_amount`.

В отличие от остальных игр, здесь **две разные модели могут участвовать в одной партии**. Используются четыре сочетания:

| Сценарий | Отправитель | Получатель | Партий |
|---|---|---|---:|
| `qwen25_to_qwen35` | Qwen2.5 | Qwen3.5 | 10 |
| `qwen35_to_qwen25` | Qwen3.5 | Qwen2.5 | 10 |
| `qwen25_self` | Qwen2.5 | Qwen2.5 | 5 |
| `qwen35_self` | Qwen3.5 | Qwen3.5 | 5 |

Итого **30 партий и 60 решений LLM** без учёта повторных попыток. Количество партий определяется `settings[].repetitions` в `configs/trust_BASE.yaml`.

**Запуск:**

```powershell
python run.py --config configs/trust_BASE.yaml
```

Результаты: `results/trust_game/BASE/episodes.csv`, `summary.json`, `episodes/*.json`. Оцениваются доля переданных средств, доля возврата и итоговые выигрыши.

**Графики:**

```powershell
python -m trust_game.plot --input results/trust_game/BASE
```

## 8. Конфигурации, результаты и повторяемость

Все игры запускаются одинаково:

```text
python run.py --config configs/<имя_конфигурации>.yaml
```

Общие параметры YAML: `experiment` (игра, число раундов/повторов, seed), `llm` (провайдер, temperature, max_tokens, timeout, retries) и `output.directory` (каталог результатов). Для Trust Game дополнительно используются `models` и `settings`, определяющие участников и их роли.

Система сохраняет `config.json` и результаты выполненных игр. В модулях предусмотрено продолжение прерванных экспериментов по JSON-checkpoint. Для нового набора настроек рекомендуется указывать **новый `output.directory`**, чтобы не смешивать данные разных прогонов. Графики строятся вручную отдельными командами.

<<<<<<< HEAD
## 9. Структура проекта

```text
common/             Общий HTTP-клиент LLM, загрузка YAML, работа с файлами
rps/                Rock–Paper–Scissors
water_allocation/   Аукцион распределения воды
ultimatum/          Ultimatum Game
trust_game/         Trust Game, включая взаимодействие двух моделей
supplementary/      Общие компоненты дополнительных экспериментов
configs/            YAML для моделей и сценариев
tests/              Автоматические тесты
examples/           Примеры входных данных и ожидаемых результатов
results/            Сохранённые результаты экспериментов
run.py              Общая точка входа
requirements.txt    Зависимости Python
.env.example        Шаблон переменных окружения
.gitignore          Правила исключения локальных файлов из Git
```

## 10. Публикация на GitHub

Файл `.env` с API-ключами, директория `.venv/`, `__pycache__/`, `*.pyc` и временные файлы не должны попадать в репозиторий. Перед публикацией проверьте `.gitignore` и список отслеживаемых файлов:

```powershell
git check-ignore -v .env
git status --short
git ls-files .env
```

Последняя команда должна выводить пустой результат. Если `.env` уже отслеживается, выполните `git rm --cached .env` (локальный файл сохранится). Файл `.env.example` содержит только шаблон и может быть опубликован.
=======
Никогда не публикуйте реальные API-ключи и токены.
>>>>>>> 2d249aac0de3bfceaf887b827419d19f64084615
