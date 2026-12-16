from collections import defaultdict
class MemoryStore:
    """In-memory repository for the learning prototype; replace with PostgreSQL repository in production."""
    def __init__(self): self.plans={}; self.versions=defaultdict(list); self.messages=defaultdict(list)
    def save(self,p): self.plans[p.plan_id]=p; self.versions[p.plan_id].append(p.model_copy(deep=True))
    def get(self,i): return self.plans.get(i)
    def add_message(self,m): self.messages[m.conversation_id].append(m)
store=MemoryStore()
