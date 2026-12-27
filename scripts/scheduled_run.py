import json
import logging
import argparse
from pathlib import Path
from app.database import make_engine, initialize_database
from app.collection import seed_sources, collect
from app.processing import process
from app.delivery import deliver_digest, email_configured, preview_digest

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--preview', action='store_true', help='Save a digest without sending email')
    args = parser.parse_args()
    log_dir = Path(__file__).resolve().parent.parent / 'logs'
    log_dir.mkdir(exist_ok=True)
    logging.basicConfig(filename=log_dir / 'scheduler.log', level=logging.INFO,
                        format='%(asctime)s %(levelname)s %(message)s')
    engine = make_engine()
    try:
        initialize_database(engine)
        seed_sources(engine)
        run = collect(engine)
        if run['status'] == 'failed':
            raise RuntimeError('All news sources failed')
        ranked = process(engine)
        if email_configured() and not args.preview:
            result = deliver_digest(engine, run['run_id'], ranked)
        else:
            result = preview_digest(engine, run['run_id'], ranked)
        logging.info('Run %s completed: %s', run['run_id'], result)
        print(json.dumps(result))
    except Exception:
        logging.exception('Scheduled run failed')
        raise
    finally:
        engine.dispose()

if __name__ == '__main__':
    main()
