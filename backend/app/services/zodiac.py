from datetime import date

# (month, day) where the sign starts, in calendar order starting at Capricorn
_SIGNS = [
    ((1, 1), "capricorn"), ((1, 20), "aquarius"), ((2, 19), "pisces"), ((3, 21), "aries"),
    ((4, 20), "taurus"), ((5, 21), "gemini"), ((6, 21), "cancer"), ((7, 23), "leo"),
    ((8, 23), "virgo"), ((9, 23), "libra"), ((10, 23), "scorpio"), ((11, 22), "sagittarius"),
    ((12, 22), "capricorn"),
]
SIGNS = ["aries", "taurus", "gemini", "cancer", "leo", "virgo", "libra", "scorpio", "sagittarius", "capricorn", "aquarius", "pisces"]


def zodiac_of(d: date) -> str:
    current = "capricorn"
    for (month, day), sign in _SIGNS:
        if (d.month, d.day) >= (month, day):
            current = sign
    return current


def age_on(birth: date, today: date) -> int:
    return today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))
