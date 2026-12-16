from app.agents.base import BaseAgent
from app.models import MessageType
class UserProfileAgent(BaseAgent):
    name="UserProfileAgent"
    async def prepare(self,r,cid,v):
        profile={"origin":r.origin,"destination":r.destination,"dates":[str(r.departure_date),str(r.return_date)],
          "travelers":r.travelers,"budget":r.budget,"currency":r.currency,"interests":r.interests,
          "hard_constraints":{"max_stops":r.max_stops,"max_travel_hours":r.max_travel_hours,
          "required_amenities":r.required_amenities,"must_have_activities":r.must_have_activities}}
        await self.send(cid,"BudgetCoordinatorAgent",MessageType.INFORM,v,{"profile_ready":True,"profile":profile})
class FlightAgent(BaseAgent):
    name="FlightAgent"
    async def search(self,r,cid,v,providers):
        await self.send(cid,self.name,MessageType.CFP,v,{"task":"transport","max_stops":r.max_stops})
        offers=await providers.flights(r)
        offers=[o for o in offers if o.details["stops"]<=r.max_stops and o.details["duration_hours"]<=r.max_travel_hours]
        for o in offers: await self.send(cid,"BudgetCoordinatorAgent",MessageType.PROPOSE,v,o.model_dump(mode="json"))
        if offers:
            best=min(offers,key=lambda x:x.price)
            await self.send(cid,"AccommodationAgent",MessageType.INFORM,v,{"arrival_time":best.details["arrival"],"arrival_date":best.details["arrival_date"]})
            await self.send(cid,"LocalExperienceAgent",MessageType.INFORM,v,{"arrival_time":best.details["arrival"]})
        return offers
class AccommodationAgent(BaseAgent):
    name="AccommodationAgent"
    async def search(self,r,cid,v,providers):
        await self.send(cid,self.name,MessageType.CFP,v,{"task":"accommodation","dates":[str(r.departure_date),str(r.return_date)]})
        offers=await providers.stays(r)
        offers=[o for o in offers if set(r.required_amenities).issubset(set(o.details.get("amenities",[])))]
        for o in offers: await self.send(cid,"BudgetCoordinatorAgent",MessageType.PROPOSE,v,o.model_dump(mode="json"))
        return offers
class LocalExperienceAgent(BaseAgent):
    name="LocalExperienceAgent"
    async def search(self,r,cid,v,providers):
        await self.send(cid,self.name,MessageType.CFP,v,{"task":"activities","interests":r.interests})
        offers=await providers.experiences(r)
        for o in offers: await self.send(cid,"BudgetCoordinatorAgent",MessageType.PROPOSE,v,o.model_dump(mode="json"))
        return offers
class WeatherAndRiskAgent(BaseAgent):
    name="WeatherAndRiskAgent"
    async def assess(self,r,cid,v,providers):
        await self.send(cid,self.name,MessageType.REQUEST,v,{"task":"weather_and_risk","destination":r.destination})
        result=await providers.weather(r); await self.send(cid,"BudgetCoordinatorAgent",MessageType.INFORM,v,result); return result
