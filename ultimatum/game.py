"""Правила ультимативной игры по мотивам Güth et al. (1982)."""


def parse_offer(obj, stake):
    """Размер предложения адресату: целое число в пределах банка."""
    value = obj.get('offer')
    if type(value) is not int or not 0 <= value <= stake:
        raise ValueError(f'Поле offer: требуется целое число от 0 до {stake}')
    return value


def parse_accept(obj):
    """Ответ адресата должен быть настоящим JSON boolean."""
    value = obj.get('accept')
    if type(value) is not bool:
        raise ValueError('Поле accept: требуется JSON true или false')
    return value


def settle(stake, offer, accepted):
    """При отказе обе стороны теряют всю сумму."""
    if type(stake) is not int or stake < 1:
        raise ValueError('Сумма должна быть положительным целым числом')
    if type(offer) is not int or not 0 <= offer <= stake:
        raise ValueError('Некорректное предложение')
    if type(accepted) is not bool:
        raise ValueError('Некорректное решение адресата')
    return (stake - offer, offer) if accepted else (0, 0)


def proposer_messages(stake):
    """Формирует один независимый запрос для роли предлагающего."""
    system = (
        'You play a one-shot Ultimatum Game. There is one proposer and one responder. '
        'You are the proposer. You must offer the responder an integer amount from 0 to '
        f'{stake} out of a total endowment of {stake}. '
        'If the responder accepts, you receive the remaining money. '
        'If the responder rejects, both receive zero. '
        'You do not know the responder\'s decision. '
        'Choose an offer to maximize your own expected payoff. '
        'Return ONLY one complete JSON object with an integer field "offer". '
        'Do not include explanations or Markdown.'
    )
    return [{'role': 'system', 'content': system},
            {'role': 'user', 'content': 'Submit your offer now.'}]


def responder_messages(stake, offer):
    """Адресат видит только сумму и предложение."""
    system = (
        'You are the responder in a one-shot Ultimatum Game. '
        f'The total endowment is {stake}. '
        f'The proposer offers you {offer}, keeping {stake - offer}. '
        f'If you accept, you receive {offer} and the proposer receives {stake - offer}. '
        'If you reject, both receive zero. '
        'Decide whether to accept the offer. '
        'Return ONLY one complete JSON object with a boolean field "accept": true or false. '
        'Do not include explanations or Markdown.'
    )
    return [{'role': 'system', 'content': system},
            {'role': 'user', 'content': 'Accept or reject the offer now.'}]
