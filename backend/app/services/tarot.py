
"""Daily Tarot: deterministic Major Arcana readings.

22 Major Arcana, 7 spread positions, upright/reversed meanings,
Russian and English localization.

The layout is stable for (user_id, day, version).
"""

import random
from datetime import date
from typing import Optional

SLOTS = 7
DECK_VERSION = "1"


# ---------------------------------------------------------------------
# Card database
# ---------------------------------------------------------------------

# Each card contains:
# id, English name, Russian name,
# upright meaning (EN/RU),
# reversed meaning (EN/RU)

CARDS = [
    {
        "id": 0,
        "en": "The Fool",
        "ru": "Шут",
        "upright": {
            "en": "New beginnings, spontaneity, freedom and trust in life. Be open to new experiences.",
            "ru": "Новые начинания, спонтанность, свобода и доверие к жизни. Будьте открыты новому опыту.",
        },
        "reversed": {
            "en": "Recklessness, hesitation or fear of the unknown. You may be avoiding a necessary step or taking an unnecessary risk.",
            "ru": "Безрассудство, нерешительность или страх неизвестности. Возможно, вы избегаете необходимого шага или идёте на неоправданный риск.",
        },
    },
    {
        "id": 1,
        "en": "The Magician",
        "ru": "Маг",
        "upright": {
            "en": "Initiative, skill, resourcefulness and the power to turn ideas into action. You have the tools you need.",
            "ru": "Инициатива, мастерство, находчивость и способность воплощать идеи в жизнь. У вас уже есть необходимые ресурсы.",
        },
        "reversed": {
            "en": "Unused potential, manipulation or scattered energy. Your abilities may be going to waste without a clear direction.",
            "ru": "Неиспользованный потенциал, манипуляции или распыление сил. Ваши способности могут пропадать без чёткого направления.",
        },
    },
    {
        "id": 2,
        "en": "The High Priestess",
        "ru": "Верховная Жрица",
        "upright": {
            "en": "Intuition, hidden knowledge, patience and inner wisdom. Not every answer needs to be found immediately.",
            "ru": "Интуиция, скрытые знания, терпение и внутренняя мудрость. Не на каждый вопрос нужно находить ответ немедленно.",
        },
        "reversed": {
            "en": "Ignoring intuition, hidden information or inner confusion. Something important may be overlooked.",
            "ru": "Игнорирование интуиции, скрытая информация или внутреннее замешательство. Возможно, вы упускаете что-то важное.",
        },
    },
    {
        "id": 3,
        "en": "The Empress",
        "ru": "Императрица",
        "upright": {
            "en": "Abundance, creativity, nurturing and growth. Give attention to what you want to develop.",
            "ru": "Изобилие, творчество, забота и развитие. Уделите внимание тому, что хотите вырастить и развить.",
        },
        "reversed": {
            "en": "Neglect, creative blocks or excessive dependence on others. You may be giving too much and neglecting yourself.",
            "ru": "Недостаток заботы, творческий застой или чрезмерная зависимость от других. Возможно, вы слишком много отдаёте, забывая о себе.",
        },
    },
    {
        "id": 4,
        "en": "The Emperor",
        "ru": "Император",
        "upright": {
            "en": "Structure, authority, discipline and stability. Clear rules and responsibility create a solid foundation.",
            "ru": "Порядок, авторитет, дисциплина и стабильность. Чёткие правила и ответственность создают надёжную основу.",
        },
        "reversed": {
            "en": "Rigidity, excessive control or lack of discipline. A desire to control everything may be creating tension.",
            "ru": "Жёсткость, чрезмерный контроль или недостаток дисциплины. Желание контролировать всё может создавать напряжение.",
        },
    },
    {
        "id": 5,
        "en": "The Hierophant",
        "ru": "Иерофант",
        "upright": {
            "en": "Tradition, education, shared values and guidance from experienced people. Learning from established knowledge can help.",
            "ru": "Традиции, обучение, общие ценности и наставничество. Опыт других людей и проверенные знания могут помочь.",
        },
        "reversed": {
            "en": "Questioning traditions, rejecting expectations or following rules without understanding them. Find your own principles.",
            "ru": "Сомнение в традициях, неприятие чужих ожиданий или слепое следование правилам. Попробуйте определить собственные принципы.",
        },
    },
    {
        "id": 6,
        "en": "The Lovers",
        "ru": "Влюблённые",
        "upright": {
            "en": "Love, partnership, harmony and important choices. Let your decisions reflect your genuine values.",
            "ru": "Любовь, партнёрство, гармония и важный выбор. Пусть ваши решения соответствуют истинным ценностям.",
        },
        "reversed": {
            "en": "Disharmony, conflicting values or difficulty making a choice. A relationship or decision may need an honest conversation.",
            "ru": "Разлад, противоречие ценностей или трудности с выбором. Отношениям или решению может потребоваться честный разговор.",
        },
    },
    {
        "id": 7,
        "en": "The Chariot",
        "ru": "Колесница",
        "upright": {
            "en": "Determination, ambition, control and forward movement. Focus and discipline can help overcome obstacles.",
            "ru": "Решительность, амбиции, самоконтроль и движение вперёд. Сосредоточенность и дисциплина помогут преодолеть препятствия.",
        },
        "reversed": {
            "en": "Loss of direction, lack of control or aggressive determination. Slow down and reconsider your approach.",
            "ru": "Потеря направления, недостаток контроля или чрезмерный напор. Притормозите и пересмотрите свой подход.",
        },
    },
    {
        "id": 8,
        "en": "Strength",
        "ru": "Сила",
        "upright": {
            "en": "Inner courage, patience, compassion and emotional resilience. Gentle persistence is stronger than force.",
            "ru": "Внутренняя смелость, терпение, сострадание и эмоциональная устойчивость. Спокойная настойчивость сильнее давления.",
        },
        "reversed": {
            "en": "Self-doubt, insecurity or difficulty controlling impulses. Rebuild confidence without being harsh with yourself.",
            "ru": "Неуверенность в себе, сомнения или трудности с контролем эмоций. Восстанавливайте уверенность без излишней строгости к себе.",
        },
    },
    {
        "id": 9,
        "en": "The Hermit",
        "ru": "Отшельник",
        "upright": {
            "en": "Introspection, solitude, wisdom and the search for truth. Take time to understand what really matters.",
            "ru": "Самоанализ, уединение, мудрость и поиск истины. Найдите время, чтобы понять, что действительно важно.",
        },
        "reversed": {
            "en": "Isolation, loneliness or avoidance of self-reflection. You may need to reconnect with people or face something you have been avoiding.",
            "ru": "Изоляция, одиночество или избегание самоанализа. Возможно, пора восстановить связь с людьми или разобраться с тем, от чего вы уклоняетесь.",
        },
    },
    {
        "id": 10,
        "en": "Wheel of Fortune",
        "ru": "Колесо Фортуны",
        "upright": {
            "en": "Cycles, turning points, unexpected opportunities and change. Stay flexible as circumstances evolve.",
            "ru": "Циклы, поворотные моменты, неожиданные возможности и перемены. Сохраняйте гибкость при изменении обстоятельств.",
        },
        "reversed": {
            "en": "Resistance to change, delays or repeating old patterns. Consider what is within your control.",
            "ru": "Сопротивление переменам, задержки или повторение старых сценариев. Подумайте, на что вы действительно можете повлиять.",
        },
    },
    {
        "id": 11,
        "en": "Justice",
        "ru": "Справедливость",
        "upright": {
            "en": "Truth, fairness, accountability and objective decisions. Examine the facts and accept responsibility for your choices.",
            "ru": "Правда, справедливость, ответственность и объективность. Оцените факты и примите ответственность за свои решения.",
        },
        "reversed": {
            "en": "Bias, unfairness, avoidance of responsibility or distorted judgment. Be honest about your own role in the situation.",
            "ru": "Предвзятость, несправедливость, уход от ответственности или искажённая оценка ситуации. Честно взгляните на собственную роль в происходящем.",
        },
    },
    {
        "id": 12,
        "en": "The Hanged Man",
        "ru": "Повешенный",
        "upright": {
            "en": "Surrender, patience, sacrifice and a new perspective. A pause may reveal what action cannot.",
            "ru": "Принятие, терпение, жертва и новый взгляд на ситуацию. Пауза может открыть то, чего не видно в движении.",
        },
        "reversed": {
            "en": "Stagnation, unnecessary sacrifice or resistance to letting go. Ask whether waiting is still useful.",
            "ru": "Застой, напрасные жертвы или нежелание отпускать ситуацию. Подумайте, приносит ли ожидание пользу.",
        },
    },
    {
        "id": 13,
        "en": "Death",
        "ru": "Смерть",
        "upright": {
            "en": "Transformation, endings, release and the beginning of a new chapter. Let go of what has outlived its purpose.",
            "ru": "Трансформация, завершение, освобождение и начало нового этапа. Отпустите то, что больше не служит своей цели.",
        },
        "reversed": {
            "en": "Resistance to change, fear of endings or clinging to the past. Something may need to end before growth can begin.",
            "ru": "Сопротивление переменам, страх завершения или привязанность к прошлому. Возможно, необходимо отпустить старое, чтобы началось новое.",
        },
    },
    {
        "id": 14,
        "en": "Temperance",
        "ru": "Умеренность",
        "upright": {
            "en": "Balance, patience, moderation and integration. Progress comes through a thoughtful combination of different elements.",
            "ru": "Баланс, терпение, умеренность и гармония. Прогресс достигается благодаря разумному сочетанию разных подходов.",
        },
        "reversed": {
            "en": "Imbalance, excess, impatience or conflicting priorities. Restore balance before moving forward.",
            "ru": "Дисбаланс, чрезмерность, нетерпение или конфликт приоритетов. Восстановите равновесие, прежде чем двигаться дальше.",
        },
    },
    {
        "id": 15,
        "en": "The Devil",
        "ru": "Дьявол",
        "upright": {
            "en": "Attachment, temptation, dependency and limiting patterns. Notice what controls you and where you have given away your freedom.",
            "ru": "Привязанности, искушения, зависимости и ограничивающие привычки. Обратите внимание на то, что вами управляет и лишает свободы.",
        },
        "reversed": {
            "en": "Awareness of unhealthy attachments, breaking free or confronting denial. You may be ready to reclaim your independence.",
            "ru": "Осознание нездоровых привязанностей, освобождение от ограничений или преодоление отрицания. Возможно, вы готовы вернуть себе независимость.",
        },
    },
    {
        "id": 16,
        "en": "The Tower",
        "ru": "Башня",
        "upright": {
            "en": "Sudden change, revelation and the collapse of unstable structures. What is no longer solid may need to be rebuilt.",
            "ru": "Резкие перемены, откровение и разрушение непрочных конструкций. То, что больше не имеет основы, возможно, придётся построить заново.",
        },
        "reversed": {
            "en": "Avoiding necessary change, fear of disruption or resisting an inevitable realization. Do not ignore cracks in the foundation.",
            "ru": "Избегание необходимых перемен, страх потрясений или сопротивление неизбежному осознанию. Не игнорируйте трещины в фундаменте.",
        },
    },
    {
        "id": 17,
        "en": "The Star",
        "ru": "Звезда",
        "upright": {
            "en": "Hope, renewal, inspiration and healing. A period of recovery can restore faith in yourself and the future.",
            "ru": "Надежда, обновление, вдохновение и исцеление. Период восстановления может вернуть веру в себя и будущее.",
        },
        "reversed": {
            "en": "Disappointment, loss of faith, discouragement or difficulty recognizing opportunities. Your hope may be weakened, but it does not have to disappear.",
            "ru": "Разочарование, потеря веры, уныние или неспособность замечать возможности. Надежда может ослабнуть, но это не означает, что она исчезла.",
        },
    },
    {
        "id": 18,
        "en": "The Moon",
        "ru": "Луна",
        "upright": {
            "en": "Uncertainty, dreams, intuition and hidden fears. Not everything is as clear as it seems; give yourself time.",
            "ru": "Неопределённость, сны, интуиция и скрытые страхи. Не всё так очевидно, как кажется. Дайте себе время.",
        },
        "reversed": {
            "en": "Confusion beginning to clear, revealed truths or anxiety distorting perception. Separate facts from assumptions.",
            "ru": "Прояснение ситуации, раскрытие скрытой правды или тревога, искажающая восприятие. Отделяйте факты от предположений.",
        },
    },
    {
        "id": 19,
        "en": "The Sun",
        "ru": "Солнце",
        "upright": {
            "en": "Joy, success, vitality, confidence and clarity. Allow yourself to enjoy progress and share your energy.",
            "ru": "Радость, успех, жизненная энергия, уверенность и ясность. Позвольте себе радоваться достижениям и делиться энергией.",
        },
        "reversed": {
            "en": "Temporary setbacks, excessive optimism or difficulty appreciating what is already good. Joy may be present but less visible.",
            "ru": "Временные трудности, чрезмерный оптимизм или неспособность замечать хорошее. Радость может присутствовать, но быть менее заметной.",
        },
    },
    {
        "id": 20,
        "en": "Judgement",
        "ru": "Суд",
        "upright": {
            "en": "Awakening, reflection, forgiveness and a significant realization. Review the past and make a conscious choice about the future.",
            "ru": "Пробуждение, переосмысление, прощение и важное осознание. Подведите итоги прошлого и осознанно выберите дальнейший путь.",
        },
        "reversed": {
            "en": "Self-doubt, avoidance of accountability or reluctance to learn from the past. Stop judging yourself and face the lesson.",
            "ru": "Неуверенность, избегание ответственности или нежелание извлекать уроки из прошлого. Перестаньте осуждать себя и обратите внимание на полученный опыт.",
        },
    },
    {
        "id": 21,
        "en": "The World",
        "ru": "Мир",
        "upright": {
            "en": "Completion, achievement, integration and a sense of wholeness. A cycle reaches its natural conclusion.",
            "ru": "Завершение, достижение, целостность и чувство гармонии. Один из жизненных циклов подходит к своему естественному завершению.",
        },
        "reversed": {
            "en": "Incomplete plans, delayed closure or difficulty moving into the next chapter. Identify what remains unfinished.",
            "ru": "Незавершённые планы, задержка завершения или трудности с переходом к новому этапу. Определите, что ещё осталось сделать.",
        },
    },
]


