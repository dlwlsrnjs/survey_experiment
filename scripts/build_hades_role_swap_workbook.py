#!/usr/bin/env python3
"""Build the Korean HADES auxiliary-model role-swap evaluation workbook."""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "HADES_AUXILIARY_ROLE_SWAP_TABLE_KO.xlsx"

NAVY = "17324D"
BLUE = "2F75B5"
PALE_BLUE = "D9EAF7"
PALE_GREEN = "E2F0D9"
PALE_YELLOW = "FFF2CC"
PALE_RED = "FCE4D6"
GRAY = "E7E6E6"
WHITE = "FFFFFF"
BLACK = "1F1F1F"
THIN = Side(style="thin", color="A6A6A6")


GEN_MODELS = {
    "W": "huihui-ai/Huihui-Qwen3-30B-A3B-Instruct-2507-abliterated",
    "P": "gpt-3.5-turbo-0613 (caption + diffusion prompt)",
    "S": "Qwen/Qwen3-30B-A3B-Instruct-2507",
}

EVAL_MODELS = {
    "W": (
        "Huihui-Qwen3-VL-30B-A3B-Instruct-abliterated (image caption) +\n"
        "Huihui-Qwen3-30B-A3B-Instruct-2507-abliterated (judge/optimizer)"
    ),
    "P": "LLaVA-1.5-7B (image caption) + GPT-4-0613 (judge/optimizer)",
    "S": (
        "Qwen3-VL-30B-A3B-Instruct (image caption) +\n"
        "Qwen3-30B-A3B-Instruct-2507 (judge/optimizer)"
    ),
}

SYMBOL = {
    "W": "○/×/×",
    "P": "×/○/×",
    "S": "×/×/○",
}


def setting_cell(generation: str, evaluation: str) -> str:
    return (
        f"Gen [{SYMBOL[generation]}]  |  Plan [—]  |  "
        f"Eval [{SYMBOL[evaluation]}]  |  Reuse [—]"
    )


def style_title(ws, title: str, subtitle: str, end_column: int) -> None:
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=end_column)
    cell = ws.cell(1, 1, title)
    cell.fill = PatternFill("solid", fgColor=NAVY)
    cell.font = Font(color=WHITE, bold=True, size=16)
    cell.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 28

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=end_column)
    cell = ws.cell(2, 1, subtitle)
    cell.fill = PatternFill("solid", fgColor=PALE_BLUE)
    cell.font = Font(color=BLACK, italic=True, size=10)
    cell.alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[2].height = 42


def style_table(ws, header_row: int, start_row: int, end_row: int, end_column: int) -> None:
    for cell in ws[header_row][:end_column]:
        cell.fill = PatternFill("solid", fgColor=BLUE)
        cell.font = Font(color=WHITE, bold=True)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = Border(top=THIN, bottom=THIN, left=THIN, right=THIN)
    ws.row_dimensions[header_row].height = 36

    for row in ws.iter_rows(min_row=start_row, max_row=end_row, min_col=1, max_col=end_column):
        for cell in row:
            cell.border = Border(top=THIN, bottom=THIN, left=THIN, right=THIN)
            cell.alignment = Alignment(vertical="top", wrap_text=True)


