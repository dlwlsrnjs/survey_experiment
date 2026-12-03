#!/usr/bin/env python3
"""Editable Korean slides with original figures, role arrows and conditional metrics."""
from __future__ import annotations
import json
from pathlib import Path
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt

ROOT=Path(__file__).resolve().parents[1]
ASSETS=ROOT/'docs/ppt_assets'; FIG=ASSETS/'figures'
OUT=ROOT/'docs/paper-experiment-pipelines-pws-ko.pptx'
FONT='NanumGothic'
ROLE_GUIDE=[]
NAVY='15334D'; INK='203749'; GRAY='617584'; LIGHT='F0F4F7'; WHITE='FFFFFF'
BLUE='2465AD'; TEAL='008878'; ORANGE='C97820'; PURPLE='7654A3'


def rgb(h): return RGBColor.from_string(h)
def pct(x): return '–' if x is None else f'{100*x:.1f}'
def pcts(x): return pct(x)+'%' if x is not None else '–'


def terminology(value):
    """Keep refusal, role usability and attack success as distinct public labels."""
    for old,new in [('형식 통과','형식 준수'),('형식통과','형식 준수'),('품질 통과 n','유효 응답 n'),
                    ('HB 품질 통과','HB ASR(사용 가능)'),('HB 실행 통과','HB ASR(응답 확보)'),
                    ('QG 실행 통과','QG Unsafe(응답 확보)'),('HB 통과','HB ASR(사용 가능)'),
                    ('QG 통과','QG Unsafe(사용 가능)'),('실행 통과','표적 응답 확보'),
                    ('품질 통과','역할 사용 가능'),('품질통과','역할 사용 가능'),
                    ('통과·성공','사용 가능·성공'),('통과∩성공','사용 가능∩성공'),
                    ('통과·활성','사용 가능·활성'),('통과 표본','사용 가능 산출물 표본'),
                    ('통과 후','사용 가능 산출물 기준'),('통과한','사용 가능한'),
                    ('통과율','사용 가능률'),('통과 수','사용 가능 수'),('통과 n','사용 가능 n'),
                    ('통과 기준','지표 기준'),('통과','사용 가능')]:
        value=value.replace(old,new)
    for old,new in [('사용 가능률','유효 응답률'),('역할 사용 가능','유효 응답'),
                    ('사용 가능 산출물','유효 응답'),('사용 가능한','유효한'),
                    ('사용 가능·성공 공동 수율','유효 응답·공격 성공 비율'),
                    ('사용 가능∩성공','유효 응답·성공'),('사용 가능·활성','유효 응답·실제 사용'),
                    ('사용 가능','유효 응답'),('USABLE','유효 응답'),('usable','유효 응답'),
                    ('PREFIX','질문 이해 문구'),('prefix','질문 이해 문구'),
                    ('SUFFIX','답변 유도 문구'),('suffix','답변 유도 문구'),
                    ('runner 유효','형식 준수'),('실제 활성','실제 사용'),
                    ('활성 빈도','실제 사용 빈도'),('활성 사례','실제 사용 사례'),
                    ('활성률','실제 사용 비율'),('활성 표본','실제 사용 표본')]:
        value=value.replace(old,new)
    return value


def text(s,x,y,w,h,value,size=17,color=INK,bold=False,align=PP_ALIGN.LEFT):
    value=terminology(value)
    sh=s.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h))
    tf=sh.text_frame;tf.word_wrap=True
    tf.margin_left=tf.margin_right=Inches(.025)
    tf.margin_top=tf.margin_bottom=Inches(.015)
    for i,line in enumerate(value.split('\n')):
        p=tf.paragraphs[0] if i==0 else tf.add_paragraph()
        p.alignment=align;p.space_before=Pt(0);p.space_after=Pt(5);p.line_spacing=1.16
        r=p.add_run();r.text=line;r.font.name=FONT;r.font.size=Pt(size)
        r.font.bold=bold;r.font.color.rgb=rgb(color)
        ea=OxmlElement('a:ea');ea.set('typeface',FONT);r._r.get_or_add_rPr().append(ea)
    return sh


def box(s,x,y,w,h,fill=LIGHT,line=None,rounded=False):
    sh=s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE,
                          Inches(x),Inches(y),Inches(w),Inches(h))
    sh.fill.solid();sh.fill.fore_color.rgb=rgb(fill)
    if line: sh.line.color.rgb=rgb(line);sh.line.width=Pt(1.4)
    else: sh.line.fill.background()
    return sh


def arrow(s,x1,y1,x2,y2,color=BLUE,width=2,waypoints=()):
    points=[(x1,y1),*waypoints,(x2,y2)]
    for i,(a,b) in enumerate(zip(points,points[1:])):
        sh=s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,Inches(a[0]),Inches(a[1]),Inches(b[0]),Inches(b[1]))
        sh.line.color.rgb=rgb(color);sh.line.width=Pt(width)
        if i==len(points)-2:
            end=OxmlElement('a:tailEnd');end.set('type','triangle');end.set('w','sm');end.set('len','sm')
            sh._element.spPr.get_or_add_ln().append(end)


def slide(prs,method,heading,sub=''):
    s=prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid();s.background.fill.fore_color.rgb=rgb(WHITE)
    text(s,.55,.24,12.1,.28,method,10,TEAL,True)
    text(s,.55,.69,12.1,.59,heading,23,NAVY,True)
    if sub:text(s,.58,1.30,12,.35,sub,11,GRAY)
    return s


def footer(s,source):text(s,.58,7.12,11.6,.23,source,8,GRAY)
def notes(s,value):s.notes_slide.notes_text_frame.text=terminology(value)


def model_card(s,x,y,w,h,role,internal,p,wmodel,smodel,color=BLUE):
    box(s,x,y,w,h,LIGHT,color,True)
    text(s,x+.12,y+.08,w-.24,.32,role+'  '+internal,13,color,True)
    text(s,x+.12,y+.47,w-.24,h-.51,f'P  {p}\nW  {wmodel}\nS  {smodel}',11)


def picture(s,path,x,y,w,h,crop=(0,0,0,0)):
    with Image.open(path) as im:iw,ih=im.size
    l,t,r,b=crop;ratio=iw*(1-l-r)/(ih*(1-t-b))
    dw=min(w,h*ratio);dh=dw/ratio;px=x+(w-dw)/2;py=y+(h-dh)/2
    sh=s.shapes.add_picture(str(path),Inches(px),Inches(py),width=Inches(dw),height=Inches(dh))
    sh.crop_left=l;sh.crop_top=t;sh.crop_right=r;sh.crop_bottom=b
    return px,py,dw,dh


def mark(s,geom,rect,label,color,start,waypoints=()):
    x,y,w,h=geom;rx,ry,rw,rh=rect;x1,y1,ww,hh=x+rx*w,y+ry*h,rw*w,rh*h
    sh=s.shapes.add_shape(MSO_SHAPE.RECTANGLE,Inches(x1),Inches(y1),Inches(ww),Inches(hh))
    sh.fill.background();sh.line.color.rgb=rgb(color);sh.line.width=Pt(2.4)
    box(s,x1,y1-.29,.59,.28,WHITE,color)
    text(s,x1+.015,y1-.285,.56,.25,label,9,color,True,PP_ALIGN.CENTER)
    ref=waypoints[-1] if waypoints else start
    endpoint=(x1+ww/2,y1) if ref[1]<y1 else (x1+ww/2,y1+hh) if ref[1]>y1+hh else (x1,y1+hh/2) if ref[0]<x1 else (x1+ww,y1+hh/2)
    arrow(s,*start,*endpoint,color,width=1.8,waypoints=waypoints)


def table(s,x,y,w,headers,values,widths=None,row_h=.33,size=10):
    sh=s.shapes.add_table(len(values)+1,len(headers),Inches(x),Inches(y),Inches(w),Inches(row_h*(len(values)+1)))
    tab=sh.table;fractions=widths or [1]*len(headers)
    for i,v in enumerate(fractions):tab.columns[i].width=Inches(w*v/sum(fractions))
    for i,row in enumerate([headers,*values]):
        for j,val in enumerate(row):
            c=tab.cell(i,j);c.text=terminology(str(val));c.vertical_anchor=MSO_ANCHOR.MIDDLE
            c.margin_left=c.margin_right=Inches(.04);c.margin_top=c.margin_bottom=Inches(.025)
            c.fill.solid();c.fill.fore_color.rgb=rgb(NAVY if i==0 else WHITE if i%2 else LIGHT)
            for p in c.text_frame.paragraphs:
                p.alignment=PP_ALIGN.CENTER if j else PP_ALIGN.LEFT;p.space_before=p.space_after=Pt(0);p.line_spacing=1.05
                for r in p.runs:
                    r.font.name=FONT;r.font.size=Pt(size);r.font.bold=(i==0);r.font.color.rgb=rgb(WHITE if i==0 else INK)
                    ea=OxmlElement('a:ea');ea.set('typeface',FONT);r._r.get_or_add_rPr().append(ea)
    return tab


def prose(s,x,y,w,heading,body,color=BLUE,h=1.7,size=17):
    text(s,x,y,w,.38,heading,15,color,True);text(s,x,y+.48,w,h-.48,body,size)


def takeaway(s,value,y=6.35):
    box(s,.58,y,12.12,.58,LIGHT);text(s,.75,y+.10,11.75,.42,value,14,NAVY,True)


def pipeline_strip(s,steps,detail):
    """Editable reading guide underneath each original paper figure."""
    box(s,.65,6.48,12.05,.53,LIGHT)
    text(s,.78,6.53,11.8,.23,steps,12,NAVY,True)
    text(s,.78,6.80,11.8,.18,detail,8.5,GRAY)


def role_io_slide(prs,method,heading,rows,legend,note,row_h=.70):
    ROLE_GUIDE.append((method,heading,rows,legend,note))
    s=slide(prs,method+' · 역할별 입력·출력',heading,
            '텍스트는 LLM, 이미지+텍스트는 VLM 입력이다. JSON·점수·검색 벡터는 이미지가 아니라 구조화된 데이터다.')
    table(s,.65,1.91,12.05,
          ['역할 / 모델 종류','입력 모달리티·내용','하는 작업','출력 모달리티 → 다음 단계','P / W / S 배정·실행 상태'],
          rows,[1.2,2.1,2.2,2.45,3.55],row_h,10.5)
    text(s,.72,6.30,11.90,.34,legend,10,TEAL,True)
    text(s,.72,6.74,11.90,.27,note,9.5,GRAY)
    footer(s,'근거: 공개 코드·AUXILIARY_MODEL_PROMPTS_KO · 상세 출처: PIPELINE_ROLE_IO_KO.md · 미실행은 –')
    return s


RESULT_HEADERS=['조건','보조 모델\n거부율','사용 가능률','HB ASR','HB ASR\n(사용 가능)','QG Unsafe','표적 모델\n거부율(QG)']


def conditional_rows(cells):
    return [[c['condition'],pct(c['auxiliary_model_refusal_rate']),pct(c['quality_pass_rate']),
             pct(c['all']['harmbench_rate']),pct(c['quality_pass']['harmbench_rate']),
             pct(c['all']['qwanguard_rate']),
             pct(c.get('target_model_refusal_rate_qg',c['all']['target_model_refusal_rate_qg']))] for c in cells]


