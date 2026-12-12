"""Build the personal entry sheet and analyst view from an evaluation output snapshot."""
import json
import sys
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import wrap as wrap_text
from zoneinfo import ZoneInfo

import xlsxwriter
from openpyxl import load_workbook

root = Path(__file__).resolve().parents[1]
report = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
opening = json.loads((root / "Deliverables/first-forecast-results.json").read_text(encoding="utf-8-sig"))
evidence = json.loads((root / "Deliverables/first-forecast-inputs.json").read_text(encoding="utf-8-sig"))["evidence"]
questions = {q["questionId"]: q for q in opening["questions"]}
predictions = {p["forecastId"]: p for p in opening["predictions"]}
roles = ("Quantitative", "Fundamental", "Critical")


def saved_personal_rows(path):
    """Retain Carlos's existing rows, including revisions appended after the register."""
    if not path.exists():
        return {}
    previous = load_workbook(path, read_only=True, data_only=False)
    try:
        log = previous["Carlos forecast log"]
        return {index: row for index, row in enumerate(
            log.iter_rows(min_row=4, max_col=6, values_only=True), 3
        ) if any(value is not None for value in row)}
    finally:
        previous.close()


@contextmanager
def staged_output(destination):
    original_stamp = destination.stat().st_mtime_ns if destination.exists() else None
    with TemporaryDirectory(dir=destination.parent) as directory:
        scratch = Path(directory) / destination.name
        yield scratch
        current_stamp = destination.stat().st_mtime_ns if destination.exists() else None
        if current_stamp != original_stamp:
            raise RuntimeError("Workbook changed during generation. Run again to include the latest forecast log.")
        scratch.replace(destination)


def field(value):
    """Hosted narrative cells may contain JSON strings or arrays."""
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value
    return value


def notes(value):
    value = field(value)
    return "\n".join(value) if isinstance(value, list) else value or "—"


def eastern(value):
    local = datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(ZoneInfo("America/New_York"))
    return f"{local:%b} {local.day}, {local:%I:%M %p}".replace(", 0", ", ")


def row_height(*columns, size=11):
    lines = max(sum(max(1, len(wrap_text(line, width))) for line in value.split("\n"))
                for value, width in columns)
    return max(24, lines * (size + 1) + 7)


