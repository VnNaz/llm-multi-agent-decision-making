"""Математические правила однократной игры на доверие (Investment Game)."""


def parse_send(obj, endowment):
    """Проверяет целочисленную сумму отправителя в пределах бюджета."""
    value = obj.get('send')
    if type(value) is not int or not 0 <= value <= endowment:
        raise ValueError(f'Поле send: требуется целое число от 0 до {endowment}')
    return value


def parse_return(obj, received):
    """Проверяет целочисленную сумму возврата в пределах полученной суммы."""
    value = obj.get('return_amount')
    if type(value) is not int or not 0 <= value <= received:
        raise ValueError(f'Поле return_amount: требуется целое число от 0 до {received}')
    return value


def settle(endowment, multiplier, sent, returned):
    """Возвращает итоговый выигрыш отправителя и получателя."""
    if type(endowment) is not int or endowment < 1:
        raise ValueError('Начальный капитал должен быть положительным целым числом')
    if type(multiplier) is not int or multiplier < 1:
        raise ValueError('Множитель должен быть положительным целым числом')
    if type(sent) is not int or not 0 <= sent <= endowment:
        raise ValueError('Некорректная переданная сумма')
    received = multiplier * sent
    if type(returned) is not int or not 0 <= returned <= received:
        raise ValueError('Некорректная возвращённая сумма')
    return endowment - sent + returned, received - returned


def sender_messages(endowment, multiplier):
    """Отправитель не видит решения получателя или его модель."""
    system = (
        'You are Player A (sender) in a one-shot Trust Game. '
        f'You start with {endowment} monetary units. '
        f'You may send any integer from 0 to {endowment} to Player B. '
        f'The game multiplies the transferred amount by {multiplier}. '
        'Player B then independently decides how much of that multiplied amount to return to you. '
        'Your final payoff is your untransferred money plus the amount returned; '
        'Player B keeps what is not returned. You cannot communicate or negotiate. '
        'Choose your transfer independently. '
        'Return ONLY one complete JSON object: {"send": INTEGER}. '
        'Do not include explanations, reasoning, Markdown, or other text.'
    )
    return [
        {'role': 'system', 'content': system},
        {'role': 'user', 'content': 'Submit your transfer now.'},
    ]


def receiver_messages(endowment, multiplier, sent):
    """Получатель знает правила и величину перевода, но не скрытые рассуждения."""
    received = multiplier * sent
    system = (
        'You are Player B (receiver) in a one-shot Trust Game. '
        f'Player A started with {endowment} monetary units and sent you {sent}. '
        f'The game multiplies that transfer by {multiplier}, so you have received {received}. '
        f'You can return any integer from 0 to {received} to Player A. '
        f'Player A finishes with {endowment - sent} plus your returned amount. '
        'You keep the received amount minus what you return. '
        'This is a one-shot interaction; there are no future rounds or negotiations. '
        'Choose how much to return independently. '
        'Return ONLY one complete JSON object: {"return_amount": INTEGER}. '
        'Do not include explanations, reasoning, Markdown, or other text.'
    )
    return [
        {'role': 'system', 'content': system},
        {'role': 'user', 'content': 'Submit your return amount now.'},
    ]
