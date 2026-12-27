from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from app.database import make_engine, initialize_database
from app.main import create_app
from app.models import Source, Article, ArticleAnalysis, Run, Digest, DigestArticle, utc_now

def test_latest_digest_page(tmp_path):
    engine = make_engine(tmp_path / 'digest.db')
    initialize_database(engine)
    with Session(engine) as session:
        session.add(Source(id=1, name='Example', feed_url='https://example.com/feed'))
        session.add(Article(id=1, source_id=1, title='Software news', url='https://example.com/news',
                            canonical_url='https://example.com/news', published_at=utc_now()))
        session.add(ArticleAnalysis(article_id=1, summary='A new product.', topics='software'))
        session.add(Run(id=1))
        session.add(Digest(id=1, run_id=1, content='Preview'))
        session.add(DigestArticle(digest_id=1, article_id=1))
        session.commit()
    with TestClient(create_app(engine)) as client:
        data = client.get('/api/v1/digests/latest').json()
        assert data['articles'][0]['url'] == 'https://example.com/news'
        assert 'A new product.' in client.get('/digest').text
    engine.dispose()
