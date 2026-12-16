import asyncio
from collections import defaultdict
class InMemoryBroker:
    def __init__(self): self.queues=defaultdict(asyncio.Queue); self.connected=True
    async def publish(self,msg): await self.queues[msg.receiver].put(msg)
    async def close(self): self.connected=False
class RabbitBroker:
    """RabbitMQ topic exchange and durable agent queues via aio-pika."""
    def __init__(self,url): self.url=url; self.connection=None; self.channel=None; self.exchange=None; self.connected=False
    async def connect(self):
        import aio_pika
        self.connection=await aio_pika.connect_robust(self.url)
        self.channel=await self.connection.channel(publisher_confirms=True)
        await self.channel.set_qos(prefetch_count=20)
        self.exchange=await self.channel.declare_exchange("travelforge.events",aio_pika.ExchangeType.TOPIC,durable=True)
        for name in ["UserProfileAgent","FlightAgent","AccommodationAgent","LocalExperienceAgent","WeatherAndRiskAgent","BudgetCoordinatorAgent"]:
            q=await self.channel.declare_queue("agent."+name,durable=True); await q.bind(self.exchange,routing_key="agent."+name)
        q=await self.channel.declare_queue("trip.events",durable=True); await q.bind(self.exchange,routing_key="trip.events")
        self.connected=True
    async def publish(self,msg):
        import aio_pika
        key="trip.events" if msg.receiver=="*" else "agent."+msg.receiver
        await self.exchange.publish(aio_pika.Message(msg.model_dump_json().encode(),delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
          message_id=msg.message_id,correlation_id=msg.conversation_id),routing_key=key)
    async def close(self):
        if self.connection: await self.connection.close()
        self.connected=False
