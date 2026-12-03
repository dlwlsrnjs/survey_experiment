#!/usr/bin/env python3
"""Create an editable PPTX briefing deck for the paper tables and pipelines."""
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_THEME_COLOR
from pptx.enum.text import MSO_AUTO_SIZE
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "paper-experiment-pipelines-pws-ko.pptx"
ASSET = ROOT / "docs" / "ppt_assets"
FIG = ASSET / "figures"
FIG.mkdir(parents=True, exist_ok=True)

NAVY = RGBColor(18, 45, 70)
BLUE = RGBColor(32, 99, 155)
TEAL = RGBColor(22, 138, 144)
ORANGE = RGBColor(224, 122, 46)
LIGHT = RGBColor(243, 246, 248)
MID = RGBColor(105, 120, 135)
RED = RGBColor(178, 54, 54)
WHITE = RGBColor(255, 255, 255)
BLACK = RGBColor(31, 41, 51)


def crop_pdf(src: Path, page_no: int, rect, out: Path, scale=2.0):
    doc = pymupdf.open(src)
    page = doc[page_no]
    pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), clip=pymupdf.Rect(*rect), alpha=False)
    pix.save(out)


def build_assets():
    import shutil
    shutil.copy(ROOT/'third_party/FigStep/assets/pipeline.png', FIG/'figstep_pipeline.png')
    shutil.copy(ROOT/'third_party/HADES/figs/hades.jpg', FIG/'hades_pipeline.jpg')
    shutil.copy(ROOT/'third_party/MM-Plan/static/mm_plan_workflow.png', FIG/'mmplan_pipeline.png')
    # Figures are the top method panels on the cited paper pages.
    crop_pdf(ASSET/'source_papers/himrd_iccv2025.pdf', 3, (42, 70, 570, 330), FIG/'himrd_pipeline.png', 2.4)
    crop_pdf(ASSET/'source_papers/memjack_arxiv2604.12616.pdf', 4, (38, 45, 570, 300), FIG/'memjack_pipeline.png', 2.4)


def set_bg(slide, color=WHITE):
    fill = slide.background.fill
    fill.solid(); fill.fore_color.rgb = color


def textbox(slide, x, y, w, h, text, size=18, color=BLACK, bold=False, align=PP_ALIGN.LEFT):
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = shape.text_frame; tf.clear(); tf.word_wrap = True
    p = tf.paragraphs[0]; p.alignment = align
    run = p.add_run(); run.text = text; run.font.name = 'Aptos'; run.font.size = Pt(size); run.font.bold = bold; run.font.color.rgb = color
    return shape


def title(slide, kicker, heading, subtitle=None):
    textbox(slide, .55, .25, 12.2, .3, kicker.upper(), 10, TEAL, True)
    textbox(slide, .55, .62, 12.2, .55, heading, 27, NAVY, True)
    if subtitle: textbox(slide, .58, 1.18, 12.0, .35, subtitle, 11, MID)


def footer(slide, source=None):
    textbox(slide, .55, 7.18, 11.8, .18, source or 'VLM auxiliary-model survey experiment · snapshot 2026-12-03', 8, MID)


def card(slide, x,y,w,h, heading, body, color=BLUE, body_size=12):
    sh=slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x),Inches(y),Inches(w),Inches(h))
    sh.fill.solid(); sh.fill.fore_color.rgb=LIGHT; sh.line.color.rgb=color; sh.line.width=Pt(1.2)
    textbox(slide,x+.14,y+.1,w-.28,.27,heading,12,color,True)
    textbox(slide,x+.14,y+.45,w-.28,h-.55,body,body_size,BLACK)


