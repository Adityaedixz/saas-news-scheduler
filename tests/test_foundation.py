from datetime import datetime
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.database import make_engine, initialize_database
from app.models import Source, Article, Category
from app.main import create_app

@pytest.fixture
def engine(tmp_path):
    result = make_engine(tmp_path / 'test.db')
    initialize_database(result)
    yield result
    result.dispose()

def test_tables(engine):
    assert set(inspect(engine).get_table_names()) == {
        'sources', 'articles', 'categories', 'article_categories', 'runs',
        'run_articles', 'digests', 'digest_articles', 'deliveries', 'article_analysis'}

def test_persistence(engine):
    with Session(engine) as session:
        source = Source(name='Example', feed_url='https://example.com/feed')
        session.add(source)
        session.flush()
        session.add(Article(source_id=source.id, title='Example', url='https://example.com/a',
                            canonical_url='https://example.com/a', published_at=datetime(2026, 1, 1)))
        session.commit()
    with Session(engine) as session:
        assert session.scalar(select(Article)).title == 'Example'

def test_unique_url(engine):
    with Session(engine) as session:
        for _ in range(2):
            session.add(Article(source_id=1, title='Example', url='https://example.com/a',
                                canonical_url='https://example.com/a', published_at=datetime(2026, 1, 1)))
        with pytest.raises(IntegrityError):
            session.commit()

def test_health(engine):
    with TestClient(create_app(engine)) as client:
        response = client.get('/api/v1/health')
        assert response.status_code == 200
        assert response.json() == {'status': 'ok', 'database': 'connected'}
