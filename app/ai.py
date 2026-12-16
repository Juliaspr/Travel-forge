"""Optional OpenAI Agents SDK: language analysis only, never authoritative prices/bookings."""
async def explain_with_openai(agent_name,task,context):
    from app.config import settings
    if not settings.use_openai or not settings.openai_api_key: return None
    import os
    os.environ["OPENAI_API_KEY"]=settings.openai_api_key
    try:
        from agents import Agent,Runner
        agent=Agent(name=agent_name,model=settings.openai_model,instructions=(
          "Ты специалист TravelForge. Анализируй только переданный контекст. Не выдумывай цены, наличие, погоду или бронирования. "
          "Не нарушай обязательные ограничения. Дай краткое объяснение на русском; расчёты и разрешения выполняет Python."))
        result=await Runner.run(agent,f"Задача: {task}\nКонтекст: {context}")
        return str(result.final_output)
    except Exception as exc: return f"OpenAI недоступен, использован детерминированный режим ({type(exc).__name__})."