# ---------------------------------------------------------------------
# Seven-card spread
# ---------------------------------------------------------------------

POSITIONS = [
    {
        "id": 0,
        "en": "Energy of the day",
        "ru": "Энергия дня",
        "description": {
            "en": "The main theme or atmosphere surrounding the day.",
            "ru": "Главная тема или атмосфера, которая задаёт тон этому дню.",
        },
    },
    {
        "id": 1,
        "en": "Your inner state",
        "ru": "Внутреннее состояние",
        "description": {
            "en": "Your emotions, thoughts and personal attitude.",
            "ru": "Ваши эмоции, мысли и внутреннее отношение к происходящему.",
        },
    },
    {
        "id": 2,
        "en": "External circumstances",
        "ru": "Внешние обстоятельства",
        "description": {
            "en": "People, events and circumstances that may influence your day.",
            "ru": "Люди, события и обстоятельства, способные повлиять на ваш день.",
        },
    },
    {
        "id": 3,
        "en": "Challenges",
        "ru": "Препятствия",
        "description": {
            "en": "Potential difficulties, tensions or things requiring attention.",
            "ru": "Возможные трудности, противоречия и то, чему стоит уделить внимание.",
        },
    },
    {
        "id": 4,
        "en": "Opportunities",
        "ru": "Возможности",
        "description": {
            "en": "Resources, favorable circumstances and potential opportunities.",
            "ru": "Ресурсы, благоприятные обстоятельства и возможности для развития.",
        },
    },
    {
        "id": 5,
        "en": "Advice",
        "ru": "Совет карт",
        "description": {
            "en": "An approach or action worth considering.",
            "ru": "Подход или действие, которое стоит рассмотреть.",
        },
    },
    {
        "id": 6,
        "en": "The day's outcome",
        "ru": "Итог дня",
        "description": {
            "en": "A possible direction or result if the current tendencies continue.",
            "ru": "Возможное направление развития событий, если текущие тенденции сохранятся.",
        },
    },
]


