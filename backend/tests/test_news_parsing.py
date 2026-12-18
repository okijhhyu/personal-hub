from app.services.news_fetcher import parse_rss, parse_telegram

RSS = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>
<item><title>Hello &amp; world</title><link>https://ex.com/a</link><description>&lt;p&gt;Body &lt;b&gt;text&lt;/b&gt;&lt;/p&gt;</description>
<pubDate>Mon, 02 Mar 2026 10:00:00 GMT</pubDate></item>
<item><title></title><link>https://ex.com/b</link></item></channel></rss>"""

TG = """<div class="tgme_widget_message"><a class="tgme_widget_message_date" href="https://t.me/chan/7"><time datetime="2026-03-02T10:00:00+00:00"></time></a>
<div class="tgme_widget_message_text">First <b>post</b> text</div></div>
<div class="tgme_widget_message"><div class="tgme_widget_message_photo"></div></div>"""

SRC = {"id": "x", "name": "X", "topic": "world"}


def test_parse_rss_strips_html_and_skips_incomplete():
    items = parse_rss(RSS, SRC)
    assert len(items) == 1
    assert items[0]["title"] == "Hello & world" and items[0]["summary"] == "Body text" and items[0]["published"].year == 2026


def test_parse_telegram_text_posts_only():
    items = parse_telegram(TG, "chan", "technology")
    assert len(items) == 1 and items[0]["url"] == "https://t.me/chan/7" and items[0]["source_id"] == "tg:chan" and items[0]["title"] == "First post text"
