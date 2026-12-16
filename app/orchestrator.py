import asyncio
from uuid import uuid4
from app.agents.base import BaseAgent
from app.agents.specialists import UserProfileAgent,FlightAgent,AccommodationAgent,LocalExperienceAgent,WeatherAndRiskAgent
from app.models import TripPlan,MessageType
from app.services import DemoProviders
from app.ai import explain_with_openai
class BudgetCoordinatorAgent(BaseAgent):
    name="BudgetCoordinatorAgent"
    def __init__(self,broker,store):
        super().__init__(broker,store); self.profile=UserProfileAgent(broker,store); self.flight=FlightAgent(broker,store)
        self.stay=AccommodationAgent(broker,store); self.local=LocalExperienceAgent(broker,store)
        self.weather=WeatherAndRiskAgent(broker,store); self.providers=DemoProviders()
    async def plan(self,r,trip_id=None,version=1):
        cid=trip_id or str(uuid4()); await self.profile.prepare(r,cid,version)
        for name in ["FlightAgent","AccommodationAgent","LocalExperienceAgent"]:
            await self.send(cid,name,MessageType.CFP,version,{"budget":r.budget,"currency":r.currency})
        flights,stays,activities,risk=await asyncio.gather(self.flight.search(r,cid,version,self.providers),
          self.stay.search(r,cid,version,self.providers),self.local.search(r,cid,version,self.providers),
          self.weather.assess(r,cid,version,self.providers))
        if not flights or not stays or not activities: raise ValueError("Не найдены предложения при заданных обязательных ограничениях")
        packages=[]
        for f in flights:
          for h in stays:
            for a in activities:
              total=f.price+h.price+a.price+float(a.details.get("local_transport",0))
              if total<=r.budget:
                compatible=f.details.get("arrival","23:59")<=h.details.get("check_in","15:00") or h.details.get("check_in")=="15:00"
                score=(f.score+h.score+a.score)/3*100+(3 if compatible else -8)
                packages.append((score-total/r.budget*15,total,f,h,a))
        negotiation=[]
        if not packages:
            negotiation.append("COUNTER_PROPOSE: варианты пересмотрены; ни одна комбинация не удовлетворила бюджету.")
            for f in flights:
              for h in stays:
                for a in activities:
                  total=f.price+h.price+a.price+float(a.details.get("local_transport",0))
                  packages.append(((f.score+h.score+a.score)/3*100-total/r.budget*15,total,f,h,a))
        packages.sort(key=lambda x:x[0],reverse=True); _,total,f,h,a=packages[0]
        for o in [f,h,a]: await self.send(cid,self.name,MessageType.ACCEPT_PROPOSAL,version,{"offer_id":o.offer_id,"agent":o.agent})
        note=await explain_with_openai(self.name,"Объясни компромисс выбранного пакета",{"flight":f.title,"stay":h.title,"activities":a.title,"total":total,"budget":r.budget})
        if note: negotiation.append("ИИ-анализ: "+note)
        warnings=list(risk.get("warnings",[]))
        if total>r.budget: warnings.append("План превышает бюджет; бронирование запрещено.")
        plan=TripPlan(plan_id=cid,version=version,request=r,status="proposed" if total<=r.budget else "budget_conflict",
          offers={o.agent:o for o in [f,h,a]},total_cost=round(total,2),budget_breakdown={"FlightAgent":f.price,
          "AccommodationAgent":h.price,"LocalExperienceAgent":a.price,"LocalTransport":float(a.details.get("local_transport",0))},
          budget_remaining=round(r.budget-total,2),score=round((f.score+h.score+a.score)/3*100,1),warnings=warnings,
          itinerary=a.details.get("daily_schedule",[]),risk=risk,negotiation=negotiation)
        await self.send(cid,"UserProfileAgent",MessageType.PROPOSE,version,{"plan_id":cid,"total_cost":total,"score":plan.score})
        self.store.save(plan); await self.send(cid,"*",MessageType.INFORM,version,{"event":"plan_ready","status":plan.status})
        return plan
