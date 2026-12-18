"""Entertainment-only text for a (sign, day) pair. Deterministic: the same sign and date always give the same text."""
import hashlib

ELEMENT = {
    "aries": "fire", "leo": "fire", "sagittarius": "fire",
    "taurus": "earth", "virgo": "earth", "capricorn": "earth",
    "gemini": "air", "libra": "air", "aquarius": "air",
    "cancer": "water", "scorpio": "water", "pisces": "water",
}

POOLS = {
    "en": {
        "mood": ["A steady day. Small, regular steps beat big gestures.", "Your attention is sharp today, so use it on one thing at a time.", "Expect a few interruptions. Keep your priorities visible.", "A good day to finish what is almost done.", "Curiosity pays off. Ask one more question than usual.", "Take things lightly. Not everything needs a decision today."],
        "love": ["A short honest message will mean more than a long plan.", "Listen first. The other person may say what you were about to ask.", "Make time for someone you have been postponing.", "Warmth shows in small habits, so remember a detail about someone.", "Give a compliment without expecting a reply.", "A quiet evening together beats a busy one."],
        "work": ["Break the big task into three parts and start with the smallest.", "A clear agenda saves an hour of discussion.", "Ask for feedback early, not at the end.", "Finish one thing before opening the next.", "Share a result, even an unfinished one. People will help.", "Tidy your notes. Tomorrow's you will say thanks."],
        "energy": ["Drink some water and take a ten-minute walk.", "Protect your sleep tonight.", "A short stretch every hour will help your focus.", "Eat something real at midday.", "Step outside for daylight before noon.", "Put the phone away for the last half hour of the day."],
        "element": {"fire": "Fire signs: channel your drive into one visible goal.", "earth": "Earth signs: practical routines are your strength today.", "air": "Air signs: talk it through, since ideas get clearer out loud.", "water": "Water signs: trust your feelings, then check the facts."},
        "colors": ["teal", "amber", "indigo", "green", "coral", "silver", "violet", "blue"],
        "affirmations": ["I do one useful thing at a time.", "Small steps count.", "I can start before I feel ready.", "I choose what deserves my attention.", "Rest is part of the work.", "I am allowed to ask for help.", "Progress matters more than perfection.", "I finish what I start today.", "I notice what is going well.", "I move at a pace I can keep.", "Today I keep one promise to myself.", "I leave room for the unexpected.", "I speak kindly to myself.", "I begin with the easiest step."],
    },
    "ru": {
        "mood": ["Спокойный день. Небольшие регулярные шаги лучше громких жестов.", "Внимание сегодня острое, направьте его на одно дело за раз.", "Возможны отвлечения. Держите приоритеты на виду.", "Хороший день, чтобы закончить почти готовое.", "Любопытство окупится. Задайте на один вопрос больше обычного.", "Относитесь легче. Не всё нужно решать сегодня."],
        "love": ["Короткое искреннее сообщение значит больше длинных планов.", "Сначала послушайте. Собеседник может сказать то, о чём вы хотели спросить.", "Найдите время для того, кого откладывали.", "Тепло проявляется в мелочах, запомните одну деталь о близком человеке.", "Сделайте комплимент, не ожидая ответа.", "Тихий вечер вдвоём лучше насыщенного."],
        "work": ["Разбейте большую задачу на три части и начните с самой маленькой.", "Чёткая повестка сэкономит час обсуждений.", "Просите обратную связь рано, а не в конце.", "Закончите одно дело, прежде чем открывать следующее.", "Покажите результат, даже неготовый. Вам помогут.", "Наведите порядок в заметках. Завтрашний вы скажет спасибо."],
        "energy": ["Выпейте воды и пройдитесь десять минут.", "Сегодня берегите сон.", "Короткая разминка каждый час поможет сосредоточиться.", "Поешьте нормально в середине дня.", "Выйдите на дневной свет до полудня.", "Уберите телефон за полчаса до конца дня."],
        "element": {"fire": "Огненные знаки: направьте напор на одну видимую цель.", "earth": "Земные знаки: практичные привычки сегодня ваша сила.", "air": "Воздушные знаки: проговорите мысли вслух, так они станут яснее.", "water": "Водные знаки: доверьтесь чувствам, а затем проверьте факты."},
        "colors": ["бирюзовый", "янтарный", "индиго", "зелёный", "коралловый", "серебристый", "фиолетовый", "синий"],
        "affirmations": ["Я делаю одно полезное дело за раз.", "Маленькие шаги тоже считаются.", "Я могу начать, пока не чувствую себя готовым.", "Я выбираю, чему уделить внимание.", "Отдых — часть работы.", "Я вправе попросить о помощи.", "Движение важнее идеала.", "Сегодня я довожу начатое до конца.", "Я замечаю, что у меня получается.", "Я двигаюсь в темпе, который смогу удержать.", "Сегодня я выполню одно обещание себе.", "Я оставляю место для неожиданного.", "Я говорю с собой по-доброму.", "Я начинаю с самого лёгкого шага."],
    },
}


def _pick(seed: str, pool: list):
    return pool[int(hashlib.sha256(seed.encode()).hexdigest(), 16) % len(pool)]


def horoscope(sign: str, day, language: str) -> dict:
    pools = POOLS.get(language, POOLS["en"])
    base = f"{sign}:{day.isoformat()}"
    number = int(hashlib.sha256(f"{base}:n".encode()).hexdigest(), 16) % 99 + 1
    return {
        "sign": sign,
        "summary": _pick(f"{base}:mood", pools["mood"]),
        "love": _pick(f"{base}:love", pools["love"]),
        "work": _pick(f"{base}:work", pools["work"]),
        "energy": _pick(f"{base}:energy", pools["energy"]),
        "element_note": pools["element"][ELEMENT[sign]],
        "lucky_number": number,
        "lucky_color": _pick(f"{base}:color", pools["colors"]),
    }


def affirmation(sign: str, day, language: str) -> str:
    pools = POOLS.get(language, POOLS["en"])
    return _pick(f"aff:{sign}:{day.isoformat()}", pools["affirmations"])
