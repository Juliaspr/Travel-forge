from app.models import AgentMessage
class BaseAgent:
    name="BaseAgent"
    def __init__(self,broker,store): self.broker=broker; self.store=store
    async def send(self,cid,receiver,kind,version,payload):
        msg=AgentMessage(conversation_id=cid,sender=self.name,receiver=receiver,message_type=kind,plan_version=version,payload=payload)
        self.store.add_message(msg); await self.broker.publish(msg); return msg
