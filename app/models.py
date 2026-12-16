from datetime import date, datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4
from pydantic import BaseModel, Field, model_validator

def now(): return datetime.now(timezone.utc)
class MessageType(str, Enum):
    REQUEST="REQUEST"; CFP="CFP"; PROPOSE="PROPOSE"; COUNTER_PROPOSE="COUNTER_PROPOSE"
    ACCEPT_PROPOSAL="ACCEPT_PROPOSAL"; REJECT_PROPOSAL="REJECT_PROPOSAL"; INFORM="INFORM"
    REFUSE="REFUSE"; FAILURE="FAILURE"; CANCEL="CANCEL"
class AgentMessage(BaseModel):
    message_id: str = Field(default_factory=lambda: str(uuid4()))
    conversation_id: str; sender: str; receiver: str; message_type: MessageType; plan_version: int
    in_reply_to: str|None=None; created_at: datetime=Field(default_factory=now)
    expires_at: datetime|None=None; payload: dict[str,Any]=Field(default_factory=dict)
class TripRequest(BaseModel):
    origin:str=Field(min_length=2); destination:str=Field(min_length=2)
    departure_date:date; return_date:date; travelers:int=Field(default=1,ge=1,le=20)
    budget:float=Field(gt=0); currency:str="EUR"; interests:list[str]=Field(default_factory=lambda:["culture"])
    comfort_level:str="standard"; max_stops:int=Field(default=1,ge=0,le=5)
    max_travel_hours:float=Field(default=12,gt=0,le=72); required_amenities:list[str]=Field(default_factory=list)
    must_have_activities:list[str]=Field(default_factory=list); baggage_required:bool=True; flexible_dates:bool=False
    @model_validator(mode="after")
    def valid_dates(self):
        if self.return_date<=self.departure_date: raise ValueError("return_date должна быть позже departure_date")
        return self
class TripUpdate(BaseModel):
    budget:float|None=Field(default=None,gt=0); interests:list[str]|None=None
    departure_date:date|None=None; return_date:date|None=None; flexible_dates:bool|None=None
class BookRequest(BaseModel): confirm:bool=False; version:int
class MonitorRequest(BaseModel): event:str
class CancelRequest(BaseModel): components:list[str]; confirm:bool=False; version:int
class Offer(BaseModel):
    offer_id:str=Field(default_factory=lambda:str(uuid4())); agent:str; title:str; price:float; currency:str
    score:float=0; details:dict[str,Any]=Field(default_factory=dict); conditions:list[str]=Field(default_factory=list)
    checked_at:datetime=Field(default_factory=now); valid_until:datetime|None=None; status:str="proposed"
class TripPlan(BaseModel):
    plan_id:str; version:int; request:TripRequest; status:str; offers:dict[str,Offer]; total_cost:float
    budget_breakdown:dict[str,float]; budget_remaining:float; score:float; warnings:list[str]=Field(default_factory=list)
    itinerary:list[dict[str,Any]]=Field(default_factory=list); risk:dict[str,Any]=Field(default_factory=dict)
    negotiation:list[str]=Field(default_factory=list); booking_status:dict[str,str]=Field(default_factory=dict)
    cancellation_status:dict[str,str]=Field(default_factory=dict); created_at:datetime=Field(default_factory=now)