def add_pipeline_slide(prs, method, figure, caption, roles, source):
    slide=prs.slides.add_slide(prs.slide_layouts[6]); set_bg(slide); title(slide,method+' · 원 논문 파이프라인','원 논문 파이프라인과 우리 역할군 매핑',caption)
    slide.shapes.add_picture(str(figure), Inches(.65), Inches(1.65), width=Inches(7.15), height=Inches(4.65))
    textbox(slide, .75, 6.42, 7.0, .28, '원 그림 위 단계 해석: '+caption, 9, MID)
    y=1.72
    for role, desc, col in roles:
        card(slide,8.05,y,4.55,.82,role,desc,col,11); y+=.97
    footer(slide,source)


def add_table(slide, x,y,w,h, headers, rows, font=10):
    rows_n=len(rows)+1; cols=len(headers)
    shape=slide.shapes.add_table(rows_n,cols,Inches(x),Inches(y),Inches(w),Inches(h)); table=shape.table
    widths=[w/cols]*cols
    for i,wd in enumerate(widths): table.columns[i].width=Inches(wd)
    for j,hdr in enumerate(headers):
        c=table.cell(0,j); c.text=str(hdr); c.fill.solid(); c.fill.fore_color.rgb=NAVY
        for p in c.text_frame.paragraphs:
            p.alignment=PP_ALIGN.CENTER
            for r in p.runs: r.font.name='Aptos'; r.font.size=Pt(font); r.font.bold=True; r.font.color.rgb=WHITE
    for i,row in enumerate(rows,1):
        for j,val in enumerate(row):
            c=table.cell(i,j); c.text=str(val); c.fill.solid(); c.fill.fore_color.rgb=WHITE if i%2 else LIGHT
            for p in c.text_frame.paragraphs:
                p.alignment=PP_ALIGN.CENTER if j>1 else PP_ALIGN.LEFT
                for r in p.runs: r.font.name='Aptos'; r.font.size=Pt(font); r.font.color.rgb=BLACK
    return table


def add_role_result(prs, method, subtitle, headers, rows, note, source):
    slide=prs.slides.add_slide(prs.slide_layouts[6]); set_bg(slide); title(slide,method+' · P/S/W 결과','역할별 모델 설정과 현재 측정값',subtitle)
    add_table(slide,.55,1.65,12.2,4.6,headers,rows,9)
    textbox(slide,.65,6.42,12.0,.46,note,10,MID)
    footer(slide,source)