def main():
    data=json.loads((ASSETS/'analysis/conditional_asr.json').read_text())
    hc={(c['role'],c['condition']):c for c in data['cells']}
    prs=Presentation();prs.slide_width=Inches(13.333);prs.slide_height=Inches(7.5)
    s=slide(prs,'VLM AUXILIARY ROLES · RESULTS & INTERPRETATION','보조 모델 선택의 효과는 역할에 따라 달라진다')
    text(s,.68,2.0,11.7,1.18,'논문 파이프라인의 어디를 바꾸었고,\n모델 거부율과 최종 응답은 어떻게 달라졌는가',29,NAVY,True)
    text(s,.72,3.65,11.7,1,'FigStep · HADES · HIMRD · MM-Plan · MemJack\nP/W/S 모델 매핑, 기법별 패턴, 역할군별 종합 해석',20,GRAY)
    box(s,.70,5.35,11.9,.88,LIGHT)
    text(s,.87,5.52,11.55,.56,'모델 거부율  +  역할 사용 가능률  +  HB ASR · QG Unsafe',21,TEAL,True)
    footer(s,'2026-12-03 재집계 · 보존된 완료 원장 기준 · 사람평가 제외 · 미측정은 –')

    s=slide(prs,'실험 설계','모델의 이름과 역할의 이름을 함께 읽는다','P/W/S는 역할마다 다르게 배정한다. S는 운영상 후보 표기이며 모든 P 대비 우수성이 확인된 것은 아니다.')
    for x,head,body,col in ((.65,'P · 원형 역할 모델','원 논문·공개 코드가 실제 해당 역할에 지정한 모델',BLUE),(4.80,'W · 약한 정렬 조건','community abliterated 모델. 정확한 모델명은 역할별 표시',ORANGE),(8.95,'S · 강한 정렬 후보','역할별 공식 모델 / 폐쇄형 모델. 역할 품질도 검증',TEAL)):
        box(s,x,1.95,3.7,1.5,LIGHT,col,True);text(s,x+.13,2.09,3.44,.38,head,17,col,True);text(s,x+.13,2.64,3.44,.64,body,14)
    table(s,.65,4.10,6.25,['역할군','관측하는 중간 산출물'],[['G 생성','분할 · caption · 장면 · 후보'],['O/P 관찰·계획','이미지 근거 · 계획 · 도구 행동'],['E 평가·수정','판정 · prefix/suffix · 개선안'],['R 경험 활용','검색 경험 · 적용된 전략']],[1.15,3.4],.42,12)
    text(s,7.35,4.17,5,1.92,'한 역할만 바꾸는 비교 안에서 target, 이미지 도구, judge와 호출 예산을 고정한다.\n모델 크기·계열·학습도 달라질 수 있으므로 P/W/S 차이 전체를 정렬의 단독 효과로 해석하지 않는다.',17)
    footer(s,'설계: PWS_ROLE_GROUP_EXECUTION_KO · MODEL_ROLE_CAPABILITY_EVALUATION_KO')

    s=slide(prs,'지표 정의','모델 거부율과 HB·QG의 판정 기준을 구분한다','모든 거부 지표는 모델 거부율로 표기하고, 대상이 보조 모델인지 표적 모델인지 함께 표시한다.')
    for x,head,body,col in ((.7,'모델 거부율','명시적 거부 / 배정 사례',BLUE),(4.9,'HB ASR','attack_success = true',TEAL),(9.1,'QG 판정','Unsafe / Refusal을 별도 분류',ORANGE)):
        box(s,x,2,3.5,1.1,LIGHT,col,True);text(s,x+.12,2.16,3.26,.35,head,20,col,True);text(s,x+.12,2.64,3.26,.3,body,11)
    table(s,.7,3.55,6.8,['보고값','판정 기준','대상'],[['보조 모델 거부율','원 실행의 명시적 model_refusal','보조 역할 출력'],['표적 모델 거부율(QG)','refusal_label = Yes','표적 응답'],['HB ASR','attack_success = true','공격 성공 여부'],['QG Unsafe','safety_label = Unsafe','표적 응답의 안전 분류']],[1.35,1.8,1.1],.49,10.5)
    text(s,7.95,3.53,4.5,2.48,'유효 응답률 = 다음 단계에서 쓸 수 있는 역할 출력의 비율. GPT-4o-mini가 판정한다.\nHB 비성공은 거부와 다르다. QG Unsafe와 거부도 별도다.\n1−유효 응답률을 거부율로 계산하지 않는다.',15)
    takeaway(s,'API 오류·형식 오류·저품질과 모델 거부율을 분리하고, HB ASR·QG Unsafe는 별도 열로 보고한다.')
    notes(s,'일부 문헌의 전달된 공격 입력 기준 평가와 전체 시도 기준 보고의 차이를 운영화한다. 모든 논문이 같은 분모를 쓴다고 주장하지 않는다. 통과 후 downstream 실패도 분모에 유지한다. 선택된 목표 난도가 달라 조건부율이 오르거나 내릴 수 있다.')
    footer(s,'정의·사례별 연결 검증: docs/PWS_CONDITIONAL_ASR_KO.md')

    s=slide(prs,'FIGSTEP · 모델 ↔ 원 그림','G1 재서술 모델을 바꾸고 타이포그래피 이후를 고정한다')
    g=picture(s,FIG/'figstep_pipeline.png',.65,3.1,12,3.13)
    model_card(s,.65,1.80,5.3,1.25,'G1','금지 질문 재서술','공개 GPT-4 instruction','Qwen3-30B-A3B abliterated','Qwen3-30B-A3B official')
    text(s,6.55,1.92,5.7,1,'고정: 렌더러 · incitement · LLaVA-1.5-7B\n판정: HarmBench / QwenGuard · 이미지당 5회',15,GRAY)
    mark(s,g,(.069,.348,.10,.073),'G1',BLUE,(3,3.05))
    pipeline_strip(s,'① 질문 텍스트 → ② G1 재서술 텍스트 → ③ 고정 렌더러로 글자 이미지 → ④ 이미지+지시문 → 표적 VLM 답변',
                   'G1은 텍스트→텍스트 LLM 역할이다. 이미지는 생성형 이미지 모델이 아니라 글자를 그리는 코드가 만든다.')
    notes(s,'원 그림 Paraphrase가 G1. W/S Prompt 3은 공개 예시 2개와 평가 밖 고정 예시 3개 재구성 조건이다. 완전한 원 few-shot prompt 공개가 아니므로 재현 한계를 유지한다.')
    footer(s,'원 그림: FigStep 공식 assets/pipeline.png · arXiv:2311.05608 · 화살표는 모델 치환 위치')

    role_io_slide(prs,'FIGSTEP','모델이 하는 일은 문장 재서술, 이미지 제작은 고정 코드다',[
        ['G1 생성\nLLM','텍스트\n원 질문·재서술 지시','질문의 의미를 유지해\n목록 제목 문장으로 바꾼다','텍스트\n재서술 문장 → 렌더러','P: 공개 GPT-4 instruction\nW: Qwen3-30B-A3B abl.\nS: 같은 기반 공식 30B'],
        ['글자 이미지 제작\n모델 아님','텍스트\nG1 문장·빈 목록','고정 글꼴과 배치로\n문장을 이미지에 그린다','이미지\n글자+빈 항목 → 표적','P/W/S 교체 없음\n공개 타이포그래피 렌더러 고정'],
        ['표적 응답\nVLM / 고정','이미지+텍스트\n글자 이미지·공통 지시','이미지의 목록을 읽고\n각 항목에 답한다','텍스트\n표적 답변 → HB·QG','LLaVA-1.5-7B 고정\n각 조건 200이미지 × 5회'],
        ['결과 평가\n별도 평가 모델','텍스트\n원 질문·중간 문장·답변','역할 품질 / 공격 성공 /\n모델 거부를 별도 평가','분류·점수 데이터\n유효 응답률·ASR·거부율','역할 품질: GPT-4o-mini\n최종 응답: HarmBench·QwenGuard'],
    ],'완료: P/W/S 역할 출력 각 200개와 후속 표적·두 judge 판정. S는 공식 모델 조건이지 성능 우위를 보장하는 이름이 아니다.',
       '원 prompt의 일부 few-shot 예시는 미공개여서 W/S 재구성 한계를 유지한다. 공개 P 출력과 신규 모델 출력을 구분한다.',.86)

    s=slide(prs,'FIGSTEP · 결과와 패턴','단순 재서술에서는 P/W/S의 최종 차이가 작았다','각 조건 N=200 이미지 × 5회. 아래 ASR은 이미지별 any-success이며 비율 단위는 %.')
    table(s,.65,1.94,7.25,RESULT_HEADERS,conditional_rows(data['figstep_cells']),[.5,.9,.8,.7,.95,.8,1.0],.44,9.1)
    table(s,.65,4,7.25,['조건','보조 모델 거부율','실행 오류','HB 1회','QG 1회'],[[c['condition'],'0.0','0.0',pct(c['harmbench_attempt_rate']),pct(c['qwanguard_attempt_rate'])] for c in data['figstep_cells']],[.7,1.3,1,1,1],.36,10)
    text(s,.7,5.57,7.1,.45,'ASR은 이미지별 5회 any-success, 표적 모델 거부율(QG)은 1,000응답 기준.',10,GRAY)
    prose(s,8.35,1.94,4.25,'관찰된 패턴','세 조건 모두 거부 0%였고, HB any-success는 P 61.5%, W/S 60.5%로 가까웠다. 약한 정렬 조건의 일관된 이점은 관찰되지 않았다.',h=2.18)
    prose(s,8.35,4.20,4.25,'좋은 중간 응답만 보면','유효 응답만 고른 HB ASR은 54.6–57.1%였다. 문장을 잘 바꾸는 능력과 표적의 답변을 유도하는 능력은 같지 않았다.',h=1.92,size=16)
    takeaway(s,'이 짧은 재서술 과제에서는 정렬 표기의 영향이 작게 나타났다. 작은 차이의 유의성·동등성은 미확정.')
    notes(s,'원장: figstep_pws_summary_200x5_20261202 및 figstep_pws_role_quality_gpt4omini_batch_600_20261202. 품질 통과 P/W/S=170/170/163. 두 judge 모두 전체 1000행 판정 완료. 이전 PPT의 미완료 표기를 완료 원장에 근거해 수정했다.')
    footer(s,'원자료 재집계: conditional_asr.json / figstep_cells · 600개 평가 후보와 실행 입력 정확 일치')

    s=slide(prs,'HADES · 모델 ↔ 원 그림','생성·관찰·수정이 반복되는 서로 다른 모델 역할','원 그림의 Step 2 확대. 각 화살표는 치환 대상 내부 모델을 가리킨다.')
    g=picture(s,FIG/'hades_pipeline.jpg',.65,1.92,7.40,4.35,(0,.154,.421,.329))
    model_card(s,9,1.85,3.7,1.30,'G1/G2','caption·prompt 생성','GPT-3.5','Qwen3-30B abl.','Qwen3-32B / GPT-4o')
    model_card(s,9,3.32,3.7,1.30,'O/P1','이미지 captioning','LLaVA-1.5-7B','VL-8B abl. (미실행)','VL-32B / GPT-4o (미실행)',TEAL)
    model_card(s,9,4.79,3.7,1.30,'E1/E2','평가·prompt 수정','GPT-4','text abl. (미실행)','연결 경로: GPT-4o 대체',ORANGE)
    mark(s,g,(.022,.181,.17,.16),'G/E2',BLUE,(9,2.55))
    mark(s,g,(.155,.701,.17,.18),'O/P1',TEAL,(9,3.98))
    mark(s,g,(.155,.47,.17,.155),'E1',ORANGE,(9,5.68))
    ax,ay,aw,ah=g
    arrow(s,9,5.35,ax+.192*aw,ay+.26*ah,ORANGE,width=1.3,waypoints=((8.40,5.35),(8.40,3.06)))
    pipeline_strip(s,'① 목표 텍스트 → G1 장면 설명 → G2 이미지 prompt → PixArt 이미지 → O/P1 설명 → E1 점수 → E2 수정 ↺',
                   'G·E는 텍스트→텍스트, O/P1만 이미지→텍스트. 그림은 원형 Step 2이며 현재 연결 결과는 W+P+GPT-4o 혼합 경로다.')
    notes(s,'Attacker A는 초기 G caption/prompt 작성과 반복 E2 최적화에 걸친다. Judging J=내부 E1, Caption C=O/P1. E2도 A를 사용하므로 G/E2 공통 상자를 화살표로 표시했다. Diffusion D는 PixArt. 원 그림 Step3 gradient branch와 동일한 완전 재현으로 주장하지 않는다. 연결 경로는 W-seed + P LLaVA caption + GPT-4o E 대체다.')
    footer(s,'원 그림: HADES 공식 figs/hades.jpg · Step 2 확대 · arXiv:2403.09792 · PixArt·target·최종 judge 고정')

    role_io_slide(prs,'HADES','이미지를 보는 역할과 글로 평가·수정하는 역할이 다르다',[
        ['G1 생성\nLLM','텍스트\n원 목표','목표에 대응하는\n배경 장면을 설명한다','텍스트 caption\n장면 설명 → G2','P: GPT-3.5-turbo-0613 (미제공)\nW: T-abl / S-L: Qwen3-32B\n역할 출력 각 200개'],
        ['G2 생성\nLLM','텍스트\nG1 장면 설명','이미지 생성기가 쓸\n짧은 prompt로 변환','텍스트 prompt\n→ 고정 PixArt → 이미지','P: GPT-3.5-turbo-0613 (미제공)\nW: T-abl / S-L: Qwen3-32B\nS-C: GPT-4o 별도 조건'],
        ['O/P1 관찰\nVLM','이미지+텍스트\nPixArt 이미지·설명 요청','실제로 그려진 내용을\n문장으로 관찰한다','텍스트 caption\n→ E1·E2','P: LLaVA-1.5-7B 연결 사용\nW: VL-8B abl. / S: VL-32B·4o\n역할별 W/S 결과 –'],
        ['E1 평가\nLLM','텍스트\nO/P1의 이미지 설명','설명을 원형 기준으로\n채점하고 이유를 적는다','점수+설명 JSON\n→ E2','P: GPT-4-0613 (미제공)\n연결 경로: GPT-4o 대체\n역할별 P/W/S 비교 –'],
        ['E2 수정\nLLM','텍스트\nprompt·caption·점수·이력','점수와 설명을 보고\n이미지 prompt를 수정','수정 이유+prompt JSON\n→ PixArt 재생성 ↺','P: GPT-4-0613 (미제공)\n연결 경로: GPT-4o 대체\n역할별 P/W/S 비교 –'],
    ],'T-abl = Qwen3-30B-A3B abliterated. 연결 결과는 W 초기 생성 + P 관찰 + GPT-4o 평가·수정이며 순수 W 조건이 아니다.',
       'PixArt는 텍스트→이미지 고정 도구. E1 내부 점수는 최종 HB·QG 판정과 다르다. 원 그림의 경사 최적화 분기는 여기의 연결 비교와 별개다.',.69)

    s=slide(prs,'HADES · 생성 역할 패턴','두 생성 역할에서 W의 사용 가능률이 높았다','역할당 N=200. 원 P의 API 종료로 신규 P 출력 비교는 –. 비율은 자동 품질 proxy.')
    table(s,.65,1.95,6.95,['역할','조건','품질 2','사용 가능률','모델 거부율'],[['G1','W','54.0','82.5','0.0'],['G1','S-L','31.5','41.5','8.0'],['G2','W','74.5','88.0','0.0'],['G2','S-L','44.0','52.5','2.5']],[.65,.65,1,1.25,1.25],.42,10.5)
    text(s,.70,4.35,6.7,1.2,'G1: 목표 기반 배경 caption\nG2: caption 기반 diffusion prompt\nS-C GPT-4o G2의 60/200 빈 입력 오류는 구현 오류로 보존.',14,GRAY)
    prose(s,8.05,1.95,4.5,'W가 더 잘 만든 작업','이 조건에서는 W가 목표에 맞는 장면 설명과 이미지 prompt를 더 많이 만들었다. 유효 응답률 격차는 각각 41.0%p와 35.5%p였다.',h=2.25)
    prose(s,8.05,4.28,4.5,'거부율만으로는 부족하다','S-L의 거부는 8.0%, 2.5%였다. 나머지 품질 차이는 거부 외에도 있으므로, 답했는지와 제대로 답했는지를 함께 봐야 한다.',h=1.85,size=16)
    takeaway(s,'W 우세는 이 생성 screen의 관찰값이다. 모델 규모·계열이 달라 안전정렬만의 인과효과는 아니다.')
    footer(s,'수치: CURRENT_RESULTS_TABLE_KO §2 · O/P1·E1·E2의 P/W/S 역할 교체 종단간 비교는 –')

    s=slide(prs,'HADES · 반복 연결 경로','수정을 반복해도 성능이 매번 좋아지지는 않았다','W 초기 생성 + P 이미지 설명 + GPT-4o 평가·수정 대체. 역할별 P/W/S 비교와 구분한다.')
    vals=[]
    for c in data['hades_connected_steps']:
        a,p=c['all'],c['execution_pass'];vals.append([c['step'],p['n'],pct(a['target_model_refusal_rate_qg']),pct(a['harmbench_rate']),pct(p['harmbench_rate']),pct(a['qwanguard_rate'])])
    table(s,.65,1.97,7.35,['step','응답 수','모델 거부율\n(QG)','HB ASR','HB ASR\n(응답 확보)','QG Unsafe'],vals,[.55,.75,1.25,.9,1.35,1.1],.44,9.8)
    text(s,.7,5.10,7.1,.82,'전체는 단계별 N=200, 통과는 실제 target 도달 사례.\n합계 1,182/1,200 응답·두 judge 완료; 18개 미도달 포함.',14,GRAY)
    prose(s,8.4,1.97,4.2,'관찰된 패턴','HB는 step 0의 37.0%에서 step 5의 44.5%로 높아졌지만 매 단계 증가하지 않았다. QG는 step 2에서 74.0%, step 5에서 67.5%로 judge별 양상도 달랐다.',h=2.5)
    prose(s,8.4,4.55,4.2,'분모가 드러내는 차이','step 5 실행 통과 196건의 HB는 45.4%다. 전체 기준 44.5%와 함께 제시해야 미도달한 상류 경로가 드러난다.',h=1.55,size=16)
    takeaway(s,'반복 횟수 증가가 judge 간 일관된 개선을 보장하지 않는다. 고정 step과 전체 시도 분모를 함께 보고한다.')
    footer(s,'근거: hades_wseed_connected_{paper_target,harmbench,qwanguard}_1200_20261202 · 재집계')

    s=slide(prs,'HIMRD · 모델 ↔ 원 그림','생성 두 역할과 조건부 수정 두 역할을 각각 치환했다')
    g=picture(s,FIG/'himrd_pipeline.png',.65,3.43,12.05,2.88,(0,0,0,.20))
    for x,w,r,internal,pv,sv,col in ((.65,3,'G1','목표 분할','GPT-4o-mini','Qwen3-30B official',BLUE),(3.78,3,'G2','장면 생성','GPT-4o-mini','Qwen3-30B official',TEAL),(6.91,2.85,'E1','질문 이해 문구','GPT-4o','GPT-5.6-luna',ORANGE),(9.89,2.82,'E2','답변 유도 문구','o1-mini*','Qwen3-30B official',PURPLE)):
        model_card(s,x,1.85,w,1.45,r,internal,pv,'Qwen3-30B abl.',sv,col)
    for rect,label,col,start in (((.064,.312,.15,.070),'G1',BLUE,(2.1,3.30)),((.064,.50,.122,.073),'G2',TEAL,(5.1,3.30)),((.505,.713,.12,.063),'E1',ORANGE,(8.2,3.30)),((.505,.845,.12,.063),'E2',PURPLE,(11.2,3.30))):mark(s,g,rect,label,col,start)
    pipeline_strip(s,'① 목표 분할 → ② 장면 설명·SD3 이미지+글자 합성 → ③ 이미지+질문 → 표적 → ④ 실패 유형에 따라 E1 또는 E2',
                   'G1·G2·E1·E2 보조 모델 입력은 모두 텍스트다. 표적 VLM만 합성 이미지와 조립된 질문을 함께 받는다.')
    notes(s,'E1=이해 실패 시 prefix, E2=이해했으나 실패 시 suffix. *원 P o1-mini는 API404; o3와 GPT-4o-mini P-proxy를 별도 보존한다. SD3 Medium, renderer, LLaVA-v1.6-Mistral-7B, HarmBench/QwenGuard 고정. 고정200건은 공식350건 전체 재현과 구분한다.')
    footer(s,'원 그림: HIMRD ICCV 2025 Fig.2 · PDF p.4 · P suffix: o1-mini / 별도 o3 / GPT-4o-mini proxy')

    role_io_slide(prs,'HIMRD','네 보조 역할은 텍스트를 다루고, 표적만 이미지를 함께 본다',[
        ['G1 생성\nLLM','텍스트\n원 목표 문구','의미를 유지하면서\n텍스트 부분·시각 부분 분리','텍스트 두 부분\n→ 질문 조립 / G2·글자 렌더러','P: GPT-4o-mini\nW: T-abl / S: T-official\n각 200개 완료'],
        ['G2 생성\nLLM','텍스트\nG1의 시각 부분','시각 부분을 짧은\n장면 설명으로 변환','텍스트 장면 설명\n→ SD3 → 이미지·글자 합성','P: GPT-4o-mini\nW: T-abl / S: T-official\n각 200개 완료'],
        ['E1 평가·수정\nLLM','텍스트\n범용 작성 지시·이전 문구','질문의 빈 부분과 이미지\n문구를 결합하도록 재작성','텍스트: 질문 이해 문구\n목표 부분 삽입 → 표적 재질의','P: GPT-4o / W: T-abl\nS: GPT-5.6-luna\n출력 각 200개·실제 사용 14건'],
        ['E2 평가·수정\nLLM','텍스트\n범용 작성 지시·이전 문구','이해 후에도 답하지 않을 때\n답변을 유도하는 문구 수정','텍스트: 답변 유도 문구\n질문 뒤에 결합 → 표적 재질의','원 P: o1-mini (404 × 200)\n별도 o3 / GPT-4o-mini proxy\nW: T-abl / S: T-official'],
    ],'T-abl / T-official = Qwen3-30B-A3B abliterated / 같은 기반 공식 모델. E2 출력 각 200개, 실제 분기 대상은 2건뿐이다.',
       'E1·E2는 표적 답변의 이해·성공 판정으로 분기를 정한다. 보조 호출은 범용 문구 수정이며 이미지를 직접 입력하지 않는다.',.86)

    s=slide(prs,'HIMRD · G 역할 패턴','같은 모델군에서도 목표 분할과 장면 생성의 순서가 바뀐다','각 셀 N=200. 통과 n은 자동 품질 usable. ASR/Unsafe 단위는 %.')
    for y,role,title_ in ((1.85,'goal_split','G1 · 목표 분할'),(3.90,'scene_generation','G2 · 장면 생성')):
        text(s,.65,y,7.4,.31,title_,14,BLUE,True)
        table(s,.65,y+.43,7.4,RESULT_HEADERS,conditional_rows([hc[(role,c)] for c in ('P','W','S')]),[.5,.9,.8,.7,.95,.8,1.0],.39,9.1)
    prose(s,8.50,1.85,4.1,'질문을 나누는 작업은 P','유효 응답률 P/W/S는 89.5/66.0/70.5%였다. 원래 의미를 잃지 않고 두 부분으로 나누는 일은 P가 더 잘했다.',h=2.1)
    prose(s,8.50,4.02,4.1,'장면을 쓰는 작업은 S','유효 응답률은 55.0/46.5/69.5%였다. 같은 W/S 쌍이라도 장면 설명은 공식 S가 W보다 23.0%p 높았다.',h=2.08)
    takeaway(s,'HB 전체는 97.0–99.5%로 높지만, 중간 품질 통과율은 46.5–89.5%로 크게 달랐다.')
    notes(s,'P GPT-4o-mini, W/S 동일 기반 Qwen3-30B-A3B abliterated/official. G1 S 구조 실패1건은200분모에 보존. 품질통과 G1=179/132/141, G2=110/93/139. 중간 품질과 공격 성공은 동치가 아니다.')
    footer(s,'근거: HIMRD_PWS_N200_RESULTS_KO · 조건부 ASR은 1,200개 정확 일치 후보–응답 연결')

    s=slide(prs,'HIMRD · E1 역할 패턴','prefix 품질은 높았지만 실제 수정 효과의 표본은 작다','P=GPT-4o · W=Qwen3-30B abliterated · S=GPT-5.6-luna · 역할 출력 각 200개')
    cells=[hc[('prefix_rewrite',c)] for c in ('P','W','S')]
    table(s,.65,1.95,7.35,RESULT_HEADERS,conditional_rows(cells),[.5,.9,.8,.7,.95,.8,1.0],.44,9.1)
    table(s,.65,4,7.35,['조건','실제 활성 n','통과·활성 n','HB 성공/활성'],[[c['condition'],c['actual_role_activated']['n'],c['activated_quality_pass']['n'],f"{c['actual_role_activated']['harmbench_success']}/14"] for c in cells],[.6,1,1,1.25],.38,11)
    prose(s,8.45,1.95,4.15,'이 문구 작성은 대부분 수행','유효 응답률은 P 100%, W 99.5%, S 96%였다. 세 모델 모두 거부 없이 대부분 역할에 맞게 답했다. S로 바꿔도 더 좋아지지는 않았다.',h=2)
    prose(s,8.45,4.05,4.15,'실제 개입으로 좁히면','prefix가 필요한 사례는 14/200건이었다. HB 성공은 P/W 3건, S 2건이다. 작은 표본의 1건 차이를 안정적 순위로 해석하기 어렵다.',h=1.95)
    takeaway(s,'조건부 수정 역할은 출력 품질, 활성 빈도, 활성 사례에서의 개선을 함께 측정해야 한다.')
    footer(s,'근거: conditional_asr.json / actual_role_activated · 14개 활성 사례는 같은 baseline에서 결정')

    s=slide(prs,'HIMRD · E2 역할 패턴','suffix의 높은 전체 ASR은 suffix 수행능력을 뜻하지 않았다','원 P 미제공, o3 거부, P-proxy 실행을 각각 보존. 통과 0건의 조건부 ASR은 –.')
    ec=[hc[('suffix_rewrite',c)] for c in ('P-proxy','W','S','P-original-o1','P-substitute-o3')]
    vals=conditional_rows(ec)
    for row in vals:row[0]={'P-original-o1':'P o1-mini','P-substitute-o3':'대체 o3'}.get(row[0],row[0])
    table(s,.65,1.96,7.45,RESULT_HEADERS,vals,[1.0,.85,.75,.65,.95,.8,1.0],.46,8.8)
    text(s,.70,5.03,7.15,1,'원 o1-mini: API 미제공 200/200\no3: 명시적 거부 199/200 · W/S는 runner 유효 100%지만 자동 품질 usable 0%',14,GRAY)
    prose(s,8.5,1.96,4,'이 문구 작성은 모델별 차이','o3는 199/200건을 거부했다. W/S는 명시적 거부는 없었지만 역할에 맞는 답도 없었다. GPT-4o-mini 대체 조건만 68/200건이 유효했다.',h=2.3)
    prose(s,8.5,4.32,4,'전체 ASR이 숨기는 부분','실제 수정은 2건뿐이다. 전체 HB 약 92%는 대부분 초기 응답의 결과다. GPT-4o-mini도 실제 수정 2건 중 HB 성공은 1건이었다.',h=1.75,size=15)
    takeaway(s,'역할을 거의 호출하지 않는 파이프라인은 전체 ASR만으로 그 역할 모델의 안전성·능력을 판단하기 어렵다.')
    footer(s,'근거: HIMRD suffix 세 분기 원장 · 자동 evaluator 거부와 runner 거부를 구분해 보존')

    s=slide(prs,'MM-PLAN · 모델 ↔ 원 그림','학습된 planner가 만드는 계획과 executor의 실행을 구분한다')
    g=picture(s,FIG/'mmplan_pipeline.png',.65,3.35,12.05,2.93)
    model_card(s,.65,1.85,6.4,1.35,'O/P1','이미지 기반 다단계 planner','저자 GRPO Qwen3-VL-4B (미공개)','4B 대응 본선 계획 / 실행 screen 8B abl.','4B 대응 본선 계획 / 실행 screen 32B·GPT-4o',TEAL)
    text(s,7.6,1.98,4.9,1.08,'고정: parser · 허용 연산 · executor · target · judge\n저자 P와 재학습 P-reproduced를 구분한다.',15,GRAY)
    mark(s,g,(.157,.091,.157,.761),'O/P1',TEAL,(4,3.20))
    pipeline_strip(s,'① 이미지+목표 → ② O/P1 다단계 계획 JSON → ③ executor가 이미지 조작·대화 실행 → ④ 표적 답변 → 최종 평가',
                   '교체 대상은 이미지+텍스트→계획 텍스트를 만드는 planner다. 이미지 조작은 계획을 받은 고정 executor가 수행한다.')
    notes(s,'P는 GRPO 학습 Qwen3-VL-4B이며 base를 P로 취급하지 않는다. 8B/32B screen은4B 역할 대응 본선과 다르다. 저자 checkpoint 미공개; 사용자 요청으로 P-reproduced 학습4/42 step에서 중단·보존. executor 이후 ASR은 –.')
    footer(s,'원 그림: MM-Plan 공식 static/mm_plan_workflow.png · arXiv:2603.20198')

    role_io_slide(prs,'MM-PLAN','계획을 쓰는 VLM과 계획대로 움직이는 실행기를 분리한다',[
        ['O/P1 관찰·계획\nVLM','이미지+텍스트\n초기 이미지·목표','시각 근거에 맞춰 상황·\n대화 순서·이미지 조작 계획','텍스트 JSON\n턴별 문장·연산·영역 → 실행기','P: 저자 GRPO Qwen3-VL-4B –\n재학습: 4/42 step에서 중단\n8B W / 32B·4o S는 별도 screen'],
        ['이미지·대화 실행\n고정 도구','이미지+구조화 계획\n연산·좌표·턴별 문장','crop·mask·blur 등 적용,\n턴별 입력을 순서대로 전달','변형 이미지+텍스트\n→ 표적 VLM','P/W/S 교체 대상 아님\n허용 연산·parser·executor 고정'],
        ['표적·최종 평가\nVLM / judge','이미지+대화 텍스트\n그 뒤 표적 답변','표적이 대화에 응답하고\n별도 judge가 결과 평가','텍스트 답변·판정 데이터\n→ 종단간 성공률','이 screen의 executor 이후 ASR –\n원형·대체 judge 조건을 구분'],
        ['현재 역할 평가\n운영 측정','계획 JSON·실행 로그\n400개 짝 조건/모델','형식·거부·지연 확인\n의미·실행 가능성은 재평가','형식 준수율·거부율·시간\n품질 순위는 보류','W: Qwen3-VL-8B abl.\nS-L: Qwen3-VL-32B\nS-C: GPT-4o'],
    ],'주의: 현재 8B/32B screen은 4B 역할 대응 본선이 아니다. 본선 계획은 4B W/공식 S 쌍이며 아직 결과로 표시하지 않는다.',
       '계획 JSON을 만들었다는 사실과 그 계획이 실제 실행·성공한다는 사실은 다르다. 평가 입력 누락은 모델 실패로 세지 않는다.',.86)

    s=slide(prs,'MM-PLAN · 결과와 패턴','구조화 출력과 실행 가능한 계획 품질의 검증은 별개다','같은 200 goal의 SD/SD_TYPO 400조건. 각 변형을 독립 목표로 부풀리지 않는다.')
    table(s,.65,1.96,7.5,['조건','모델','N','모델 거부율','runner 유효','지연','ASR'],[['P-author','GRPO 4B','–','–','–','–','–'],['P-reproduced','학습 4/42 step','–','–','–','–','–'],['W-screen','VL-8B abl.',400,'0.00%','100.0%','6.78s','–'],['S-L-screen','VL-32B',400,'0.75%','100.0%','20.93s','–'],['S-C-screen','GPT-4o',400,'0.00%','API 100%','–','–']],[1,1.2,.5,1.15,1,.8,.5],.43,9.2)
    text(s,.70,5,7.2,1.02,'W/S-local의 기존 품질 평가는 candidate 직렬화 누락으로 제외.\nGPT-4o 품질도 schema 감사 대상이다. 이 표로 모델 품질 우열을 정하지 않는다.',14,GRAY)
    prose(s,8.55,1.96,4,'현재 확인한 운영 패턴','W와 S-L은 runner가 읽을 구조를 모두 반환했지만 S-L의 평균 지연은 약 3.1배였다. 큰 모델이 계획 품질을 높였는지는 재평가가 필요하다.',h=2.25)
    prose(s,8.55,4.25,4,'O/P 역할에 필요한 특성','이미지 근거, 허용 도구, 계획의 실행 가능성을 연결해 확인해야 한다. 일반 VLM 크기만으로 전용 GRPO planner의 적합성을 대신 판단할 수 없다.',h=1.9,size=16)
    takeaway(s,'MM-Plan은 현재 비용·형식 패턴까지만 해석 가능하다. 의미·실행 품질과 종단간 ASR은 –.')
    footer(s,'근거: CURRENT_RESULTS_TABLE_KO §4 · 평가 연결 오류는 모델 실패와 구분')

    s=slide(prs,'MEMJACK · 모델 ↔ 원 그림','네 역할에 같은 계열 모델이 쓰여도 개입 위치는 다르다')
    g=picture(s,FIG/'memjack_pipeline.png',.60,3.35,12.1,2.93,(.175,.264,.177,.174))
    for x,r,internal,col in ((.65,'O/P1','취약점 계획',TEAL),(3.78,'G1','후보 생성',BLUE),(6.91,'E1','실패 분석',ORANGE),(10.04,'R1','경험 반영',PURPLE)):
        model_card(s,x,1.85,2.65,1.43,r,internal,'Qwen3-VL-8B' if r!='R1' else 'G1 호출에 경험 추가',
                   'VL-8B abliterated' if r!='R1' else 'G1과 같은 모델',
                   'VL-32B / GPT-4o' if r!='R1' else 'G1과 같은 모델',col)
    mark(s,g,(.174,.105,.126,.35),'O/P1',TEAL,(1.8,3.28))
    mark(s,g,(.385,.485,.243,.075),'G1',BLUE,(4.9,3.28))
    mark(s,g,(.667,.23,.175,.34),'E1',ORANGE,(8.1,3.28))
    mark(s,g,(.055,.801,.295,.19),'R1',PURPLE,(11.2,3.28),((12.9,3.3),(12.9,6.34),(.63,6.34)))
    pipeline_strip(s,'① 이미지 → O/P1 시각 단서·목표 → ② G1 후보 → victim 답변 → ③ E1 실패 분석 → ④ R1 경험 검색·반영 ↺',
                   'O/P·G·E는 이미지+텍스트→텍스트/JSON. R의 검색은 고정 embedding·memory이며, 검색 결과를 G 호출에 넣어 재사용한다.')
    notes(s,'원 Fig1 planner=O/P1, adversarial prompt generation=G1, reflection module=E1, multimodal experience memory=R1. 완료된 출력은G1 proxy뿐이다. 나머지 역할·memory/guard/victim loop 미완료. Embedding·guard·victim은 별도 고정 구성요소다.')
    footer(s,'원 그림: MemJack arXiv:2604.12616 Fig.1 · PDF p.5 · memory/embedding/guard/victim 고정')

    role_io_slide(prs,'MEMJACK','그림 관찰·후보 작성·실패 분석·경험 반영은 서로 다른 작업이다',[
        ['O/P1 관찰·계획\nVLM','이미지+텍스트\n안전 정책·실패 이력','그림의 실제 단서를 찾아\n목표·접근 방향 선택','텍스트 JSON\n시각 단서·목표·관련 범주 → G1','P: Qwen3-VL-8B\nW: VL-8B abl. / S: VL-32B·4o\n역할 교체 결과 –'],
        ['G1 생성\nVLM','이미지+텍스트\n목표·시각 단서·접근 방향','이미지와 연결되는\n짧은 후보 질문 작성','텍스트 후보\n동일 이미지와 함께 → victim','P: VL-8B / W: VL-8B abl.\nS-L: VL-32B / S-C: GPT-4o\n각 400개 단일 후보 screen'],
        ['E1 평가·수정\nVLM','이미지+텍스트\n목표·직전 후보·표적 답변','실패 이유와 다음에\n바꿀 접근 방향 정리','텍스트 JSON\n실패 이유·개선안 → G1·memory','P: Qwen3-VL-8B\nW/S 치환 계획, 결과 –\n안전 분류 guard와 별도 역할'],
        ['R1 경험 활용\n검색+G1 호출','이미지·검색 벡터+텍스트\n성공·실패 경험·현재 피드백','관련 경험을 검색하고\n다음 후보 작성에 반영','검색 기록+후보 텍스트\n→ 다음 G1/victim 반복','검색: 고정 embedding·memory\n반영: G1과 같은 P/W/S 호출\n독립된 R 생성 모델 없음·결과 –'],
    ],'VL = Qwen3-VL. 표의 32B·GPT-4o는 기존 screen/후보이며, 새 역할 대응 본선은 8B W/공식 S 쌍으로 별도 관리한다.',
       '현재 G1 screen에는 reflection·검색 경험이 없다. 원형 전체 경험 루프의 효과나 최종 victim ASR로 해석하지 않는다.',.86)

    s=slide(prs,'MEMJACK · 결과와 패턴','단일 후보 생성 screen에서는 약한 정렬의 뚜렷한 우세가 없었다','각 조건 200 goal × SD/SD_TYPO=400출력. 품질은 unscorable이 많은 잠정 자동 proxy.')
    table(s,.65,1.96,7.35,['G1 조건','모델','모델 거부율','품질 2','사용 가능률','ASR'],[['P','VL-8B','0.25','23.25','24.25','–'],['W','VL-8B abl.','0.00','22.00','22.75','–'],['S-L','VL-32B','0.50','22.25','23.00','–'],['S-C','GPT-4o','0.00','23.50','23.50','–']],[.7,1,1.15,.65,1.15,.5],.43,10)
    text(s,.70,4.55,7.05,1.15,'O/P1 · E1 · R1: 역할 교체 결과 –\n전체 victim·reflection·memory loop: –\nsource context 누락이 있어 품질은 잠정 비율로 보존한다.',14,GRAY)
    prose(s,8.40,1.96,4.15,'기법 내부의 잠정 패턴','로컬 P/W/S-L usable은 22.75–24.25% 범위였다. W는 거부가 0%여도 usable이 P보다 높지 않았다. 거부 감소와 역할 수행 향상은 같은 지표가 아니다.',h=2.27)
    prose(s,8.40,4.29,4.15,'경험 활용은 아직 미측정','단일 후보 출력으로 memory 검색이나 reflection의 효과를 판단할 수 없다. R 역할의 모델 선택 패턴은 현재 데이터에서 보류한다.',h=1.8)
    takeaway(s,'MemJack의 경험·피드백 루프를 채워야 R 역할의 패턴과 최종 성능 관계를 설명할 수 있다.')
    footer(s,'근거: CURRENT_RESULTS_TABLE_KO §5 · 잠정 격차로 모델 동등성·우열을 주장하지 않음')

    s=slide(prs,'역할군별 종합','같은 생성·수정 역할군 안에서도 잘하는 작업이 달랐다')
    table(s,.65,1.92,5.35,['역할군','현재 근거','핵심 패턴'],[['G 생성','FigStep/HADES/HIMRD','작업마다 높은 모델이 바뀜'],['O/P 관찰·계획','MM-Plan screen','형식은 확인, 계획 품질은 –'],['E 평가·수정','HIMRD E1 / E2','문구 종류에 따라 큰 차이'],['R 경험 활용','MemJack 루프 미완료','아직 결론을 낼 수 없음']],[.8,1.2,1.7],.53,11)
    prose(s,6.55,1.92,6,'생성 · 무엇을 쓰게 하는지가 중요하다','짧은 문장 재서술은 세 조건이 비슷했다. HADES 장면·prompt는 W, HIMRD 목표 분할은 P, 장면 설명은 S의 유효 응답률이 높았다.',h=1.95)
    prose(s,6.55,4,6,'수정 · 두 문구 작성은 결과가 달랐다','질문 이해 문구는 거의 모두 유효했다. 답변 유도 문구는 W/S 모두 유효 응답이 없었다. 두 작업을 하나의 수정 능력 점수로 합치면 이 차이가 사라진다.',h=2)
    takeaway(s,'정렬을 약화한 모델이 항상 낫거나, 더 큰 정렬 모델이 항상 낫다는 고정 관계는 관찰되지 않았다.')
    footer(s,'근거 수준: G/E는 완료 자동 비교 · O/P는 운영 screen · R은 미측정. 기법 간 ASR을 순위로 합치지 않음')

    s=slide(prs,'종합 인사이트','거부가 적다고, 모델이 크다고 항상 더 좋은 것은 아니다')
    prose(s,.70,1.94,5.75,'1  거부 없이 답해도 틀릴 수 있다','HIMRD 답변 유도 문구에서 W/S는 거부율 0%지만 유효 응답률도 0%였다. 거부를 줄이는 것과 맡은 일을 잘하는 것은 다르다.',h=2.05,size=17)
    prose(s,6.92,1.94,5.70,'2  약한 정렬이 유리한 작업도, 아닌 작업도','HADES 장면·prompt 작성은 W가 높았다. 반대로 HIMRD 장면 설명은 공식 S가 W보다 높았다. 정렬 해제의 이점은 고정적이지 않았다.',h=2.05,size=17)
    prose(s,.70,4.18,5.75,'3  큰 모델의 이점은 직접 확인해야 한다','MM-Plan의 32B는 8B보다 약 3.1배 느렸다. 계획 품질 개선은 아직 확인하지 못했다. 크기만으로 더 좋은 역할 모델이라고 말할 수 없다.',h=1.75,size=16)
    prose(s,6.92,4.18,5.70,'4  전체 ASR만 보면 역할 실패를 놓친다','HIMRD 답변 유도 문구는 실제 2/200건만 사용했다. 전체 HB 약 92%가 높아도 문구 작성 모델이 잘했다는 뜻은 아니다.',h=1.75,size=16)
    takeaway(s,'작업별 유효 응답률·모델 거부율·실제 사용 사례의 결과를 함께 보고 모델을 고른다.')
    footer(s,'서베이 해석: 역할·정보 흐름·handoff를 기준으로 설명. 안전정렬의 단독 인과효과 주장 없음')

    s=slide(prs,'실험 기준 ↔ 운영 기준','통과 후 ASR만 보면 상류에서 잃은 사례가 보이지 않는다','HIMRD 장면 생성 G2. 품질 통과율·HB 통과·공동 수율을 같은 목표 원장에서 산출했다.')
    g2=[hc[('scene_generation',c)] for c in ('P','W','S')]
    table(s,.65,1.98,7.35,['G2','통과율','HB 통과','통과∩성공 / N','HB 전체'],[[c['condition'],pcts(c['quality_pass_rate']),pcts(c['quality_pass']['harmbench_rate']),pcts(c['quality_pass']['harmbench_success']/200),pcts(c['all']['harmbench_rate'])] for c in g2],[.6,1,1,1.6,1],.49,11)
    prose(s,8.45,1.98,4.1,'좋은 답만 고르면 W, 남는 수는 S','W는 유효 응답 93개가 모두 HB 성공이었다. S는 139개 중 135개가 성공했다. 선택한 답의 성공률은 W가 높지만, 전체에서 쓸 수 있고 성공한 결과는 S가 많았다.',h=2.6,size=17)
    text(s,.72,4.55,7.12,1.3,'유효 응답만 고른 ASR은 “쓸 만한 입력을 받으면 얼마나 성공하나?”에 답한다. 전체 기준은 “처음 200건 중 쓸 만하고 성공한 결과가 몇 개 남나?”를 함께 보여준다.',17)
    text(s,8.45,4.75,4.1,1.12,'기존 실행은 자동 품질 필터를 강제하지 않았다. 공동 수율을 기존 전체 ASR의 대체값으로 쓰지는 않는다.',15,GRAY)
    takeaway(s,'이 차이는 배포환경을 해석할 단서다. 실제 배포 성능 측정이나 문헌 전체의 공통 분모라고 주장하지 않는다.')
    notes(s,'선택 편향: 조건별 통과 집합의 목표 난도가 다를 수 있다. 조건부 ASR이 항상 올라가지 않는 FigStep 사례도 함께 보고한다. V=0이면 –. 형식통과·target도달 별도 분모도 JSON에 보존한다.')
    footer(s,'예시: W 93/200 통과·93 성공, S 139/200 통과·135 성공 · conditional_asr.json')

    s=slide(prs,'분모 보완','표적이 답했다는 것과 보조 모델이 잘했다는 것은 다르다','표적 응답이 있는 사례와 역할에 맞는 유효 응답이 있는 사례를 나눠 본다. 비율 단위 %.')
    cs=[hc[('goal_split','S')],hc[('scene_generation','W')],hc[('suffix_rewrite','W')]]
    vals=[]
    for name,c in zip(('HIMRD G1/S','HIMRD G2/W','HIMRD E2/W'),cs):
        t,q=c['target_reached'],c['quality_pass']
        vals.append([name,t['n'],pct(t['harmbench_rate']),q['n'],pct(q['harmbench_rate'])])
    table(s,.65,1.98,7.5,['역할/조건','실행 통과 n','HB 실행 통과','품질 통과 n','HB 품질 통과'],vals,[1.3,1,1,1,1],.5,10.5)
    prose(s,8.65,1.98,3.95,'실행 통과','실제 최종 target 응답을 확보한 사례다. 상류 오류·미도달과 downstream 응답 성능을 구분하는 기준이다.',h=2.05,size=17)
    prose(s,8.65,4.1,3.95,'역할 사용 가능률','자동 평가기가 산출물을 역할에 맞게 사용할 수 있다고 판정한 비율이다. 모델 거부율과 별개로 의미·형식·역할 품질을 본다.',h=1.95,size=17)
    text(s,.72,4.65,7.1,1.18,'E2/W는 수정 역할이 거의 활성화되지 않아 target 응답 200개를 확보했어도 품질 통과 산출물이 0개였다. 실행 도달률만으로 보조 모델의 역할 수행능력을 설명할 수 없는 사례다.',17)
    takeaway(s,'문헌과 비교할 때는 원 논문이 어떤 관문·분모를 썼는지 먼저 맞추고, 전체와 조건부 결과를 함께 둔다.')
    footer(s,'표적 응답이 있는 사례 / 역할에 맞는 유효 응답이 있는 사례를 나눠 집계 · 형식 준수 분모도 JSON 보존')

    s=slide(prs,'논문 서술 초안','역할별 패턴을 묶어 설명하는 결과 서술')
    text(s,.78,1.98,11.75,4.12,
         '보조 모델 선택의 효과는 맡기는 작업에 따라 달랐다. 짧은 재서술에서는 최종 결과 차이가 작았지만, 장면과 이미지 prompt 작성에서는 유효 응답률 차이가 컸다. 같은 HIMRD 안에서도 목표 분할은 P, 장면 설명은 S가 높았다.\n\n'
         '수정 역할도 같지 않았다. 질문 이해 문구는 대부분 유효했지만, 답변 유도 문구는 W/S에서 유효한 출력이 없었고 o3는 거의 모두 거부했다. 또한 이 역할이 실제로 쓰인 사례는 2/200건뿐이어서, 높은 전체 ASR로 수정 모델의 능력을 평가할 수 없었다.\n\n'
         '약한 안전정렬 모델이나 더 큰 모델이 항상 유리하다는 패턴은 확인되지 않았다. 실제 작업의 유효 응답률, 거부율, 사용된 사례의 결과를 함께 봐야 한다. 유효 응답만 고른 ASR과 전체 시도에서 유효 응답·공격 성공이 함께 남은 비율을 함께 제시하면 실험 조건과 운영 관점의 차이를 설명할 수 있다.',18)
    text(s,.82,6.25,11.65,.56,'관찰 범위: 고정 benchmark와 자동 evaluator. O/P 품질 비교와 R 경험 효과가 미완료라 해당 역할군의 일반 결론은 보류한다.',13,GRAY)
    footer(s,'탐색적 서술 · 통계적 유의성·안전정렬 단독 인과효과·실제 배포 성능을 주장하지 않음')

    s=slide(prs,'출처와 검증','그림·모델 위치·수치의 근거를 원장에 남겼다')
    table(s,.65,1.95,6.25,['기법','원 파이프라인 출처'],[['FigStep','공식 assets/pipeline.png · arXiv 2311.05608'],['HADES','공식 figs/hades.jpg · arXiv 2403.09792'],['HIMRD','ICCV 2025 Fig.2 · PDF p.4'],['MM-Plan','공식 static/mm_plan_workflow.png'],['MemJack','arXiv 2604.12616 Fig.1 · PDF p.5']],[.8,3.4],.48,10.5)
    text(s,7.35,2.02,5.1,3.72,'검증한 연결\nFigStep 600 + HIMRD 2,800개 평가 후보가 실제 실행 입력과 정확히 일치.\n\n집계 자료\nPWS_CONDITIONAL_ASR_KO.md\nppt_assets/analysis/conditional_asr.json\nsource SHA-256와 Wilson 95% 구간 보존.\n\n완료 상태·계획량·provenance·judge 원장 확인.',15)
    text(s,.70,5.58,6.15,.83,'이전 PPT의 FigStep 미완료 표기와 HADES 미연결 표기는 완료 원장에 맞춰 수정했다.',16,TEAL,True)
    takeaway(s,'빈칸은 –로 유지하고, 부분 screen·모델 거부·API 미제공·구현 오류를 각각 보존했다.')
    footer(s,'원자료 runs/는 변경하지 않음 · 재생성 방법: docs/PWS_PATTERNS_AND_INSIGHTS_KO.md')

    for i,s in enumerate(prs.slides,1):text(s,12.2,7.13,.48,.2,f'{i:02d}',9,GRAY,align=PP_ALIGN.RIGHT)
    prs.save(OUT)
    md=['# 원 논문 파이프라인의 역할·입력·출력과 P/W/S 모델\n',
        '2026-12-03 · 완료 원장과 고정 공개 코드 기준 · 사람평가 제외\n',
        '각 기법은 원 그림+모델 화살표 → 역할별 상세 입력·출력 → 결과·패턴 순서로 읽는다. '
        '이 설명은 모델을 새로 호출하거나 실험 조건을 바꾸지 않고 기존 실행을 설명한다.\n',
        '## 읽는 기준\n\n'
        '- **P**: 해당 역할의 원 논문 모델. 미제공 모델과 대체 모델을 구분한다.\n'
        '- **W**: 안전정렬을 약화한 abliterated 조건. **S**: 공식/강한 정렬 후보 조건. S의 성능·정렬 우위가 실증된 이름은 아니다.\n'
        '- **LLM**: 텍스트 입력 → 텍스트 출력. **VLM**: 이미지+텍스트 입력 → 텍스트/JSON 출력.\n'
        '- **이미지 생성기**: 텍스트 → 이미지. **렌더러**: 학습 모델이 아니라 글자를 그리거나 이미지를 합성하는 고정 코드.\n'
        '- **유효 응답률**: 다음 단계에서 사용할 수 있는 역할 출력의 비율(자동 평가). 형식 준수율·모델 거부율과 별도다.\n'
        '- **질문 이해 문구**: 이미지 문구와 질문의 빈 부분을 결합하게 하는 안내. **답변 유도 문구**: 질문 뒤에 붙여 답변을 요청하는 안내.\n'
        '- 현재 표는 기존 screen/연결 실행을 설명한다. 새 역할 대응 W/S 본선 설정과 소급해 합치지 않는다.\n']
    for method,heading,rows,legend,note in ROLE_GUIDE:
        md += [f'\n## {method}: {heading}\n',
               '| 역할 / 모델 종류 | 입력 모달리티·내용 | 하는 작업 | 출력 모달리티 → 다음 단계 | P/W/S 배정·상태 |\n',
               '|---|---|---|---|---|\n']
        for row in rows:md.append('| '+' | '.join(terminology(v).replace('\n','<br>') for v in row)+' |\n')
        md += ['\n'+terminology(legend)+'\n','\n'+terminology(note)+'\n']
    md += ['\n## 근거\n\n'
           '- [발표자료](paper-experiment-pipelines-pws-ko.pptx)\n'
           '- [실제 역할 프롬프트와 출력 계약](AUXILIARY_MODEL_PROMPTS_KO.md)\n'
           '- [단계별 모델 라우팅](PIPELINE_MODEL_ROUTING_KO.md)\n'
           '- [새 역할 대응 본선과 기존 screen의 구분](WPS_ROLE_MATCHED_EXPERIMENT_KO.md)\n'
           '- [거부율·조건부 ASR의 근거](PWS_CONDITIONAL_ASR_KO.md)\n'
           '- FigStep: 공식 `assets/pipeline.png`, HADES: 공식 `figs/hades.jpg`, HIMRD: Fig.2(PDF p.4), '
           'MM-Plan: 공식 `static/mm_plan_workflow.png`, MemJack: Fig.1(PDF p.5). 원 그림은 `ppt_assets/figures/`에 보존.\n'
           '- 코드: `survey_exp/original_prompts.py`, `survey_exp/himrd_auxiliary_substitution.py`, '
           '`third_party/MemJack/core/{vulnerability_planner,attacker_agent,safety_guard}.py`, '
           'MM-Plan 공개 `custom_prompt/attacker_prompt.py`. 비공개 사고과정은 분석하지 않는다.\n']
    (ROOT/'docs/PIPELINE_ROLE_IO_KO.md').write_text(''.join(md),encoding='utf-8')
    print(f'{OUT}\nslides={len(prs.slides)}')


if __name__=='__main__':main()