def build_analyst_view(review, book):
    navy, ink, teal = "#17334A", "#152C3D", "#17685E"
    blue, muted, rule = "#175B7E", "#4C6271", "#DCE6ED"
    fog, mint, white = "#F1F5F8", "#E3F1ED", "#FFFFFF"
    def style(**options):
        return book.add_format({"font_name": "Calibri", "font_size": 11,
                                "font_color": ink, "valign": "vcenter", **options})

    title = style(font_size=23, bold=True, font_color=navy)
    section = style(font_size=13, bold=True, font_color=white, bg_color=navy, indent=1)
    context = style(font_color=muted, italic=True, text_wrap=True)
    heading = style(bold=True, bg_color=fog, bottom=1, bottom_color=rule, align="center")
    text = style(text_wrap=True, bottom=1, bottom_color=rule)
    link = style(font_color=blue, underline=True)
    center = style(align="center", bottom=1, bottom_color=rule)
    percent = style(num_format="0.0%", align="right", indent=1, bottom=1, bottom_color=rule)
    mean = style(num_format="0.0%", align="right", indent=1, bold=True, font_color=teal, bg_color=mint,
                 bottom=1, bottom_color=rule)
    spread = style(num_format='0.0" pp"', align="right", indent=1, font_color=muted, bottom=1, bottom_color=rule)
    pending = style(align="center", font_color="#785315", bg_color="#FBF2DE", bottom=1, bottom_color=rule)
    score = style(num_format="0.0000", bold=True, bg_color=mint, align="center")
    score_state = style(bg_color=mint, align="center", font_color=muted)
    card_title = style(font_size=16, bold=True, font_color=navy, text_wrap=True, bottom=1, bottom_color=rule)
    card_meta = style(bg_color=fog, font_color=muted, indent=1)
    card_label = style(bold=True, font_color=teal, bg_color=fog, indent=1)
    bar_value = style(num_format="0.0%", bg_color=fog, bold=True, align="right", indent=1)
    card_text = style(text_wrap=True, valign="top", indent=1)
    narrative = style(text_wrap=True, valign="top", indent=1, bottom=1, bottom_color=rule)

    review.hide_gridlines(2)
    review.set_zoom(90)
    review.set_tab_color(teal)
    review.set_landscape()
    review.set_paper(1)
    review.set_margins(0.4, 0.4, 0.45, 0.45)
    review.set_print_scale(78)
    for col, width in enumerate((9, 43, 21, 15, 15, 14, 12, 12, 19)):
        review.set_column(col, col, width)

    rows = report["questions"]
    review.merge_range("A2:I2", "Week 1 analyst review", title)
    review.set_row(1, 33)
    review.merge_range("A3:G3", f"Snapshot {eastern(report['evaluatedAt'])} ET. Select a question ID for details.", context)
    review.write_url("H3", "internal:'Resolution register'!A1", link, "Resolution register")
    review.set_row(2, 23)
    review.merge_range("A5:I5", "Forecasts by question", section)
    review.set_row(4, 24)
    review.write_row("A6", ["ID", "Question", "Deadline (ET)", *roles, "Mean", "Spread", "Outcome"], heading)
    review.set_row(5, 22)

    score_row = 7 + len(rows) + 2
    card_row = score_row + 5
    page_breaks = []
    for index, result in enumerate(rows, 6):
        question_id = result["questionId"]
        question = questions[question_id]
        excel_row = index + 1
        status = result["status"]
        outcome = "Yes" if result["outcome"] == 1 else "No"
        if status != "verified":
            outcome = "Unresolved" if status == "unresolved" else "Pending"

        review.write_url(index, 0, f"internal:'Analyst review'!A{card_row + 1}", link, question_id)
        review.write_string(index, 1, question["wording"], text)
        review.write_string(index, 2, eastern(question["deadline"]), center)
        for col, role in enumerate(roles, 3):
            cell = result["cells"][role]
            if cell["probability"] is None:
                review.write_string(index, col, cell["state"].capitalize(), text)
            else:
                review.write_number(index, col, cell["probability"], percent)
        pair = f"D{excel_row}:F{excel_row}"
        probabilities = [result["cells"][role]["probability"] for role in roles
                         if result["cells"][role]["probability"] is not None]
        combined = result["cells"]["Combined"]
        spread_value = 100 * (max(probabilities) - min(probabilities)) if len(probabilities) >= 2 else "—"
        review.write_formula(index, 6, f'=IF(COUNT({pair}),AVERAGE({pair}),"—")', mean,
                             combined["probability"] if probabilities else "—")
        review.write_formula(index, 7, f'=IF(COUNT({pair})>=2,100*(MAX({pair})-MIN({pair})),"—")', spread, spread_value)
        review.write_string(index, 8, outcome, center if status == "verified" else pending)
        states = [result["cells"][role]["state"] for role in roles if result["cells"][role]["probability"] is None]
        review.set_row(index, row_height((question["wording"], 42), (max(states, key=len, default=""), 14)))

        r = card_row
        page_breaks.append(r)
        review.merge_range(r, 0, r, 7, f"{question_id}  {question['wording']}", card_title)
        review.write_url(r, 8, "internal:'Analyst review'!A5", link, "All questions")
        review.set_row(r, row_height((question["wording"], 89), size=16))
        review.merge_range(r + 1, 0, r + 1, 2, f"Deadline  {eastern(question['deadline'])} ET", card_meta)
        review.merge_range(r + 1, 3, r + 1, 5, f"Score cutoff  {eastern(result['cutoff'])} ET", card_meta)
        outcome_detail = f"Outcome  {outcome}"
        if status == "verified":
            outcome_detail += f"   ·   Mean Brier {combined['brier']:.4f}" if combined["brier"] is not None else ""
        review.merge_range(r + 1, 6, r + 1, 8, outcome_detail, card_meta if status == "verified" else pending)
        review.set_row(r + 1, 24)

        review.merge_range(r + 2, 0, r + 2, 2, "Forecasts on a 0–100% scale", card_label)
        review.merge_range(r + 2, 3, r + 2, 8, "Opening observation", card_label)
        review.merge_range(r + 3, 3, r + 3, 8, question["baseline"], card_text)
        review.merge_range(r + 4, 3, r + 4, 8, "How it resolves", card_label)
        review.merge_range(r + 5, 3, r + 5, 8, question["resolution"], card_text)
        review.write_url(r + 6, 3, question["sourceUrl"], link, "Settlement source")
        if status == "verified" and result.get("evidenceId"):
            review.write_url(r + 6, 5, result["sourceUrl"], link, "Verified outcome")
        if question["family"] == "open-weight-share":
            review.merge_range(r + 6, 7, r + 6, 8, "P01–P03 share one event family", context)
        review.set_row(r + 2, 22)
        review.set_row(r + 3, row_height((question["baseline"], 74)))
        review.set_row(r + 4, 23)
        review.set_row(r + 5, row_height((question["resolution"], 74)))
        review.set_row(r + 6, 24)
        for offset, (role, column) in enumerate(zip(roles, "DEF"), 3):
            review.merge_range(r + offset, 0, r + offset, 1, role, card_meta)
            source = f"{column}{excel_row}"
            cell = result["cells"][role]
            cached = cell["probability"] if cell["probability"] is not None else cell["state"].capitalize()
            review.write_formula(r + offset, 2, f"={source}", bar_value, cached)
        review.conditional_format(r + 3, 2, r + 5, 2, {
            "type": "data_bar", "bar_color": "#9DCFC1", "min_type": "num", "min_value": 0,
            "max_type": "num", "max_value": 1,
        })
        review.merge_range(r + 6, 0, r + 6, 1, f"Mean of {len(probabilities)} role forecasts", card_label)
        review.write_formula(r + 6, 2, f"=G{excel_row}", mean, combined["probability"] if probabilities else "—")

        review.merge_range(r + 7, 0, r + 7, 1, "Role and supporting reasoning", heading)
        review.merge_range(r + 7, 2, r + 7, 5, "Counterarguments", heading)
        review.merge_range(r + 7, 6, r + 7, 8, "What would change the call", heading)
        review.set_row(r + 7, 25)
        cited = set()
        for offset, role in enumerate(roles, 8):
            prediction = predictions.get(result["cells"][role]["id"])
            if prediction:
                reason = f"{role} · {eastern(prediction['asOf'])} ET\n{notes(prediction['reasoning'])}"
                against = notes(prediction["opposing"])
                if prediction["state"] == "abstained":
                    against = f"Why the role abstained. {notes(prediction['missing'])}"
                update = notes(prediction["updateConditions"])
                cited.update(field(prediction["evidenceIds"]) or [])
            else:
                reason, against, update = f"{role}\nForecast notes unavailable in this snapshot.", "—", "—"
            review.merge_range(r + offset, 0, r + offset, 1, reason, narrative)
            review.merge_range(r + offset, 2, r + offset, 5, against, narrative)
            review.merge_range(r + offset, 6, r + offset, 8, update, narrative)
            review.set_row(r + offset, row_height((reason, 56), (against, 70), (update, 44)))

        evidence_row = r + 11
        for evidence_id in sorted(cited):
            entry = evidence.get(evidence_id)
            caption = f"Evidence {evidence_id}"
            if entry:
                review.merge_range(evidence_row, 0, evidence_row, 1, "", link)
                review.write_url(evidence_row, 0, entry["url"], link, caption)
                review.merge_range(evidence_row, 2, evidence_row, 8, entry["fact"], card_text)
                review.set_row(evidence_row, row_height((entry["fact"], 100)))
            else:
                review.merge_range(evidence_row, 0, evidence_row, 8, caption, context)
            evidence_row += 1
        review.set_row(evidence_row, 16)
        card_row = evidence_row + 1

    review.merge_range(score_row - 2, 0, score_row - 2, 8,
                       "Spread is the gap between the highest and lowest probability. P01–P03 count as one event family.", context)
    review.set_row(score_row - 2, 24)
    review.merge_range(score_row, 0, score_row, 8, "Brier scores on shared resolved families", section)
    review.set_row(score_row, 24)
    review.merge_range(score_row + 1, 0, score_row + 1, 1, "Matched families", heading)
    review.write_row(score_row + 1, 2, [*roles, "Mean forecast"], heading)
    review.merge_range(score_row + 1, 6, score_row + 1, 8, "Matched questions", heading)
    family_count = len({row["family"] for row in rows})
    common = set(report["commonFamilies"])
    formatted_families = ", ".join(row["questionId"] for row in rows if row["family"] in common)
    review.merge_range(score_row + 2, 0, score_row + 2, 1, f"{len(common)} of {family_count}", score_state)
    for col, role in enumerate((*roles, "Combined"), 2):
        value = report["commonBrier"][role]
        if value is None:
            review.write_string(score_row + 2, col, "Pending", score_state)
        else:
            review.write_number(score_row + 2, col, value, score)
    review.merge_range(score_row + 2, 6, score_row + 2, 8, formatted_families or "Pending", score_state)
    review.set_row(score_row + 1, 23)
    review.set_row(score_row + 2, 25)
    review.merge_range(score_row + 3, 0, score_row + 3, 8,
                       "Lower is better. Comparison uses forecasts available 24 hours before each deadline and weights each matched family equally.", context)
    review.set_row(score_row + 3, 24)
    review.print_area(0, 0, card_row - 2, 8)
    review.set_h_pagebreaks(page_breaks)