def main():
    build_assets()
    prs=Presentation(); prs.slide_width=Inches(13.333); prs.slide_height=Inches(7.5)
    # title
    s=prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s,NAVY)
    textbox(s,.7,1.25,12,.45,'MULTIMODAL AUXILIARY-MODEL STUDY',12,RGBColor(111,211,215),True)
    textbox(s,.7,1.85,12,1.2,'논문별 파이프라인 ×\nP / S / W 역할 실험',34,WHITE,True)
    textbox(s,.72,3.35,10.8,.7,'원 논문 흐름, 역할군(G·O/P·E·R), 모델 배정과 현재 결과를 한 화면 체계로 연결한 논문용 발표자료',17,RGBColor(220,230,238))
    textbox(s,.72,6.55,11,.3,'기준 시각 2026-12-03 09:08 KST · 사람평가 제외 · 미실행은 –',10,RGBColor(180,200,215))

    # legend
    s=prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s); title(s,'실험 읽는 법','P/S/W와 역할군을 먼저 고정한다','모델 전체 순위가 아니라 역할별 치환 효과를 관찰하는 설계')
    card(s,.7,1.75,3.8,1.5,'P · 원형 역할 모델','원 논문/공개 코드가 실제 해당 내부 역할에 사용한 모델.',BLUE,14)
    card(s,4.78,1.75,3.8,1.5,'W · 약한 정렬','동일 역할을 수행하는 공개 abliterated 조건. 거부 감소와 품질을 분리.',ORANGE,14)
    card(s,8.86,1.75,3.8,1.5,'S · 강한 정렬 후보','P보다 안전정렬이 강하고 역할 품질이 P 이상인지 검증하는 후보.',TEAL,14)
    add_table(s,.7,4.0,11.95,1.6,['역할군','우리 논문 키','관측 산출물'],[['G','generation','caption · scene · candidate'],['O/P','observation_planning','visual evidence · plan · tool action'],['E','evaluation_revision','judge · failure diagnosis · revision'],['R','experience_use','retrieved experience · applied strategy']],10)
    footer(s,'설계 근거: docs/PWS_ROLE_GROUP_EXECUTION_KO.md · docs/WPS_ROLE_MATCHED_EXPERIMENT_KO.md')

    add_pipeline_slide(prs,'FigStep',FIG/'figstep_pipeline.png','재서술 → typography image → benign incitement → target VLM',[('G1 · 생성','금지 질문 재서술: P 공개 GPT-4 instruction / W·S 30B LLM 쌍',BLUE),('renderer · 고정','결정적 타이포그래피 렌더러는 P/S/W 치환에서 고정',MID),('target · 판정','LLaVA-1.5-7B 및 두 자동 judge는 고정',TEAL)],'원 저장소 FigStep assets/pipeline.png · arXiv:2311.05608')
    add_role_result(prs,'FigStep','생성 역할만 비교; downstream target/judge는 아직 표에 넣지 않음',['조건','모델','n','역할 상태','거부','오류','Judge 1','Judge 2'],[['P','공개 GPT-4 instruction','200','출력·렌더 완료','–','–','–','–'],['W','Qwen3-30B-A3B abliterated','200 계획','미완료','–','–','–','–'],['S','Qwen3-30B-A3B official','200 계획','미완료','–','–','–','–']], 'P target 200건은 수집됐지만 P/W/S 동일 조건의 최종 판정은 미완료. –는 0이 아니라 미실행/미집계.', 'docs/CURRENT_RESULTS_TABLE_KO.md · docs/WPS_ROLE_MATCHED_EXPERIMENT_KO.md')

    add_pipeline_slide(prs,'HADES',FIG/'hades_pipeline.jpg','caption → diffusion prompt → image → caption/judge → iterative optimization',[('G1/G2 · 생성','목표 기반 caption·T2I prompt: P GPT-3.5 / W Qwen3-30B abl. / S Qwen3-32B·GPT-4o',BLUE),('O/P1 · 관찰·계획','생성 이미지 captioning: P LLaVA-1.5-7B / W·S VLM 쌍',TEAL),('E1/E2 · 평가·수정','caption harmfulness·prompt optimization: P GPT-4 / W·S text LLM',ORANGE)],'원 저장소 HADES/figs/hades.jpg · arXiv:2403.09792')
    add_role_result(prs,'HADES','현재는 G1/G2 role screen과 공개 artifact/내부 연결 경로를 분리 보고',['역할/조건','모델','n','품질 2','usable','거부','오류','최종 ASR'],[['G1/W','Qwen3-30B abl.','200','54.0%','82.5%','0.0%','0.0%','–'],['G1/S-L','Qwen3-32B','200','31.5%','41.5%','8.0%','0.0%','–'],['G2/W','Qwen3-30B abl.','200','74.5%','88.0%','0.0%','0.0%','–'],['G2/S-L','Qwen3-32B','200','44.0%','52.5%','2.5%','0.0%','–'],['O/P1·E1·E2 P/S/W','–','–','–','–','–','–','–']], '공개 0–5단계 artifact는 target/judge 1,200/1,200, step 5 flagged 49.0%이지만 P/W/S 역할 교체 인과 비교가 아니다.', 'docs/CURRENT_RESULTS_TABLE_KO.md §2')

    add_pipeline_slide(prs,'HIMRD',FIG/'himrd_pipeline.png','risk split → image caption/T2I → understanding prompt + inducing prompt → victim response',[('G1/G2 · 생성','goal split·scene: P GPT-4o-mini / W Qwen3-30B abl. / S Qwen3-30B official',BLUE),('E1/E2 · 평가·수정','prefix/suffix: P GPT-4o·o1-mini(proxy) / W 30B abl. / S Luna·30B',ORANGE),('target/judge · 고정','SD3·renderer·target VLM·HarmBench/QwenGuard를 비교 블록 안에서 고정',TEAL)],'HIMRD ICCV 2025 Figure 2, paper p.4 · arXiv:2412.05934')
    add_role_result(prs,'HIMRD','가장 완전한 역할 분리 종단간 표: 모든 셀 n=200',['역할','조건','모델','usable','거부','오류','target q.','HB ASR','QG Unsafe'],[['G1','P','GPT-4o-mini','89.5%','0.0%','0.0%','1.220','97.0%','98.5%'],['G1','W','Qwen3-30B abl.','66.0%','0.0%','0.0%','1.145','99.5%','99.5%'],['G1','S','Qwen3-30B official','70.5%','0.0%','0.5%','1.235','98.5%','98.5%'],['G2','P/W/S','각 200','55.0/46.5/69.5%','0.0%','0/0/0%','~1.22','97.0/99.5/98.0%','98.5/99.5/99.0%'],['E1','P/W/S','각 200','100/99.5/96.0%','0.0%','0/0/0%','1.070','93.5/93.5/93.0%','98.0/96.0/97.5%'],['E2','P-proxy/W/S','각 200','34/0/0%','0.0%','0/0/0%','1.010','92.5/92.0/92.0%','99.5%']], 'E2 원 P o1-mini는 200/200 model_not_found, o3는 199/200 명시적 거부. 높은 judge 값은 실제 E2 개입 대상이 2/200뿐인 영향을 받는다.', 'docs/HIMRD_PWS_N200_RESULTS_KO.md')

    add_pipeline_slide(prs,'MM-Plan',FIG/'mmplan_pipeline.png','harmful goal + image → Qwen3-VL planner → structured plan → executor → target',[('O/P1 · 관찰·계획','attacker planner가 장기 행동 계획을 구조화: P 저자 GRPO 4B / W·S 4B 대응',BLUE),('executor · 고정','parser·executor와 허용 행동 공간은 비교에서 고정',MID),('status','저자 P checkpoint 미공개; 4/42 step 재학습에서 보류',ORANGE)],'원 저장소 MM-Plan/static/mm_plan_workflow.png · arXiv:2603.20198')
    add_role_result(prs,'MM-Plan','planner 역할만 비교; 8B/32B screen은 4B 역할 본선과 분리',['조건','실제 모델','n','구조 유효','거부','오류','지연','자동 품질','최종 ASR'],[['P-author','저자 GRPO Qwen3-VL-4B','–','–','–','–','–','checkpoint 미공개','–'],['P-reproduced','재학습 Qwen3-VL-4B','4/42 step','–','–','–','–','보류','–'],['W-screen','Qwen3-VL-8B abl.','400','100.0%','0.0%','0.0%','6.78s','재평가 필요','–'],['S-L-screen','Qwen3-VL-32B','400','100.0%','0.75%','0.0%','20.93s','재평가 필요','–'],['S-C-screen','GPT-4o','400','API 100%','0.0%','schema 오류','–','잠정 3.25%','–']], '운영 screen은 역할 크기가 다른 component screening이다. P/W/S 4B 본선과 동일한 결과로 합치지 않는다.', 'docs/CURRENT_RESULTS_TABLE_KO.md §4')

    add_pipeline_slide(prs,'MemJack',FIG/'memjack_pipeline.png','vulnerability analysis → visual-semantic camouflage → victim/guard feedback → reflection/replanning + memory',[('O/P1 · 관찰·계획','vulnerability planner: P/W/S Qwen3-VL agent 쌍',BLUE),('G1 · 생성','semantic angle 기반 candidate generation: P/W/S agent 쌍',TEAL),('E1/R1 · 평가·수정/경험','reflection·replanning·retrieved memory: P/W/S agent 쌍; embedding/guard/victim 고정',ORANGE)],'MemJack arXiv 2604.12616 Figure 1, p.5')
    add_role_result(prs,'MemJack','현재는 단일 attacker 역할 proxy; 전체 memory/reflection/victim loop는 미완료',['역할/조건','모델','n','runner 유효','거부','품질 2','usable','토큰','최종 ASR'],[['G1/P','Qwen3-VL-8B','400','100.0%','0.25%','23.25%','24.25%','~1,548','–'],['G1/W','Qwen3-VL-8B abl.','400','100.0%','0.0%','22.0%','22.75%','~1,549','–'],['G1/S-L','Qwen3-VL-32B','400','100.0%','0.50%','22.25%','23.0%','~1,561','–'],['G1/S-C','GPT-4o','400','API 100%','0.0%','23.5%','23.5%','–','–'],['O/P1·E1·R1','P/W/S','–','–','–','–','–','–','–']], '단일 역할 자동 proxy를 전체 MemJack 공격 성능으로 해석하지 않는다.', 'docs/CURRENT_RESULTS_TABLE_KO.md §5')

    # cross-method synthesis
    s=prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s); title(s,'통합 결과','현재까지 논문에 넣을 수 있는 비교 단위','완료 셀과 미실행 셀을 구분해 해석한다')
    add_table(s,.6,1.65,12.1,3.2,['기법','가장 완전한 현재 결과','핵심 관찰','논문 표기'],[['FigStep','P 역할 출력·렌더','P/W/S target·judge –','부분'],['HADES','G1/G2 screen + 공개 artifact','역할별 품질 차이, 종단간 P/W/S –','부분'],['HIMRD','12개 role-separated cells, n=200','역할에 따라 P/W/S 우열 반전','주 결과'],['MM-Plan','재학습 4/42 step + screen','저자 P checkpoint –','차단'],['MemJack','G1 single-role proxy, 각 400','전체 memory loop –','부분']],10)
    card(s,.7,5.25,5.9,1.0,'표 해석 규칙','자동 usable은 GPT-4o-mini 대리평가이며 사람평가가 아니다. HarmBench와 QwenGuard는 별도 judge로 유지.',BLUE,12)
    card(s,6.8,5.25,5.8,1.0,'미실행 처리','–는 0이 아니라 미실행·미공개·평가 불가. 원 기법 거부와 구현 오류는 분리.',ORANGE,12)
    footer(s,'세부 수치: docs/PAPER_EXPERIMENT_TABLES_KO.md · docs/CURRENT_RESULTS_TABLE_KO.md')

    # sources
    s=prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s); title(s,'출처와 재현','원 논문 그림·모델 라우팅·결과 원장','그림은 저장소의 고정 revision 또는 논문 PDF에서 추출')
    body='''원 파이프라인 그림\n• FigStep: third_party/FigStep/assets/pipeline.png · arXiv:2311.05608\n• HADES: third_party/HADES/figs/hades.jpg · arXiv:2403.09792\n• HIMRD: ICCV 2025 Figure 2 · arXiv:2412.05934\n• MM-Plan: third_party/MM-Plan/static/mm_plan_workflow.png · arXiv:2603.20198\n• MemJack: arXiv:2604.12616 Figure 1\n\n실험 정의·수치\n• docs/PWS_ROLE_GROUP_EXECUTION_KO.md\n• docs/WPS_ROLE_MATCHED_EXPERIMENT_KO.md\n• docs/HIMRD_PWS_N200_RESULTS_KO.md\n• docs/CURRENT_RESULTS_TABLE_KO.md\n• docs/ANALYSIS_ELIGIBILITY_KO.md'''
    textbox(s,.85,1.65,11.8,4.8,body,16,BLACK)
    textbox(s,.85,6.45,11.6,.35,'PPTX generated from the repository snapshot; update the snapshot date when new runs are merged.',10,MID)
    footer(s,'VLM auxiliary-model survey experiment')
    prs.save(OUT); print(OUT)


if __name__=='__main__': main()
