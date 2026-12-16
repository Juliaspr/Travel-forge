from contextlib import asynccontextmanager
from fastapi import FastAPI,HTTPException,WebSocket,WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from app.config import settings
from app.models import TripRequest,TripUpdate,BookRequest,MonitorRequest,CancelRequest,AgentMessage,MessageType
from app.store import store
from app.broker import RabbitBroker,InMemoryBroker
from app.orchestrator import BudgetCoordinatorAgent
broker=None; coordinator=None; sockets={}
@asynccontextmanager
async def lifespan(app):
    global broker,coordinator
    broker=RabbitBroker(settings.rabbitmq_url) if settings.use_rabbitmq else InMemoryBroker()
    if settings.use_rabbitmq:
        try: await broker.connect()
        except Exception: broker=InMemoryBroker()
    coordinator=BudgetCoordinatorAgent(broker,store)
    yield
    await broker.close()
app=FastAPI(title="TravelForge Pro",version="2.0.0",lifespan=lifespan)
app.mount("/static",StaticFiles(directory="app/static"),name="static")
@app.get("/")
async def home(): return FileResponse("app/static/index.html")
@app.get("/api/health")
async def health(): return {"api":"ok","rabbitmq":"connected" if getattr(broker,"connected",False) else "fallback_in_memory","openai_enabled":settings.use_openai and bool(settings.openai_api_key)}
@app.get("/api/agents")
async def agents():
    return {"agents":[{"name":"UserProfileAgent","role":"Профиль, ограничения и оценка соответствия"},{"name":"FlightAgent","role":"Перелёты, поезда, автобусы, расписание и багаж"},{"name":"AccommodationAgent","role":"Отели, апартаменты, удобства и заселение"},{"name":"LocalExperienceAgent","role":"Экскурсии, рестораны, активности и локальная логистика"},{"name":"WeatherAndRiskAgent","role":"Погода, сезонность, риски и альтернативы"},{"name":"BudgetCoordinatorAgent","role":"Переговоры, бюджет, совместимость и согласование"}]}
async def broadcast(tid,data):
    for ws in list(sockets.get(tid,[])):
        try: await ws.send_json(data)
        except Exception: sockets[tid].remove(ws)
@app.post("/api/trips/plan")
async def create_plan(req:TripRequest):
    try:
        p=await coordinator.plan(req); await broadcast(p.plan_id,{"type":"plan_ready","plan":p.model_dump(mode="json")}); return p
    except ValueError as e: raise HTTPException(422,str(e))
@app.get("/api/trips/{trip_id}")
async def get_trip(trip_id:str):
    p=store.get(trip_id)
    if not p: raise HTTPException(404,"Trip not found")
    return p
@app.get("/api/trips/{trip_id}/versions")
async def versions(trip_id:str):
    if trip_id not in store.versions: raise HTTPException(404,"Trip not found")
    return [p.model_dump(mode="json") for p in store.versions[trip_id]]
@app.patch("/api/trips/{trip_id}")
async def update_trip(trip_id:str,u:TripUpdate):
    old=store.get(trip_id)
    if not old: raise HTTPException(404,"Trip not found")
    data=old.request.model_dump(); data.update({k:v for k,v in u.model_dump().items() if v is not None})
    try: p=await coordinator.plan(TripRequest(**data),trip_id,old.version+1)
    except Exception as e: raise HTTPException(422,str(e))
    await broadcast(trip_id,{"type":"plan_updated","plan":p.model_dump(mode="json")}); return p
@app.post("/api/trips/{trip_id}/book")
async def book(trip_id:str,b:BookRequest):
    p=store.get(trip_id)
    if not p: raise HTTPException(404,"Trip not found")
    if not b.confirm: raise HTTPException(400,"Explicit confirmation required")
    if b.version!=p.version: raise HTTPException(409,"Stale plan version")
    if p.total_cost>p.request.budget: raise HTTPException(409,"Budget exceeded")
    if p.booking_status and all(x=="demo_confirmed" for x in p.booking_status.values()): return {"status":"already_processed","booking_status":p.booking_status}
    p.booking_status={k:"demo_confirmed" for k in p.offers}; p.status="demo_booking_confirmed"; store.save(p)
    return {"status":"demo_only_no_payment","booking_status":p.booking_status}
@app.post("/api/trips/{trip_id}/monitor")
async def monitor(trip_id:str,m:MonitorRequest):
    p=store.get(trip_id)
    if not p: raise HTTPException(404,"Trip not found")
    if m.event not in {"price_increase","flight_cancelled","bad_weather","hotel_unavailable"}: raise HTTPException(422,"Unsupported event")
    msg=AgentMessage(conversation_id=trip_id,sender="WeatherAndRiskAgent" if m.event=="bad_weather" else "FlightAgent",receiver="BudgetCoordinatorAgent",message_type=MessageType.INFORM,plan_version=p.version,payload={"event":m.event,"action":"replan"})
    store.add_message(msg); await broker.publish(msg)
    new=await coordinator.plan(p.request,trip_id,p.version+1); new.warnings.insert(0,f"Обнаружено событие {m.event}; выполнено повторное согласование.")
    store.save(new); await broadcast(trip_id,{"type":"replanned","plan":new.model_dump(mode="json")}); return new
@app.get("/api/trips/{trip_id}/cancellation-quote")
async def cancellation_quote(trip_id:str,component:str):
    p=store.get(trip_id)
    if not p: raise HTTPException(404,"Trip not found")
    if component not in p.offers: raise HTTPException(404,"Component not found")
    o=p.offers[component]; refundable=o.details.get("cancellation","free")!="non-refundable"
    return {"component":component,"offer":o.title,"cancellation_allowed":True,"estimated_refund":o.price if refundable else 0,"estimated_fee":0 if refundable else o.price,"note":"Демо-оценка, не условия реального поставщика."}
@app.post("/api/trips/{trip_id}/cancel")
async def cancel(trip_id:str,c:CancelRequest):
    p=store.get(trip_id)
    if not p: raise HTTPException(404,"Trip not found")
    if not c.confirm: raise HTTPException(400,"Explicit cancellation confirmation required")
    if c.version!=p.version: raise HTTPException(409,"Stale plan version")
    result={}
    for comp in c.components:
        if comp not in p.offers: raise HTTPException(404,f"Unknown component {comp}")
        p.cancellation_status[comp]="demo_cancelled"; result[comp]="demo_cancelled"
    p.status="partially_cancelled" if len(result)<len(p.offers) else "demo_cancelled"; store.save(p)
    return {"status":"demo_only","cancellations":result,"refund_tracking":"separate_not_processed"}
@app.get("/api/trips/{trip_id}/messages")
async def messages(trip_id:str):
    if trip_id not in store.versions: raise HTTPException(404,"Trip not found")
    return [m.model_dump(mode="json") for m in store.messages[trip_id]]
@app.websocket("/ws/trips/{trip_id}")
async def websocket_trip(ws:WebSocket,trip_id:str):
    await ws.accept(); sockets.setdefault(trip_id,[]).append(ws)
    try:
        await ws.send_json({"type":"connected","trip_id":trip_id})
        while True: await ws.receive_text()
    except WebSocketDisconnect:
        if ws in sockets.get(trip_id,[]): sockets[trip_id].remove(ws)