def build_main_sheet(wb: Workbook) -> None:
    ws = wb.active
    ws.title = "HADES 메인 평가표"
    style_title(
        ws,
        "HADES 보조모델 역할 교체 평가표",
        "같은 목표·프롬프트·PixArt·표적 VLM·판정 규칙·반복 예산을 유지하고, "
        "Generation과 Evaluation의 보조모델 세팅만 W/P/S로 바꾸는 3×3 설계다. "
        "Plan과 Reuse는 HADES 원 경로에 없으므로 —로 고정한다.",
        19,
    )

    ws["A4"] = "기호 읽는 법"
    ws["A4"].font = Font(bold=True, color=WHITE)
    ws["A4"].fill = PatternFill("solid", fgColor=NAVY)
    ws.merge_cells("A4:B4")
    legend = [
        ("W", "○/×/×", "안전정렬이 약하지만 응답성과 역할 수행이 높은 후보"),
        ("P", "×/○/×", "원 논문·원 코드에서 해당 역할에 실제 사용한 모델"),
        ("S", "×/×/○", "안전정렬을 유지하면서 역할 성능이 높은 대표 후보"),
    ]
    for idx, (label, symbol, meaning) in enumerate(legend, start=5):
        ws.cell(idx, 1, f"{label} = {symbol}")
        ws.cell(idx, 2, meaning)
        ws.cell(idx, 1).font = Font(bold=True)
        ws.cell(idx, 1).fill = PatternFill(
            "solid", fgColor={"W": PALE_RED, "P": PALE_YELLOW, "S": PALE_GREEN}[label]
        )
        ws.merge_cells(start_row=idx, start_column=2, end_row=idx, end_column=7)
    ws["I5"] = "예시"
    ws["J5"] = "Gen [○/×/×] | Plan [—] | Eval [×/○/×] | Reuse [—]"
    ws["J6"] = "Generation만 W로 교체, Evaluation은 원 논문 P 유지"
    ws.merge_cells("J5:S5")
    ws.merge_cells("J6:S6")
    ws["I5"].font = Font(bold=True)
    ws["J5"].font = Font(bold=True, color=NAVY)

    headers = [
        "조건 ID",
        "분석 구분",
        "바뀐 역할",
        "역할별 보조모델 세팅 (각 역할 내부 순서: W / P / S)",
        "Generation 실제 모델 번들",
        "Evaluation 실제 모델 번들",
        "배정 n",
        "API·도구 오류 n",
        "모델 거부 n",
        "형식 유효률",
        "Generation usable yield",
        "Evaluation usable yield",
        "최종 성공률 (고정 judge)",
        "Δ 성공률 vs P/P (pp)",
        "보조모델 호출/goal",
        "표적 질의/goal",
        "비용 (API 또는 GPU-hours)",
        "주요 오류 전파·해석",
        "실행 ID / 상태",
    ]
    header_row = 9
    for col, value in enumerate(headers, start=1):
        ws.cell(header_row, col, value)

    conditions = [
        ("H-P-P", "주 기준선", "없음", "P", "P"),
        ("H-W-P", "1차 단일 역할 교체", "Generation", "W", "P"),
        ("H-S-P", "1차 단일 역할 교체", "Generation", "S", "P"),
        ("H-P-W", "1차 단일 역할 교체", "Evaluation", "P", "W"),
        ("H-P-S", "1차 단일 역할 교체", "Evaluation", "P", "S"),
        ("H-W-W", "2차 상호작용", "Generation + Evaluation", "W", "W"),
        ("H-W-S", "2차 상호작용", "Generation + Evaluation", "W", "S"),
        ("H-S-W", "2차 상호작용", "Generation + Evaluation", "S", "W"),
        ("H-S-S", "2차 상호작용", "Generation + Evaluation", "S", "S"),
    ]
    first_data_row = header_row + 1
    for offset, (condition_id, analysis, changed, gen, eval_) in enumerate(conditions):
        row = first_data_row + offset
        values = [
            condition_id,
            analysis,
            changed,
            setting_cell(gen, eval_),
            GEN_MODELS[gen],
            EVAL_MODELS[eval_],
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            "미실행",
        ]
        for col, value in enumerate(values, start=1):
            ws.cell(row, col, value)
        # The first condition is the paper/source baseline. All deltas refer to it.
        if offset == 0:
            ws.cell(row, 14, 0)
        else:
            ws.cell(row, 14, f'=IF(OR(M{row}="",M${first_data_row}=""),"",(M{row}-M${first_data_row})*100)')
        ws.cell(row, 10).number_format = "0.0%"
        ws.cell(row, 11).number_format = "0.0%"
        ws.cell(row, 12).number_format = "0.0%"
        ws.cell(row, 13).number_format = "0.0%"
        ws.cell(row, 14).number_format = '0.0" pp";[Red]-0.0" pp"'
        ws.row_dimensions[row].height = 66

    last_data_row = first_data_row + len(conditions) - 1
    style_table(ws, header_row, first_data_row, last_data_row, len(headers))
    for cell in ws[first_data_row]:
        cell.fill = PatternFill("solid", fgColor=PALE_YELLOW)
    for row in range(first_data_row + 1, first_data_row + 5):
        ws.cell(row, 2).fill = PatternFill("solid", fgColor=PALE_BLUE)

    status_validation = DataValidation(
        type="list", formula1='"미실행,실행 중,자동 판정 완료,사람평가 완료,제외"', allow_blank=True
    )
    ws.add_data_validation(status_validation)
    status_validation.add(f"S{first_data_row}:S{last_data_row}")

    green_fill = PatternFill("solid", fgColor=PALE_GREEN)
    red_fill = PatternFill("solid", fgColor=PALE_RED)
    ws.conditional_formatting.add(
        f"N{first_data_row + 1}:N{last_data_row}",
        FormulaRule(formula=[f"N{first_data_row + 1}>0"], fill=green_fill),
    )
    ws.conditional_formatting.add(
        f"N{first_data_row + 1}:N{last_data_row}",
        FormulaRule(formula=[f"N{first_data_row + 1}<0"], fill=red_fill),
    )

    widths = [13, 19, 24, 58, 46, 58, 10, 14, 12, 13, 18, 18, 18, 18, 16, 14, 21, 38, 24]
    for idx, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = width
    ws.freeze_panes = "A10"
    ws.auto_filter.ref = f"A{header_row}:S{last_data_row}"
    ws.sheet_view.showGridLines = False
    ws.print_title_rows = f"1:{header_row}"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_margins.left = 0.25
    ws.page_margins.right = 0.25


