import json
from app.database import make_engine, initialize_database
from app.processing import process

if __name__ == '__main__':
    engine = make_engine()
    initialize_database(engine)
    print(json.dumps(process(engine), indent=2, ensure_ascii=True))
    engine.dispose()
