"""Fixed catalog of 10 RSS feeds. A user picks topics and a subset of these feeds at registration."""

TOPICS = ["world", "technology", "science", "business", "sport"]

SOURCES = [
    {"id": "bbc-world", "name": "BBC World", "url": "https://feeds.bbci.co.uk/news/world/rss.xml", "topic": "world", "lang": "en"},
    {"id": "bbc-tech", "name": "BBC Technology", "url": "https://feeds.bbci.co.uk/news/technology/rss.xml", "topic": "technology", "lang": "en"},
    {"id": "bbc-science", "name": "BBC Science", "url": "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml", "topic": "science", "lang": "en"},
    {"id": "bbc-business", "name": "BBC Business", "url": "https://feeds.bbci.co.uk/news/business/rss.xml", "topic": "business", "lang": "en"},
    {"id": "hn", "name": "Hacker News", "url": "https://hnrss.org/frontpage?count=100", "topic": "technology", "lang": "en"},
    {"id": "lenta", "name": "Lenta.ru", "url": "https://lenta.ru/rss/news", "topic": "world", "lang": "ru"},
    {"id": "meduza", "name": "Meduza", "url": "https://meduza.io/rss/all", "topic": "world", "lang": "ru"},
    {"id": "habr", "name": "Habr", "url": "https://habr.com/ru/rss/articles/", "topic": "technology", "lang": "ru"},
    {"id": "nplus1", "name": "N+1", "url": "https://nplus1.ru/rss", "topic": "science", "lang": "ru"},
    {"id": "sportsru", "name": "Sports.ru", "url": "https://www.sports.ru/rss/main.xml", "topic": "sport", "lang": "ru"},
]

SOURCE_BY_ID = {s["id"]: s for s in SOURCES}