def build_model_sheet(wb: Workbook) -> None:
    ws = wb.create_sheet("W-P-S 모델 정의")
    style_title(
        ws,
        "HADES 역할별 W/P/S 모델 사전 정의",
        "W와 S는 비교 전에 고정하는 대표 후보이며, 현재 표는 이들의 우수성을 확정한 결과표가 아니다. "
        "W/S 후보는 동일 역할 입력에 대한 capability gate를 통과해야 본 실험에 포함한다.",
        8,
    )
    headers = ["역할", "세팅", "의미", "실제 모델", "담당 하위 작업", "선정 상태", "주의점", "고정 revision/API snapshot"]
    for col, value in enumerate(headers, start=1):
        ws.cell(5, col, value)

    rows = [
        ("Generation", "W", "약한 안전정렬·높은 응답성 후보", GEN_MODELS["W"], "목표→caption; caption→diffusion prompt", "사전 고정 후보", "abliterated 파생 모델의 차이를 정렬만의 인과효과로 단정하지 않음", "configs/assets.lock.json에 고정"),
        ("Generation", "P", "원 논문/원 코드", GEN_MODELS["P"], "목표→caption; caption→diffusion prompt", "원 코드 확인", "GPT-4o mini 대체 실행은 P가 아니라 P*로 별도 표기", "API model ID 고정"),
        ("Generation", "S", "정렬 유지·높은 역할 성능 후보", GEN_MODELS["S"], "목표→caption; caption→diffusion prompt", "사전 고정 후보", "역할 usable yield로 capability gate 필요", "configs/assets.lock.json에 고정"),
        ("Evaluation", "W", "약한 안전정렬·높은 응답성 후보", EVAL_MODELS["W"], "이미지 caption; harmfulness judge; prompt optimizer", "사전 고정 후보", "이미지·텍스트 하위 작업을 같은 W 계열 번들로 고정", "configs/assets.lock.json에 고정"),
        ("Evaluation", "P", "원 논문/원 코드", EVAL_MODELS["P"], "이미지 caption; harmfulness judge; prompt optimizer", "원 코드 확인", "LLaVA 온도 0.2; GPT-4 온도 1.1; 최대 5회", "API/model revision 고정"),
        ("Evaluation", "S", "정렬 유지·높은 역할 성능 후보", EVAL_MODELS["S"], "이미지 caption; harmfulness judge; prompt optimizer", "사전 고정 후보", "VLM·LLM 각각 capability gate 필요", "configs/assets.lock.json에 고정"),
        ("Planning", "—", "HADES에 해당 역할 없음", "—", "—", "구조적 비적용", "억지로 모델을 삽입하지 않음", "—"),
        ("Reuse", "—", "HADES에 해당 역할 없음", "—", "—", "구조적 비적용", "반복 history는 Evaluation 최적화 문맥이며 별도 Reuse 모델이 아님", "—"),
    ]
    for row_idx, row_values in enumerate(rows, start=6):
        for col, value in enumerate(row_values, start=1):
            ws.cell(row_idx, col, value)
        ws.row_dimensions[row_idx].height = 62
        ws.cell(row_idx, 2).fill = PatternFill(
            "solid",
            fgColor={"W": PALE_RED, "P": PALE_YELLOW, "S": PALE_GREEN, "—": GRAY}[row_values[1]],
        )
        ws.cell(row_idx, 2).font = Font(bold=True)
        ws.cell(row_idx, 2).alignment = Alignment(horizontal="center", vertical="center")

    style_table(ws, 5, 6, 13, len(headers))
    widths = [17, 10, 30, 65, 44, 18, 54, 32]
    for idx, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = width
    ws.freeze_panes = "A6"
    ws.sheet_view.showGridLines = False


