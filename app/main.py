import csv
import io
import uuid
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse, Response
from sqlalchemy import select, func, text
from app.db import Session, Batch, Sale, Audit, init_db, engine
from app.quality import COLUMNS

@asynccontextmanager
async def lifespan(app):
    init_db()
    yield

app = FastAPI(title='ATLAS · Data Quality Agent', lifespan=lifespan)

@app.get('/', include_in_schema=False)
def home():
    return FileResponse(Path(__file__).parent / 'static' / 'index.html')

@app.get('/health')
def health():
    with Session() as s:
        s.execute(text('SELECT 1'))
    return {'status': 'ok'}

def get_batch(s, batch_id, lock=False):
    query = select(Batch).where(Batch.id == batch_id)
    if lock:
        query = query.with_for_update()
    batch = s.scalar(query)
    if not batch:
        raise HTTPException(404, 'Lote inexistente')
    return batch

@app.post('/api/batches', status_code=201)
async def upload(file: UploadFile = File(...)):
    content = await file.read(1_000_001)
    if len(content) > 1_000_000:
        raise HTTPException(413, 'Máximo 1 MB por lote')
    try:
        reader = csv.DictReader(io.StringIO(content.decode('utf-8-sig')), strict=True)
        if reader.fieldnames != COLUMNS:
            raise ValueError('Columnas exactas y en orden: ' + ','.join(COLUMNS))
        rows = []
        for row in reader:
            if None in row or any(v is None or len(v) > 120 for v in row.values()):
                raise ValueError('Fila incompleta, columnas adicionales o celdas de más de 120 caracteres')
            rows.append(row)
            if len(rows) > 5000:
                raise ValueError('Máximo 5000 filas')
        if not rows:
            raise ValueError('El CSV está vacío')
    except (UnicodeDecodeError, csv.Error, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    batch_id = str(uuid.uuid4())
    with Session.begin() as s:
        s.add(Batch(id=batch_id, filename=Path(file.filename or 'ventas.csv').name[:180], raw=rows, result={}))
        s.flush()
        s.add(Audit(batch_id=batch_id, event='uploaded', detail={'rows': len(rows)}))
    return {'id': batch_id, 'status': 'queued'}

@app.get('/api/batches')
def batches():
    with Session() as s:
        return [{'id': b.id, 'filename': b.filename, 'status': b.status, 'created_at': b.created_at,
                 'rows': len(b.raw)} for b in s.scalars(select(Batch).order_by(Batch.created_at.desc()).limit(100))]

@app.get('/api/batches/{batch_id}')
def detail(batch_id: str):
    with Session() as s:
        b = get_batch(s, batch_id)
        return {'id': b.id, 'filename': b.filename, 'status': b.status, 'raw': b.raw,
                'result': b.result, 'error': b.error,
                'audit': [{'event': a.event, 'detail': a.detail, 'created_at': a.created_at}
                          for a in s.scalars(select(Audit).where(Audit.batch_id == b.id).order_by(Audit.id))]}

@app.post('/api/batches/{batch_id}/retry')
def retry(batch_id: str):
    with Session.begin() as s:
        b = get_batch(s, batch_id, lock=True)
        if b.status != 'failed':
            raise HTTPException(409, 'Solo se reintentan lotes fallidos')
        b.status, b.error = 'queued', None
        s.add(Audit(batch_id=b.id, event='retry_requested', detail={}))
    return {'status': 'queued'}

@app.post('/api/batches/{batch_id}/publish')
def publish(batch_id: str):
    with Session.begin() as s:
        # Serialize publication across batches; the unique sales key is a second guard.
        if engine.dialect.name == 'postgresql':
            s.execute(text('SELECT pg_advisory_xact_lock(827410)'))
        b = get_batch(s, batch_id, lock=True)
        if b.status == 'published':
            return b.result['publication']
        if b.status != 'review':
            raise HTTPException(409, 'El lote todavía no está disponible para revisión')
        # Revalidate the complete candidate set immediately before publication.
        from app.quality import validate
        findings = validate(b.result['rows'])
        count = 0
        for finding in findings:
            if finding['issues']:
                continue
            row = finding['data']
            if s.get(Sale, row['sale_id']):
                finding['issues'] = ['already_published']
                finding['status'] = 'quarantine'
                continue
            s.add(Sale(sale_id=row['sale_id'], batch_id=b.id, branch=row['branch'], date=row['date'],
                       sku=row['sku'], quantity=int(row['quantity']), unit_price=row['unit_price'],
                       total=row['total'], detail=row))
            finding['status'] = 'published'
            count += 1
        result = dict(b.result)
        result['findings'] = findings
        result['publication'] = {'published': count, 'quarantine': sum(bool(f['issues']) for f in findings)}
        b.result = result
        b.status = 'published'
        s.add(Audit(batch_id=b.id, event='publication_approved', detail=result['publication']))
    return result['publication']

@app.get('/api/batches/{batch_id}/export')
def export(batch_id: str):
    with Session() as s:
        b = get_batch(s, batch_id)
        if not b.result:
            raise HTTPException(409, 'Análisis pendiente')
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(COLUMNS + ['status', 'issues'])
        for finding in b.result['findings']:
            # Avoid Excel formulas when inspecting quarantined input.
            values = [finding['data'].get(c, '') for c in COLUMNS]
            safe = ["'" + v if v.lstrip().startswith(('=', '+', '-', '@')) else v for v in values]
            writer.writerow(safe + [finding['status'], '|'.join(finding['issues'])])
    return Response('\ufeff' + output.getvalue(), media_type='text/csv; charset=utf-8',
                    headers={'Content-Disposition': 'attachment; filename="atlas_resultado.csv"'})

@app.get('/api/sales')
def sales():
    with Session() as s:
        return {'total': s.scalar(select(func.count()).select_from(Sale)),
                'items': [x.detail for x in s.scalars(select(Sale).order_by(Sale.sale_id).limit(200))]}
