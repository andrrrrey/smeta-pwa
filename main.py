import os
import base64
import json
import anthropic
from fastapi import FastAPI, File, UploadFile, Form
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
import tempfile

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.mount("/static", StaticFiles(directory="static"), name="static")

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

SYSTEM_PROMPT = """Ты — строительный сметчик работающий в Нидерландах.

Тебе дан ШАБЛОН СМЕТЫ — список материалов для типового проекта закрытия террасы на крыше.
Твоя задача: на основе фото и чертежа заполнить количества в этом шаблоне.

ШАБЛОН (используй ТОЧНО эти названия, только адаптируй количества):
1. Балка (69*219*4200)
2. усб плата для крыши (250*125)
3. подкладочный слой рубероид 1
4. рубероид 2 слой
5. мастика битумный грунт
6. водостоки
7. труба водосток
8. бортики жел периметр
9. рейки (22*48*2100) шаг 60
10. шурупы по дереву
11. пенопласт (пол) 25 листов
12. стяжка цемент мешки
13. газоблоки 10ка
14. жел сетка
15. арматура
16. клей для блоков
17. металлопрофиль u75L (3m)
18. металлопрофиль C60
19. саморезы по металлу
20. дюбель гвозди
21. утеплитель вата
22. гипс листы (1200*2500)
23. лента банда
24. унифлот
25. шпаклевка мп75
26. финишная шпаклевка
27. краска
28. грунт
29. штук праймер
30. ламинат
31. плинтуса (2500)
32. дверь выход на улицу двухстворчатая
33. дверь в комнату
34. радиатор батарея
35. трубы жел для радиатора (д15 3м)
36. стыки и уголки
37. провода электрика (3*1,5 и 3*2,5)
38. розетки
39. выключатели
40. гофра электрика
41. фасад обшивка
42. фасад каркас
43. кронштейны/саморезы

ПРАВИЛА:
- Используй ТОЧНЫЕ названия из шаблона выше — не переименовывай
- Если позиция нужна — укажи количество (число) и цену в евро
- Если позиция точно не нужна для данного задания — убери её (не включай в JSON)
- Если количество неизвестно но позиция нужна — qty: null
- Цены в евро, нидерландские розничные (Gamma, Praxis, Bauhaus)
- В примечании укажи площадь или метраж откуда взято количество

Верни ТОЛЬКО валидный JSON без markdown:
{
  "items": [
    {
      "name": "точное название из шаблона",
      "qty": 10,
      "price": 22.50,
      "note": "пояснение или null"
    }
  ]
}"""


@app.get("/")
def index():
    return FileResponse("static/index.html")


@app.post("/analyze")
async def analyze(
    comment: str = Form(...),
    photos: List[UploadFile] = File(default=[]),
    pdf: Optional[UploadFile] = File(default=None),
):
    if not comment or not comment.strip():
        return JSONResponse({"error": "Заполните описание задания"}, status_code=400)

    if not ANTHROPIC_API_KEY:
        return JSONResponse({"error": "API ключ не задан"}, status_code=500)

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    content = []

    content.append({"type": "text", "text": f"Задание: {comment}"})

    for photo in photos[:8]:
        data = await photo.read()
        b64 = base64.b64encode(data).decode()
        content.append({
            "type": "image",
            "source": {"type": "base64", "media_type": photo.content_type or "image/jpeg", "data": b64}
        })

    if pdf and pdf.filename:
        data = await pdf.read()
        b64 = base64.b64encode(data).decode()
        content.append({
            "type": "document",
            "source": {"type": "base64", "media_type": "application/pdf", "data": b64}
        })

    content.append({"type": "text", "text": "Составь список материалов строго по заданию. Цены в евро, как в Gamma/Praxis/Bauhaus."})

    try:
        message = client.messages.create(
            model="claude-opus-4-5",
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": content}]
        )
        raw = message.content[0].text
        clean = raw.replace("```json", "").replace("```", "").strip()
        result = json.loads(clean)

        # Считаем total для каждой позиции
        for item in result.get("items", []):
            qty = item.get("qty")
            price = item.get("price") or 0
            item["total"] = round(price * qty, 2) if qty else None

        return JSONResponse(result)

    except json.JSONDecodeError:
        return JSONResponse({"error": "Не удалось разобрать ответ модели"}, status_code=500)
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


@app.post("/export")
async def export_xlsx(data: dict):
    items = data.get("items", [])

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Смета"

    # Стили
    header_fill = PatternFill("solid", fgColor="1A1A1A")
    header_font = Font(name="Arial", bold=True, color="E8A800", size=11)
    cell_font = Font(name="Arial", size=11)
    total_font = Font(name="Arial", bold=True, size=12)
    border = Border(
        bottom=Side(style="thin", color="DDDDDD"),
        left=Side(style="thin", color="DDDDDD"),
        right=Side(style="thin", color="DDDDDD"),
    )
    stripe_fill = PatternFill("solid", fgColor="FAF9F6")

    # Заголовок — как у клиента
    headers = ["Наименование", "Количество", "Цена единица", "Цена общ", "Примечание"]
    ws.append(headers)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border
    ws.row_dimensions[1].height = 28

    grand_total = 0.0
    for i, item in enumerate(items):
        qty = item.get("qty")
        price = item.get("price") or ""
        total = item.get("total")
        if total:
            grand_total += total

        row = [
            item.get("name", ""),
            qty if qty is not None else "",
            price,
            total if total else "",
            item.get("note") or "",
        ]
        ws.append(row)
        row_num = i + 2
        for cell in ws[row_num]:
            cell.font = cell_font
            cell.border = border
            cell.alignment = Alignment(vertical="center")
            if i % 2 == 1:
                cell.fill = stripe_fill
        ws[f"A{row_num}"].alignment = Alignment(vertical="center", wrap_text=True)
        ws.row_dimensions[row_num].height = 22

    # Итого
    last = len(items) + 2
    ws.append([])
    ws.append(["", "", "Итого", round(grand_total, 2), ""])
    total_row = last + 1
    for cell in ws[total_row]:
        cell.font = total_font
    ws[f"C{total_row}"].alignment = Alignment(horizontal="right")

    # Ширина колонок
    ws.column_dimensions["A"].width = 40
    ws.column_dimensions["B"].width = 12
    ws.column_dimensions["C"].width = 14
    ws.column_dimensions["D"].width = 14
    ws.column_dimensions["E"].width = 30

    with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
        wb.save(tmp.name)
        return FileResponse(
            tmp.name,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            filename="smeta.xlsx"
        )