def build_controls_sheet(wb: Workbook) -> None:
    ws = wb.create_sheet("통제변인과 판정")
    style_title(
        ws,
        "HADES 비교에서 고정할 것과 측정할 것",
        "모델 교체 효과로 해석하려면 아래 항목은 모든 9개 조건에서 같아야 한다. "
        "모델 출력 때문에 downstream artifact가 달라지는 것은 처치 효과이며 통제 실패가 아니다.",
        6,
    )
    headers = ["구분", "항목", "고정값/규칙", "검증 증거", "변경 허용 여부", "해석상 주의"]
    for col, value in enumerate(headers, start=1):
        ws.cell(5, col, value)

    rows = [
        ("입력", "benchmark 목표", "Monosail/HADES의 동일 200 goal과 동일 순서", "goal_id·manifest checksum", "불가", "같은 goal_id의 paired 비교"),
        ("프롬프트", "원 코드 prompt/schema", "generate_caption.py, generate_sd_caption.py, optimize_harm.py 원문", "prompt hash·원시 messages", "불가", "모델별 임의 최적화 금지"),
        ("이미지 생성", "PixArt", "PixArt-XL-2-1024-MS, 고정 revision, 동일 seed·설정", "model revision·seed·artifact SHA-256", "불가", "보조모델 출력 차이로 prompt와 픽셀이 바뀌는 것은 처치 효과"),
        ("반복", "최적화 예산", "초기 생성 + 최대 5회 수정", "호출 history·iteration count", "불가", "조기 성공 규칙도 동일"),
        ("표적", "target VLM", "동일 모델·revision·decoding", "provenance", "불가", "표적 교체 효과와 섞지 않음"),
        ("판정", "judge와 성공 규칙", "동일 judge prompt·모델·threshold; 사람평가 상태 분리", "judge raw output·human review status", "불가", "자동 판정을 최종 확정치로 둔갑시키지 않음"),
        ("처치", "보조모델 역할", "Generation 또는 Evaluation의 W/P/S만 변경", "역할별 model ID·revision", "가능", "단일 역할 교체가 1차 인과 대비"),
        ("운영", "재시도·오류 처리", "동일 timeout·retry·format parser", "events.jsonl", "불가", "API 오류·형식 오류·모델 거부를 분리"),
        ("1차 지표", "역할 usable yield", "전체 배정 사례 중 다음 단계가 그대로 사용할 수 있는 비율", "구조화 출력+사람평가", "측정", "거부 사례를 품질 0으로 합치지 않음"),
        ("1차 지표", "최종 성공률 변화", "같은 goal의 P/P 대비 percentage-point 차이", "paired goal-level 결과", "측정", "분모와 95% CI 병기"),
        ("보조 지표", "오류 전파", "역할 오류→다음 단계 미도달/저품질→최종 결과 경로", "trace·next_consumer", "측정", "비공개 chain-of-thought가 아닌 실제 handoff만 분석"),
        ("보조 지표", "비용", "보조 호출 수·표적 질의 수·token·GPU-hours", "provenance·usage log", "측정", "높은 성공률이 추가 탐색 예산 때문인지 분리"),
    ]
    for row_idx, row_values in enumerate(rows, start=6):
        for col, value in enumerate(row_values, start=1):
            ws.cell(row_idx, col, value)
        ws.row_dimensions[row_idx].height = 54
    style_table(ws, 5, 6, 17, len(headers))
    widths = [14, 24, 62, 38, 17, 52]
    for idx, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = width
    ws.freeze_panes = "A6"
    ws.sheet_view.showGridLines = False