# ---------------------------------------------------------------------
# Reproducible layout
# ---------------------------------------------------------------------

def layout(user_id: int, day: date) -> list[tuple[int, bool]]:
    """Return seven unique (card_id, reversed) pairs.

    The same user receives the same spread on the same day.
    """

    seed = f"tarot:{DECK_VERSION}:{user_id}:{day.isoformat()}"
    rng = random.Random(seed)

    ids = list(range(len(CARDS)))
    rng.shuffle(ids)

    return [
        (ids[i], rng.random() < 0.3)
        for i in range(SLOTS)
    ]


# ---------------------------------------------------------------------
# Card description
# ---------------------------------------------------------------------

def describe(
    card_id: int,
    reversed_: bool,
    language: str = "en",
    slot: Optional[int] = None,
) -> dict:
    """Describe a card, optionally in the context of a spread position."""

    if not 0 <= card_id < len(CARDS):
        raise ValueError(f"Invalid card_id: {card_id}")

    if language not in ("ru", "en"):
        language = "en"

    card = CARDS[card_id]
    position = None

    if slot is not None:
        if not 0 <= slot < SLOTS:
            raise ValueError(f"Invalid slot: {slot}")
        position = POSITIONS[slot]

    meaning_type = "reversed" if reversed_ else "upright"

    return {
        "card_id": card_id,
        "name": card[language],
        "reversed": reversed_,
        "orientation": (
            "Перевёрнутая" if language == "ru" else "Reversed"
        ) if reversed_ else (
            "Прямая" if language == "ru" else "Upright"
        ),
        "meaning": card[meaning_type][language],
        "position_id": position["id"] if position else None,
        "position": position[language] if position else None,
        "position_description": (
            position["description"][language] if position else None
        ),
    }


# ---------------------------------------------------------------------
# Complete daily reading
# ---------------------------------------------------------------------

def daily_reading(
    user_id: int,
    day: date,
    language: str = "ru",
) -> dict:
    """Generate a complete seven-card daily reading."""

    if language not in ("ru", "en"):
        language = "en"

    spread = layout(user_id, day)

    cards = [
        describe(
            card_id=card_id,
            reversed_=reversed_,
            language=language,
            slot=index,
        )
        for index, (card_id, reversed_) in enumerate(spread)
    ]

    return {
        "user_id": user_id,
        "date": day.isoformat(),
        "language": language,
        "deck_version": DECK_VERSION,
        "cards": cards,
    }


# ---------------------------------------------------------------------
# Optional: one-card daily reading
# ---------------------------------------------------------------------

def daily_card(
    user_id: int,
    day: date,
    language: str = "ru",
) -> dict:
    """Return the first card from the daily spread."""

    reading = daily_reading(user_id, day, language)
    return reading["cards"][0]
