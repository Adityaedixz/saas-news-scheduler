from datetime import datetime, timezone
from app.collection import canonicalize, parse_articles, collect
from app.database import make_engine, initialize_database
from app.models import Source, Article, Run
from sqlalchemy.orm import Session
from sqlalchemy import select

NOW = datetime(2026, 12, 27, 12, tzinfo=timezone.utc)

def feed():
    return b'''<rss version="2.0"><channel><title>Example</title>
    <item><title>New SaaS software</title><link>https://example.com/a?utm_source=x</link>
    <pubDate>Sun, 27 Dec 2026 10:00:00 GMT</pubDate></item>
    <item><title>Old software</title><link>https://example.com/old</link>
    <pubDate>Fri, 25 Dec 2026 10:00:00 GMT</pubDate></item>
    <item><title>Undated software</title><link>https://example.com/u</link></item>
    <item><title>Sports</title><link>https://example.com/s</link>
    <pubDate>Sun, 27 Dec 2026 10:00:00 GMT</pubDate></item>
    </channel></rss>'''

def test_filter():
    articles = parse_articles(feed(), NOW)
    assert len(articles) == 1
    assert articles[0]['canonical_url'] == 'https://example.com/a'
    assert canonicalize('invalid') is None

def test_collection_deduplicates(tmp_path, monkeypatch):
    import app.collection as module
    original = module.parse_articles
    monkeypatch.setattr(module, 'parse_articles', lambda content: original(content, NOW))
    engine = make_engine(tmp_path / 'collection.db')
    initialize_database(engine)
    with Session(engine) as session:
        session.add(Source(name='Example', feed_url='https://example.com/feed'))
        session.commit()
    assert collect(engine, lambda url: feed())['new_articles'] == 1
    assert collect(engine, lambda url: feed())['new_articles'] == 0
    with Session(engine) as session:
        assert len(session.scalars(select(Article)).all()) == 1
        assert len(session.scalars(select(Run)).all()) == 2
    engine.dispose()
