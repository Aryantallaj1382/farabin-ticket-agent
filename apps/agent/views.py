from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.clickjacking import xframe_options_exempt

from .models import Conversation
from .service import AgentService


@xframe_options_exempt
def chat_page(request):
    """صفحه چت — هم به‌صورت مستقل و هم محتوای iframe ویجت شناور سایت."""
    return render(request, "agent/chat.html")


@csrf_exempt
def api_chat(request):
    """POST {session, message} → {reply, flow, step, ticket_code, meta}"""
    if request.method != "POST":
        return JsonResponse({"error": "فقط POST"}, status=405)
    import json

    body = json.loads(request.body or "{}")
    session = str(body.get("session") or "")[:64]
    text = str(body.get("message") or "").strip()
    if not session or not text:
        return JsonResponse({"error": "پارامتر ناقص"}, status=400)
    result = AgentService().handle(session, text)
    return JsonResponse(result)


@csrf_exempt
def api_reset(request):
    """شروع گفتگوی جدید برای یک session."""
    if request.method != "POST":
        return JsonResponse({"error": "فقط POST"}, status=405)
    import json

    body = json.loads(request.body or "{}")
    session = str(body.get("session") or "")[:64]
    if session:
        Conversation.objects.filter(session_key=session).delete()
    return JsonResponse({"ok": True})
