from app.delivery import top_stories, format_digest, deliver_digest, preview_digest
from app.database import make_engine, initialize_database
from app.models import Run, Source, Article, Delivery
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models import utc_now
import pytest

def test_top_stories():
    ranked = [dict(id=i, story=g, score=s, title=g, summary='Summary', url='https://example.com/' + str(i))
              for i, g, s in [(1, 'a', 10), (2, 'a', 20), (3, 'b', 15)]]
    result = top_stories(ranked)
    assert [a['id'] for a in result] == [2, 3]
    assert 'https://example.com/2' in format_digest(result)
    assert 'No qualifying news' in format_digest([])

def test_delivery_and_preview(tmp_path):
    engine = make_engine(tmp_path / 'test.db')
    initialize_database(engine)
    with Session(engine) as s:
        s.add(Source(id=1, name='Example', feed_url='https://example.com/feed'))
        s.add(Run(id=1))
        s.add(Run(id=2))
        s.add(Article(id=1, source_id=1, title='News', url='https://example.com/a',
                      canonical_url='https://example.com/a', published_at=utc_now()))
        s.commit()
    ranked = [dict(id=1, story='story-1', score=30, title='News', summary='Summary', url='https://example.com/a')]
    sent = []
    assert deliver_digest(engine, 1, ranked, sent.append)['status'] == 'sent'
    assert len(sent) == 1
    assert preview_digest(engine, 2, ranked)['status'] == 'awaiting_configuration'
    with Session(engine) as s:
        assert s.scalar(select(Delivery)).status == 'sent'
    engine.dispose()

def test_failed_delivery_is_recorded(tmp_path):
    engine = make_engine(tmp_path / 'test.db')
    initialize_database(engine)
    with Session(engine) as s:
        s.add(Run(id=1))
        s.commit()
    def fail(content):
        raise RuntimeError('mail unavailable')
    with pytest.raises(RuntimeError):
        deliver_digest(engine, 1, [], fail)
    with Session(engine) as s:
        assert s.scalar(select(Delivery)).status == 'failed'
    engine.dispose()
