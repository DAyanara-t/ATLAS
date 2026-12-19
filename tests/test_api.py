from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from app.main import app
from app.worker import process_one

ROOT = Path(__file__).resolve().parents[1]

def upload(client, name='ventas_demo.csv'):
    content = (ROOT/'data'/name).read_bytes()
    response = client.post('/api/batches', files={'file': (name, content, 'text/csv')})
    assert response.status_code == 201
    return response.json()['id']

def test_full_flow_and_idempotent_publication():
    with TestClient(app) as c:
        first = upload(c)
        assert c.post(f'/api/batches/{first}/publish').status_code == 409
        assert process_one()
        detail = c.get(f'/api/batches/{first}').json()
        assert detail['status'] == 'review'
        assert detail['result']['after']['ready'] == 6
        for _ in range(2):
            published = c.post(f'/api/batches/{first}/publish')
            assert published.json() == {'published': 6, 'quarantine': 6}
        assert c.get('/api/sales').json()['total'] == 6
        second = upload(c)
        process_one()
        assert c.post(f'/api/batches/{second}/publish').json() == {'published': 0, 'quarantine': 12}
        assert c.get('/api/sales').json()['total'] == 6
        assert len(c.get(f'/api/batches/{first}').json()['raw']) == 12
        assert c.get(f'/api/batches/{first}/export').status_code == 200

def test_malformed_csv_and_empty_file():
    with TestClient(app) as c:
        for data in [b'', b'bad,headers\n1,2\n', b'sale_id,branch,date,sku,quantity,unit_price,total\n1,LIMA\n']:
            assert c.post('/api/batches', files={'file': ('bad.csv', data)}).status_code == 422
        assert c.post('/api/batches', files={'file': ('big.csv', b'x'*1_000_001)}).status_code == 413

def test_llm_failure_is_visible_and_can_be_retried(monkeypatch):
    import app.worker as worker
    def fail(rows):
        raise RuntimeError('provider down')
    original = worker.run_quality
    with TestClient(app) as c:
        batch = upload(c)
        monkeypatch.setattr(worker, 'run_quality', fail)
        worker.process_one()
        assert c.get(f'/api/batches/{batch}').json()['status'] == 'failed'
        assert c.post(f'/api/batches/{batch}/retry').status_code == 200
        monkeypatch.setattr(worker, 'run_quality', original)
        worker.process_one()
        assert c.get(f'/api/batches/{batch}').json()['status'] == 'review'
