import json
from app.database import make_engine, initialize_database
from app.collection import seed_sources, collect
from app.processing import process

def main():
    engine = make_engine()
    initialize_database(engine)
    seed_sources(engine)
    result = collect(engine)
    result['processed_articles'] = len(process(engine))
    print(json.dumps(result, indent=2))
    engine.dispose()
    if result['status'] == 'failed':
        raise SystemExit(1)

if __name__ == '__main__':
    main()