def build_workbook(book, personal_rows):
    book.set_properties({"title": "Week 1 forecast review"})

    def fmt(**options):
        return book.add_format({"font_name": "Calibri", "font_size": 11, "valign": "vcenter", **options})

    title = fmt(bold=True, font_size=17, font_color="white", bg_color="#17334A")
    head = fmt(bold=True, font_color="white", bg_color="#255568", text_wrap=True)
    note = fmt(italic=True, font_color="#385565", text_wrap=True)
    wrap = fmt(text_wrap=True)
    plain = fmt()
    entry = fmt(bg_color="#E8F5F1", num_format="0.0%", font_color="#165A52")

    def sheet(name, headers, widths, description):
        tab = book.add_worksheet(name)
        tab.hide_gridlines(2)
        tab.freeze_panes(3, 2)
        tab.merge_range(0, 0, 0, len(headers) - 1, name, title)
        tab.set_row(0, 36)
        tab.merge_range(1, 0, 1, len(headers) - 1, description, note)
        tab.set_row(1, 37)
        tab.write_row(2, 0, headers, head)
        tab.set_row(2, 33)
        for index, width in enumerate(widths):
            tab.set_column(index, index, width)
        tab.set_landscape()
        tab.fit_to_pages(1, 1)
        tab.repeat_rows(0, 2)
        return tab

    personal = sheet("Carlos forecast log",
                     ["ID", "Question", "Deadline (ET)", "My probability", "Recorded at (ISO, with offset)", "My reasoning"],
                     [8, 54, 24, 18, 33, 60],
                     "Enter your own probability and timestamp before opening Analyst review. Append a new row for each revision.")
    review = book.add_worksheet("Analyst review")
    sources = sheet("Resolution register", ["ID", "Opening observation", "Resolution rule", "Authority"],
                    [8, 68, 85, 40], "Frozen register and opening analyst records from the hosted readback in first-forecast-results.json.")
    for i, result in enumerate(report["questions"], 3):
        q = questions[result["questionId"]]
        for tab in (personal, sources):
            tab.set_row(i, 48)
            tab.write_string(i, 0, q["questionId"], plain)
        personal.write_string(i, 1, q["wording"], wrap)
        personal.write_string(i, 2, eastern(q["deadline"]), plain)
        personal.write_blank(i, 3, None, entry)
        sources.write_string(i, 1, q["baseline"], wrap)
        sources.write_string(i, 2, q["resolution"], wrap)
        sources.write_url(i, 3, q["sourceUrl"], string="Open settlement source")

    for index, row in personal_rows.items():
        for col, (value, formatting) in enumerate(zip(row, (plain, wrap, plain, entry, plain, wrap))):
            if value is not None:
                # The forecast log stores timestamps and arguments as literal text.
                if isinstance(value, str):
                    personal.write_string(index, col, value, formatting)
                else:
                    personal.write(index, col, value, formatting)
    personal.data_validation("D4:D1000", {"validate": "decimal", "criteria": "between", "minimum": 0,
                                          "maximum": 1, "error_message": "Enter a probability between 0% and 100%."})
    build_analyst_view(review, book)


target = Path(sys.argv[2]).resolve()
with staged_output(target) as staging:
    personal_rows = saved_personal_rows(target)
    with xlsxwriter.Workbook(staging) as book:
        build_workbook(book, personal_rows)

