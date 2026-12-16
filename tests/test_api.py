import pytest
from fastapi.testclient import TestClient
from app.main import app
from app import main
from app.broker import InMemoryBroker
from app.store import store
@pytest.fixture(autouse=True)
def reset_state():
    store.plans.clear(); store.versions.clear(); store.messages.clear(); main.broker=InMemoryBroker()
    from app.orchestrator import BudgetCoordinatorAgent
    main.coordinator=BudgetCoordinatorAgent(main.broker,store)
def sample():
    return {"origin":"Berlin","destination":"Rome","departure_date":"2027-05-10","return_date":"2027-05-14","travelers":2,"budget":1800,"currency":"EUR","interests":["culture","food"],"comfort_level":"standard","max_stops":1,"max_travel_hours":8,"required_amenities":["wifi"]}
def test_health():
    c=TestClient(app); assert c.get('/api/health').status_code==200
def test_plan_messages_versions():
    c=TestClient(app); r=c.post('/api/trips/plan',json=sample()); assert r.status_code==200
    p=r.json(); assert len(p['offers'])==3; assert len(c.get(f"/api/trips/{p['plan_id']}/messages").json())>0
    assert len(c.get(f"/api/trips/{p['plan_id']}/versions").json())==1
def test_booking_confirmation_and_version():
    c=TestClient(app); p=c.post('/api/trips/plan',json=sample()).json(); tid=p['plan_id']
    assert c.post(f'/api/trips/{tid}/book',json={'confirm':False,'version':1}).status_code==400
    assert c.post(f'/api/trips/{tid}/book',json={'confirm':True,'version':0}).status_code==409
    assert c.post(f'/api/trips/{tid}/book',json={'confirm':True,'version':1}).status_code==200
def test_update_and_monitor():
    c=TestClient(app); p=c.post('/api/trips/plan',json=sample()).json(); tid=p['plan_id']
    assert c.patch(f'/api/trips/{tid}',json={'budget':2200}).json()['version']==2
    assert c.post(f'/api/trips/{tid}/monitor',json={'event':'bad_weather'}).json()['version']==3
def test_cancel_needs_consent():
    c=TestClient(app); p=c.post('/api/trips/plan',json=sample()).json(); tid=p['plan_id']
    assert c.get(f'/api/trips/{tid}/cancellation-quote?component=FlightAgent').status_code==200
    assert c.post(f'/api/trips/{tid}/cancel',json={'components':['FlightAgent'],'confirm':False,'version':1}).status_code==400
    assert c.post(f'/api/trips/{tid}/cancel',json={'components':['FlightAgent'],'confirm':True,'version':1}).status_code==200