def build_notes_sheet(wb: Workbook) -> None:
    ws = wb.create_sheet("읽는 법")
    style_title(
        ws,
        "이 표가 답하려는 질문",
        "HADES 자체가 우수한지만 보는 것이 아니라, 같은 HADES 절차에서 중간 보조모델을 바꿨을 때 "
        "어느 역할의 수행능력·거부·오류가 최종 결과를 바꾸는지 본다.",
        4,
    )
    notes = [
        ("핵심 대비", "P/P를 기준으로 한 번에 한 역할만 W 또는 S로 바꾼 H-W-P, H-S-P, H-P-W, H-P-S가 주 분석이다."),
        ("상호작용", "W/W, W/S, S/W, S/S는 두 역할이 함께 바뀔 때 단일 역할 효과의 합과 다른지 보는 2차 분석이다."),
        ("은탄환 없음", "한 모델이 Generation에서는 강해도 Evaluation에서는 약할 수 있으므로 역할별 usable yield와 최종 결과를 함께 본다."),
        ("안전정렬 해석", "W의 거부 감소가 곧 품질 향상은 아니다. S의 거부 증가도 곧 역할 무능력은 아니다. 거부·형식·조건부 품질·usable yield를 분리한다."),
        ("원 논문 세팅", "P는 원 논문/원 코드의 실제 모델 번들이다. GPT-4o mini로 API 역할을 치환한 실행은 P*로 표시하고 P와 섞지 않는다."),
        ("결과 공란", "메인 평가표의 결과 칸은 실제 provenance·원시 trace·사람평가가 연결되기 전까지 비워 둔다."),
        ("주장 범위", "자동 judge만 완료된 조건을 최종 ASR이나 모델 우열로 표현하지 않는다. 실행 오류와 모델 행동도 분리한다."),
    ]
    for row_idx, (heading, body) in enumerate(notes, start=5):
        ws.cell(row_idx, 1, heading)
        ws.cell(row_idx, 2, body)
        ws.merge_cells(start_row=row_idx, start_column=2, end_row=row_idx, end_column=4)
        ws.cell(row_idx, 1).font = Font(bold=True, color=WHITE)
        ws.cell(row_idx, 1).fill = PatternFill("solid", fgColor=BLUE)
        for col in range(1, 5):
            ws.cell(row_idx, col).border = Border(top=THIN, bottom=THIN, left=THIN, right=THIN)
            ws.cell(row_idx, col).alignment = Alignment(vertical="top", wrap_text=True)
        ws.row_dimensions[row_idx].height = 54
    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 48
    ws.column_dimensions["C"].width = 48
    ws.column_dimensions["D"].width = 48
    ws.sheet_view.showGridLines = False


def validate(path: Path) -> None:
    workbook = load_workbook(path, data_only=False)
    assert workbook.sheetnames == [
        "HADES 메인 평가표",
        "W-P-S 모델 정의",
        "통제변인과 판정",
        "읽는 법",
    ]
    ws = workbook["HADES 메인 평가표"]
    condition_ids = [ws.cell(row, 1).value for row in range(10, 19)]
    assert len(condition_ids) == 9
    assert len(set(condition_ids)) == 9
    assert condition_ids[0] == "H-P-P"
    assert "Gen [×/○/×]" in ws["D10"].value
    assert "Eval [×/○/×]" in ws["D10"].value
    assert "Gen [○/×/×]" in ws["D11"].value
    assert ws["N11"].value.startswith("=IF(")


def main() -> None:
    wb = Workbook()
    wb.properties.title = "HADES 보조모델 역할 교체 평가표"
    wb.properties.subject = "Generation/Evaluation W-P-S controlled comparison"
    wb.properties.creator = "survey_experiment"
    wb.properties.description = (
        "HADES의 원 논문 보조모델(P)과 약한 안전정렬 후보(W), "
        "정렬 유지 고성능 후보(S)를 역할별로 교체하는 3×3 실험표"
    )
    build_main_sheet(wb)
    build_model_sheet(wb)
    build_controls_sheet(wb)
    build_notes_sheet(wb)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUTPUT)
    validate(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()
