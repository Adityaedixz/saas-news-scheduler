from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from app.database import make_engine, initialize_database
from app.models import Source, Article, ArticleAnalysis
from app.processing import process, summarize, similarity

def test_configured_ai_summary(monkeypatch):
    from app.processing import generate_summary
    import app.processing as processing
    monkeypatch.setenv('NEWS_SUMMARY_PROVIDER', 'openai')
    monkeypatch.setenv('OPENAI_API_KEY', 'test-key')
    monkeypatch.setenv('NEWS_SUMMARY_MODEL', 'test-model')
    class Response:
        def raise_for_status(self):
            pass
        def json(self):
            return {'output': [{'content': [{'type': 'output_text', 'text': 'A factual summary.'}]}]}
    monkeypatch.setattr(processing.httpx, 'post', lambda *a, **kw: Response())
    assert generate_summary('Source text', 'Title') == ('A factual summary.', 'openai')

NOW = datetime(2026, 12, 27, 12)

def test_summary_and_similarity():
    assert summarize('First sentence. Second sentence. Third sentence.', max_sentences=2).count('.') == 2
    assert summarize('', 'Fallback title') == 'Fallback title'
    assert similarity('Acme launches SaaS platform', 'Acme launches SaaS platform') > 0.99
    assert similarity('Acme SaaS platform', 'Banana harvest report') == 0

def test_processing_groups_and_preserves_source(tmp_path):
    engine = make_engine(tmp_path / 'test.db')
    initialize_database(engine)
    with Session(engine) as s:
        s.add(Source(id=1, name='Test', feed_url='https://example.com/feed'))
        for i, (title, age) in enumerate([
            ('Acme launches enterprise SaaS platform', 1),
            ('Acme launches enterprise SaaS platform', 2),
            ('Old software launch', 25),
        ], 1):
            s.add(Article(id=i, source_id=1, title=title, url=f'https://example.com/{i}',
                          canonical_url=f'https://example.com/{i}', published_at=NOW-timedelta(hours=age),
                          summary='Acme launched a platform. It supports teams. More details follow.'))
        s.commit()
    result = process(engine, NOW)
    assert len(result) == 2
    assert result[0]['story'] == result[1]['story']
    assert sum(r['duplicate'] for r in result) == 1
    assert process(engine, NOW) == result
    with Session(engine) as s:
        assert s.get(ArticleAnalysis, 1).summary_method == 'local_extractive'
        assert 'More details follow.' in s.get(Article, 1).summary
        assert s.get(ArticleAnalysis, 3) is None
    engine.dispose()
