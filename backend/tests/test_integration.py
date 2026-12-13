import os
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from uuid import uuid4

BASE = os.environ.get('API_URL','http://backend:8000')


def call(path, data=None):
    req = Request(BASE+path, data=None if data is None else json.dumps(data).encode(), headers={'Content-Type':'application/json'})
    try:
        with urlopen(req, timeout=10) as response:  # nosec B310 - controlled local test URL
            return response.status,json.load(response)
    except HTTPError as error:
        return error.code,json.load(error)


def test_health():
    status, result = call('/health')
    assert status == 200 and result['database']=='connected'


def test_pos_updates_stock_and_loyalty_and_report():
    name = 'Test '+uuid4().hex
    _, before = call('/api/report?branch=1')
    status, product = call('/api/products', {'branch':1,'name':name,'price':1500,'stock':5})
    assert status == 201
    payload = {'branch':1,'product_id':product['id'],'quantity':2,'customer':name}
    status, sale = call('/api/sales',payload)
    assert status == 201 and sale['total']==3000 and sale['points']==3
    _, products = call('/api/products?branch=1')
    assert next(p for p in products if p['id']==product['id'])['stock']==3
    _, customers = call('/api/customers')
    assert next(c for c in customers if c['name']==name)['points']==3
    _, after = call('/api/report?branch=1')
    assert after['revenue']==before['revenue']+3000
    assert call('/api/sales',dict(payload,quantity=4))[0]==409
    assert call('/api/sales',dict(payload,branch=2))[0]==404
    assert call('/api/sales',dict(payload,quantity=0))[0]==400


def test_supplier_order():
    status, order = call('/api/orders',{'branch':2,'supplier':'Demo supplier','product':'Rice','quantity':10})
    assert status==201
    _, orders=call('/api/orders?branch=2')
    assert any(o['id']==order['id'] and o['status']=='Pending' for o in orders)
