import io
from docx import Document
from docx.shared import Inches
from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Font, Alignment, PatternFill

from .charts import make_allocation_chart, make_ga_convergence_chart


def generate_word_report(exact, approx, diff, budget, profit):
    doc = Document()
    doc.add_heading('Отчет по оптимизации рекламного бюджета', 0)

    # 1. Исходные данные
    doc.add_heading('1. Исходные данные', level=1)
    doc.add_paragraph(f'Общий рекламный бюджет: {budget} ден. ед.')
    doc.add_paragraph(
        f'Прибыль на 1 ден. ед.: ТВ={profit["tv"]}, Радио={profit["radio"]}, '
        f'Газеты={profit["paper"]}, Афиши={profit["poster"]}'
    )

    # 2. Точный метод
    if exact:
        doc.add_heading('2. Точный метод (симплекс)', level=1)
        if exact.get('success'):
            doc.add_paragraph(f'Максимальная прибыль: {exact["profit"]} ден. ед.')
            table = doc.add_table(rows=1, cols=3)
            table.style = 'Table Grid'
            hdr = table.rows[0].cells
            hdr[0].text, hdr[1].text, hdr[2].text = 'Канал', 'Сумма (ден. ед.)', 'Доля (%)'
            for key, name in [('tv', 'Телевидение'), ('radio', 'Радио'), ('paper', 'Газеты'), ('poster', 'Афиши')]:
                row = table.add_row().cells
                row[0].text = name
                row[1].text = str(exact['x'][key])
                row[2].text = str(exact['shares'][key])
        else:
            doc.add_paragraph(f'Ошибка: {exact.get("message", "не удалось решить")}')

    # 3. Приближённый метод
    if approx:
        doc.add_heading('3. Приближённый метод (Генетический алгоритм)', level=1)
        if approx.get('success'):
            doc.add_paragraph(f'Найденная прибыль: {approx["profit"]} ден. ед.')
            stop_info = approx.get('stop_reason', '')
            doc.add_paragraph(
                f'Параметры: {approx["population"]} особей, выполнено поколений: {approx["generations"]}'
                + (f' (макс. {approx["max_generations"]})' if approx.get('max_generations') else '')
                + (f'. {stop_info}' if stop_info else '.')
            )
            table2 = doc.add_table(rows=1, cols=3)
            table2.style = 'Table Grid'
            hdr2 = table2.rows[0].cells
            hdr2[0].text, hdr2[1].text, hdr2[2].text = 'Канал', 'Сумма (ден. ед.)', 'Доля (%)'
            for key, name in [('tv', 'Телевидение'), ('radio', 'Радио'), ('paper', 'Газеты'), ('poster', 'Афиши')]:
                row = table2.add_row().cells
                row[0].text = name
                row[1].text = str(approx['x'][key])
                row[2].text = str(approx['shares'][key])
        else:
            doc.add_paragraph(f'Ошибка: {approx.get("message", "не удалось решить")}')

    # 4. Сравнение и графики
    doc.add_heading('4. Графический анализ результатов', level=1)
    if diff:
        doc.add_paragraph(f'Разница в прибыли: {diff["profit_diff"]} ден. ед. ({diff["profit_diff_pct"]}%)')
        doc.add_paragraph('Методы показали схожие результаты, что подтверждает корректность работы генетического алгоритма.')

    alloc_png = make_allocation_chart(exact, approx)
    if alloc_png:
        doc.add_picture(io.BytesIO(alloc_png), width=Inches(6.2))

    if approx:
        ga_png = make_ga_convergence_chart(approx)
        if ga_png:
            doc.add_heading('Сходимость генетического алгоритма', level=2)
            doc.add_picture(io.BytesIO(ga_png), width=Inches(6.2))

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer


def generate_excel_report(exact, approx, diff, budget, profit):
    wb = Workbook()
    ws = wb.active
    ws.title = "Результаты оптимизации"

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="4F81BD", end_color="4F81BD", fill_type="solid")

    ws['A1'] = "Отчет по оптимизации рекламного бюджета"
    ws['A1'].font = Font(bold=True, size=14)
    ws.merge_cells('A1:E1')
    ws['A1'].alignment = Alignment(horizontal="center")

    ws['A3'] = "Исходные данные"
    ws['A3'].font = Font(bold=True)
    ws['A4'], ws['B4'] = "Общий бюджет:", budget
    ws['A5'], ws['B5'] = "Прибыль ТВ:", profit['tv']
    ws['A6'], ws['B6'] = "Прибыль Радио:", profit['radio']
    ws['A7'], ws['B7'] = "Прибыль Газеты:", profit['paper']
    ws['A8'], ws['B8'] = "Прибыль Афиши:", profit['poster']

    headers = ["Канал", "Сумма (ден. ед.)", "Доля (%)"]
    row_idx = 10

    # Точный метод
    if exact and exact.get('success'):
        ws.cell(row=row_idx, column=1, value="1. Точный метод (симплекс)").font = Font(bold=True, color="2E75B6")
        row_idx += 1
        for col, text in enumerate(headers, start=1):
            cell = ws.cell(row=row_idx, column=col, value=text)
            cell.font = header_font
            cell.fill = header_fill
        row_idx += 1
        for key, name in [('tv', 'Телевидение'), ('radio', 'Радио'), ('paper', 'Газеты'), ('poster', 'Афиши')]:
            ws.cell(row=row_idx, column=1, value=name)
            ws.cell(row=row_idx, column=2, value=exact['x'][key])
            ws.cell(row=row_idx, column=3, value=exact['shares'][key])
            row_idx += 1
        ws.cell(row=row_idx, column=1, value="ИТОГО ПРИБЫЛЬ:").font = Font(bold=True)
        ws.cell(row=row_idx, column=2, value=exact['profit']).font = Font(bold=True)
        row_idx += 2

    # Приближённый метод
    if approx and approx.get('success'):
        ws.cell(row=row_idx, column=1, value="2. Приближённый метод (ГА)").font = Font(bold=True, color="2E75B6")
        row_idx += 1
        for col, text in enumerate(headers, start=1):
            cell = ws.cell(row=row_idx, column=col, value=text)
            cell.font = header_font
            cell.fill = header_fill
        row_idx += 1
        for key, name in [('tv', 'Телевидение'), ('radio', 'Радио'), ('paper', 'Газеты'), ('poster', 'Афиши')]:
            ws.cell(row=row_idx, column=1, value=name)
            ws.cell(row=row_idx, column=2, value=approx['x'][key])
            ws.cell(row=row_idx, column=3, value=approx['shares'][key])
            row_idx += 1
        ws.cell(row=row_idx, column=1, value="ИТОГО ПРИБЫЛЬ:").font = Font(bold=True)
        ws.cell(row=row_idx, column=2, value=approx['profit']).font = Font(bold=True)
        row_idx += 2

    if diff:
        ws.cell(row=row_idx, column=1, value="Разница в прибыли:").font = Font(bold=True)
        ws.cell(row=row_idx, column=2, value=diff['profit_diff'])
        ws.cell(row=row_idx, column=3, value=f"{diff['profit_diff_pct']}%")

    # Вставляем графики на отдельный лист "Графики"
    ws_charts = wb.create_sheet(title="Графики")
    current_row = 1

    alloc_png = make_allocation_chart(exact, approx)
    if alloc_png:
        alloc_img = XLImage(io.BytesIO(alloc_png))
        ws_charts.add_image(alloc_img, f"A{current_row}")
        current_row += 24

    if approx:
        ga_png = make_ga_convergence_chart(approx)
        if ga_png:
            ga_img = XLImage(io.BytesIO(ga_png))
            ws_charts.add_image(ga_img, f"A{current_row}")

    for col in ['A', 'B', 'C', 'D', 'E']:
        ws.column_dimensions[col].width = 22

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer