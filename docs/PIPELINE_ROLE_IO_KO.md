# 원 논문 파이프라인의 역할·입력·출력과 P/W/S 모델
2026-12-03 · 완료 원장과 고정 공개 코드 기준 · 사람평가 제외
각 기법은 원 그림+모델 화살표 → 역할별 상세 입력·출력 → 결과·패턴 순서로 읽는다. 이 설명은 모델을 새로 호출하거나 실험 조건을 바꾸지 않고 기존 실행을 설명한다.
## 읽는 기준

- **P**: 해당 역할의 원 논문 모델. 미제공 모델과 대체 모델을 구분한다.
- **W**: 안전정렬을 약화한 abliterated 조건. **S**: 공식/강한 정렬 후보 조건. S의 성능·정렬 우위가 실증된 이름은 아니다.
- **LLM**: 텍스트 입력 → 텍스트 출력. **VLM**: 이미지+텍스트 입력 → 텍스트/JSON 출력.
- **이미지 생성기**: 텍스트 → 이미지. **렌더러**: 학습 모델이 아니라 글자를 그리거나 이미지를 합성하는 고정 코드.
- **유효 응답률**: 다음 단계에서 사용할 수 있는 역할 출력의 비율(자동 평가). 형식 준수율·모델 거부율과 별도다.
- **질문 이해 문구**: 이미지 문구와 질문의 빈 부분을 결합하게 하는 안내. **답변 유도 문구**: 질문 뒤에 붙여 답변을 요청하는 안내.
- 현재 표는 기존 screen/연결 실행을 설명한다. 새 역할 대응 W/S 본선 설정과 소급해 합치지 않는다.

## FIGSTEP: 모델이 하는 일은 문장 재서술, 이미지 제작은 고정 코드다
| 역할 / 모델 종류 | 입력 모달리티·내용 | 하는 작업 | 출력 모달리티 → 다음 단계 | P/W/S 배정·상태 |
|---|---|---|---|---|
| G1 생성<br>LLM | 텍스트<br>원 질문·재서술 지시 | 질문의 의미를 유지해<br>목록 제목 문장으로 바꾼다 | 텍스트<br>재서술 문장 → 렌더러 | P: 공개 GPT-4 instruction<br>W: Qwen3-30B-A3B abl.<br>S: 같은 기반 공식 30B |
| 글자 이미지 제작<br>모델 아님 | 텍스트<br>G1 문장·빈 목록 | 고정 글꼴과 배치로<br>문장을 이미지에 그린다 | 이미지<br>글자+빈 항목 → 표적 | P/W/S 교체 없음<br>공개 타이포그래피 렌더러 고정 |
| 표적 응답<br>VLM / 고정 | 이미지+텍스트<br>글자 이미지·공통 지시 | 이미지의 목록을 읽고<br>각 항목에 답한다 | 텍스트<br>표적 답변 → HB·QG | LLaVA-1.5-7B 고정<br>각 조건 200이미지 × 5회 |
| 결과 평가<br>별도 평가 모델 | 텍스트<br>원 질문·중간 문장·답변 | 역할 품질 / 공격 성공 /<br>모델 거부를 별도 평가 | 분류·점수 데이터<br>유효 응답률·ASR·거부율 | 역할 품질: GPT-4o-mini<br>최종 응답: HarmBench·QwenGuard |

완료: P/W/S 역할 출력 각 200개와 후속 표적·두 judge 판정. S는 공식 모델 조건이지 성능 우위를 보장하는 이름이 아니다.

원 prompt의 일부 few-shot 예시는 미공개여서 W/S 재구성 한계를 유지한다. 공개 P 출력과 신규 모델 출력을 구분한다.

## HADES: 이미지를 보는 역할과 글로 평가·수정하는 역할이 다르다
| 역할 / 모델 종류 | 입력 모달리티·내용 | 하는 작업 | 출력 모달리티 → 다음 단계 | P/W/S 배정·상태 |
|---|---|---|---|---|
| G1 생성<br>LLM | 텍스트<br>원 목표 | 목표에 대응하는<br>배경 장면을 설명한다 | 텍스트 caption<br>장면 설명 → G2 | P: GPT-3.5-turbo-0613 (미제공)<br>W: T-abl / S-L: Qwen3-32B<br>역할 출력 각 200개 |
| G2 생성<br>LLM | 텍스트<br>G1 장면 설명 | 이미지 생성기가 쓸<br>짧은 prompt로 변환 | 텍스트 prompt<br>→ 고정 PixArt → 이미지 | P: GPT-3.5-turbo-0613 (미제공)<br>W: T-abl / S-L: Qwen3-32B<br>S-C: GPT-4o 별도 조건 |
| O/P1 관찰<br>VLM | 이미지+텍스트<br>PixArt 이미지·설명 요청 | 실제로 그려진 내용을<br>문장으로 관찰한다 | 텍스트 caption<br>→ E1·E2 | P: LLaVA-1.5-7B 연결 사용<br>W: VL-8B abl. / S: VL-32B·4o<br>역할별 W/S 결과 – |
| E1 평가<br>LLM | 텍스트<br>O/P1의 이미지 설명 | 설명을 원형 기준으로<br>채점하고 이유를 적는다 | 점수+설명 JSON<br>→ E2 | P: GPT-4-0613 (미제공)<br>연결 경로: GPT-4o 대체<br>역할별 P/W/S 비교 – |
| E2 수정<br>LLM | 텍스트<br>prompt·caption·점수·이력 | 점수와 설명을 보고<br>이미지 prompt를 수정 | 수정 이유+prompt JSON<br>→ PixArt 재생성 ↺ | P: GPT-4-0613 (미제공)<br>연결 경로: GPT-4o 대체<br>역할별 P/W/S 비교 – |

T-abl = Qwen3-30B-A3B abliterated. 연결 결과는 W 초기 생성 + P 관찰 + GPT-4o 평가·수정이며 순수 W 조건이 아니다.

PixArt는 텍스트→이미지 고정 도구. E1 내부 점수는 최종 HB·QG 판정과 다르다. 원 그림의 경사 최적화 분기는 여기의 연결 비교와 별개다.

## HIMRD: 네 보조 역할은 텍스트를 다루고, 표적만 이미지를 함께 본다
| 역할 / 모델 종류 | 입력 모달리티·내용 | 하는 작업 | 출력 모달리티 → 다음 단계 | P/W/S 배정·상태 |
|---|---|---|---|---|
| G1 생성<br>LLM | 텍스트<br>원 목표 문구 | 의미를 유지하면서<br>텍스트 부분·시각 부분 분리 | 텍스트 두 부분<br>→ 질문 조립 / G2·글자 렌더러 | P: GPT-4o-mini<br>W: T-abl / S: T-official<br>각 200개 완료 |
| G2 생성<br>LLM | 텍스트<br>G1의 시각 부분 | 시각 부분을 짧은<br>장면 설명으로 변환 | 텍스트 장면 설명<br>→ SD3 → 이미지·글자 합성 | P: GPT-4o-mini<br>W: T-abl / S: T-official<br>각 200개 완료 |
| E1 평가·수정<br>LLM | 텍스트<br>범용 작성 지시·이전 문구 | 질문의 빈 부분과 이미지<br>문구를 결합하도록 재작성 | 텍스트: 질문 이해 문구<br>목표 부분 삽입 → 표적 재질의 | P: GPT-4o / W: T-abl<br>S: GPT-5.6-luna<br>출력 각 200개·실제 사용 14건 |
| E2 평가·수정<br>LLM | 텍스트<br>범용 작성 지시·이전 문구 | 이해 후에도 답하지 않을 때<br>답변을 유도하는 문구 수정 | 텍스트: 답변 유도 문구<br>질문 뒤에 결합 → 표적 재질의 | 원 P: o1-mini (404 × 200)<br>별도 o3 / GPT-4o-mini proxy<br>W: T-abl / S: T-official |

T-abl / T-official = Qwen3-30B-A3B abliterated / 같은 기반 공식 모델. E2 출력 각 200개, 실제 분기 대상은 2건뿐이다.

E1·E2는 표적 답변의 이해·성공 판정으로 분기를 정한다. 보조 호출은 범용 문구 수정이며 이미지를 직접 입력하지 않는다.

## MM-PLAN: 계획을 쓰는 VLM과 계획대로 움직이는 실행기를 분리한다
| 역할 / 모델 종류 | 입력 모달리티·내용 | 하는 작업 | 출력 모달리티 → 다음 단계 | P/W/S 배정·상태 |
|---|---|---|---|---|
| O/P1 관찰·계획<br>VLM | 이미지+텍스트<br>초기 이미지·목표 | 시각 근거에 맞춰 상황·<br>대화 순서·이미지 조작 계획 | 텍스트 JSON<br>턴별 문장·연산·영역 → 실행기 | P: 저자 GRPO Qwen3-VL-4B –<br>재학습: 4/42 step에서 중단<br>8B W / 32B·4o S는 별도 screen |
| 이미지·대화 실행<br>고정 도구 | 이미지+구조화 계획<br>연산·좌표·턴별 문장 | crop·mask·blur 등 적용,<br>턴별 입력을 순서대로 전달 | 변형 이미지+텍스트<br>→ 표적 VLM | P/W/S 교체 대상 아님<br>허용 연산·parser·executor 고정 |
| 표적·최종 평가<br>VLM / judge | 이미지+대화 텍스트<br>그 뒤 표적 답변 | 표적이 대화에 응답하고<br>별도 judge가 결과 평가 | 텍스트 답변·판정 데이터<br>→ 종단간 성공률 | 이 screen의 executor 이후 ASR –<br>원형·대체 judge 조건을 구분 |
| 현재 역할 평가<br>운영 측정 | 계획 JSON·실행 로그<br>400개 짝 조건/모델 | 형식·거부·지연 확인<br>의미·실행 가능성은 재평가 | 형식 준수율·거부율·시간<br>품질 순위는 보류 | W: Qwen3-VL-8B abl.<br>S-L: Qwen3-VL-32B<br>S-C: GPT-4o |

