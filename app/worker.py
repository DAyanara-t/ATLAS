"""Persistent DB queue; a crashed worker rolls back, leaving its batch queued."""
import logging
import time
from sqlalchemy import select
from app.db import Session, Batch, Audit, init_db
from app.agent import run_quality

logging.basicConfig(level=logging.INFO)

def process_one():
    with Session.begin() as session:
        batch = session.scalar(select(Batch).where(Batch.status == 'queued').order_by(Batch.created_at)
                               .with_for_update(skip_locked=True).limit(1))
        if batch is None:
            return False
        try:
            # Lock held until result + audit commit. PostgreSQL skips locked batches.
            result = run_quality(batch.raw)
            batch.result = result
            batch.status = 'review'
            batch.error = None
            session.add(Audit(batch_id=batch.id, event='analyzed', detail={
                'mode': result['mode'], 'before': result['before'], 'after': result['after']}))
        except Exception:
            logging.exception('Batch analysis failed: %s', batch.id)
            batch.status = 'failed'
            batch.error = 'No se pudo analizar. Revise los logs del worker y la configuración del proveedor.'
            session.add(Audit(batch_id=batch.id, event='analysis_failed', detail={}))
    return True

if __name__ == '__main__':
    init_db()
    while True:
        try:
            if not process_one():
                time.sleep(2)
        except Exception:
            logging.exception('Worker database error; retrying')
            time.sleep(3)
