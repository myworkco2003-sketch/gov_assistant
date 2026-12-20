import httpx

URL = "http://127.0.0.1:8000/api/chat"

QUESTIONS = [
    # (السؤال، المفروض ينجاوب؟)
    ("شو الأوراق المطلوبة لفض الختم عن مخالفة بناء؟", True),
    ("كم رسوم تصريح حفر؟", True),
    ("وين أقدم طلب براءة ذمة؟", True),
    ("شو خطوات بيان وضع شقة سكنية؟", True),
    ("كيف أقدم شكوى؟", True),
    ("محلولية كيف أقدم؟", True),
    ("كيف أجدد الترخيص؟", True),
    ("كيف بجدد جواز السفر؟", False),
    ("شو الطقس اليوم؟", False),
    ("مين رئيس الوزراء؟", False),
    ("كيف بطبخ مجدرة؟", False),
]

print("المفروض | الحالة | المسافة | الخدمة الأقرب | السؤال")
for question, should in QUESTIONS:
    r = httpx.post(URL, json={"message": question}, timeout=120)
    d = r.json()
    dbg = d.get("debug") or {}
    dist = dbg.get("best_distance")
    dist_txt = f"{dist:.3f}" if isinstance(dist, (int, float)) else "-"
    want = "يجاوب" if should else "يرفض"
    print(f"{want} | {d.get('mode', r.status_code)} | {dist_txt} | {dbg.get('best_service')} | {question}")