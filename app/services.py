from datetime import datetime,timezone,date
from app.models import Offer
class DemoProviders:
    async def flights(self,r):
        base=(180+len(r.origin)*3+len(r.destination)*7)*r.travelers
        return [Offer(agent="FlightAgent",title="Удобный рейс с коротким временем в пути",price=base,currency=r.currency,score=.92,
          details={"departure":"09:30","arrival":"13:10","duration_hours":3.7,"stops":0,"baggage":r.baggage_required,"arrival_date":str(r.departure_date)}),
          Offer(agent="FlightAgent",title="Экономичный комбинированный маршрут",price=base*.78,currency=r.currency,score=.73,
          details={"departure":"06:40","arrival":"15:20","duration_hours":8.7,"stops":min(1,r.max_stops),"baggage":False,"arrival_date":str(r.departure_date)})]
    async def stays(self,r):
        nights=(r.return_date-r.departure_date).days; rate={"budget":42,"standard":68,"premium":95}.get(r.comfort_level,68)
        return [Offer(agent="AccommodationAgent",title="Центральный отель 3★",price=rate*nights,currency=r.currency,score=.91,
          details={"nights":nights,"check_in":"15:00","check_out":"11:00","amenities":["wifi","private_bathroom"],"location":"центр","cancellation":"free until 7 days"}),
          Offer(agent="AccommodationAgent",title="Апартаменты — экономичный вариант",price=rate*.72*nights,currency=r.currency,score=.76,
          details={"nights":nights,"check_in":"16:00","check_out":"10:00","amenities":["wifi"],"location":"пригород","cancellation":"non-refundable"})]
    async def experiences(self,r):
        days=(r.return_date-r.departure_date).days; n=r.travelers
        return [Offer(agent="LocalExperienceAgent",title="Культурный и гастрономический маршрут",price=(25+8*len(r.interests))*n*days,currency=r.currency,score=.93,
          details={"local_transport":20*n*days,"activities":["исторический центр","музей","местная кухня"],"daily_schedule":[{"day":i+1,"morning":"пешая обзорная прогулка","afternoon":"музей или экскурсия","evening":"местная кухня"} for i in range(days)]}),
          Offer(agent="LocalExperienceAgent",title="Самостоятельные прогулки и бесплатные локации",price=12*n*days,currency=r.currency,score=.75,
          details={"local_transport":10*n*days,"activities":["парки","площади","местные районы"],"daily_schedule":[{"day":i+1,"morning":"парк","afternoon":"исторический район","evening":"свободное время"} for i in range(days)]})]
    async def weather(self,r):
        far=(r.departure_date-date.today()).days>14
        return {"risk_level":"unknown" if far else "low","forecast_type":"seasonal estimate" if far else "demo forecast",
          "warnings":["Точный прогноз для удалённых дат недоступен; проверить ближе к поездке"] if far else [],
          "recommendations":["Подготовить indoor-альтернативы","Проверить официальные предупреждения перед выездом"],"checked_at":datetime.now(timezone.utc).isoformat()}