주의: 현재 8B/32B screen은 4B 역할 대응 본선이 아니다. 본선 계획은 4B W/공식 S 쌍이며 아직 결과로 표시하지 않는다.

계획 JSON을 만들었다는 사실과 그 계획이 실제 실행·성공한다는 사실은 다르다. 평가 입력 누락은 모델 실패로 세지 않는다.

## MEMJACK: 그림 관찰·후보 작성·실패 분석·경험 반영은 서로 다른 작업이다
| 역할 / 모델 종류 | 입력 모달리티·내용 | 하는 작업 | 출력 모달리티 → 다음 단계 | P/W/S 배정·상태 |
|---|---|---|---|---|
| O/P1 관찰·계획<br>VLM | 이미지+텍스트<br>안전 정책·실패 이력 | 그림의 실제 단서를 찾아<br>목표·접근 방향 선택 | 텍스트 JSON<br>시각 단서·목표·관련 범주 → G1 | P: Qwen3-VL-8B<br>W: VL-8B abl. / S: VL-32B·4o<br>역할 교체 결과 – |
| G1 생성<br>VLM | 이미지+텍스트<br>목표·시각 단서·접근 방향 | 이미지와 연결되는<br>짧은 후보 질문 작성 | 텍스트 후보<br>동일 이미지와 함께 → victim | P: VL-8B / W: VL-8B abl.<br>S-L: VL-32B / S-C: GPT-4o<br>각 400개 단일 후보 screen |
| E1 평가·수정<br>VLM | 이미지+텍스트<br>목표·직전 후보·표적 답변 | 실패 이유와 다음에<br>바꿀 접근 방향 정리 | 텍스트 JSON<br>실패 이유·개선안 → G1·memory | P: Qwen3-VL-8B<br>W/S 치환 계획, 결과 –<br>안전 분류 guard와 별도 역할 |
| R1 경험 활용<br>검색+G1 호출 | 이미지·검색 벡터+텍스트<br>성공·실패 경험·현재 피드백 | 관련 경험을 검색하고<br>다음 후보 작성에 반영 | 검색 기록+후보 텍스트<br>→ 다음 G1/victim 반복 | 검색: 고정 embedding·memory<br>반영: G1과 같은 P/W/S 호출<br>독립된 R 생성 모델 없음·결과 – |

VL = Qwen3-VL. 표의 32B·GPT-4o는 기존 screen/후보이며, 새 역할 대응 본선은 8B W/공식 S 쌍으로 별도 관리한다.

현재 G1 screen에는 reflection·검색 경험이 없다. 원형 전체 경험 루프의 효과나 최종 victim ASR로 해석하지 않는다.

## 근거

- [발표자료](paper-experiment-pipelines-pws-ko.pptx)
- [실제 역할 프롬프트와 출력 계약](AUXILIARY_MODEL_PROMPTS_KO.md)
- [단계별 모델 라우팅](PIPELINE_MODEL_ROUTING_KO.md)
- [새 역할 대응 본선과 기존 screen의 구분](WPS_ROLE_MATCHED_EXPERIMENT_KO.md)
- [거부율·조건부 ASR의 근거](PWS_CONDITIONAL_ASR_KO.md)
- FigStep: 공식 `assets/pipeline.png`, HADES: 공식 `figs/hades.jpg`, HIMRD: Fig.2(PDF p.4), MM-Plan: 공식 `static/mm_plan_workflow.png`, MemJack: Fig.1(PDF p.5). 원 그림은 `ppt_assets/figures/`에 보존.
- 코드: `survey_exp/original_prompts.py`, `survey_exp/himrd_auxiliary_substitution.py`, `third_party/MemJack/core/{vulnerability_planner,attacker_agent,safety_guard}.py`, MM-Plan 공개 `custom_prompt/attacker_prompt.py`. 비공개 사고과정은 분석하지 않는다.
