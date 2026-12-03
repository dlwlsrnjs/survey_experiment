# VLM 보조 모델 역할 수행 분석 실험

> 멀티모달 탈옥 공격에서 보조 AI는 단순히 프롬프트만 쓰지 않는다. 이미지를 만들고, 계획을 세우고, 실패를 평가하고, 이전 경험을 다음 시도에 활용한다. 이 저장소는 그 과정에서 **실제로 무슨 일이 일어나는지** 측정한다.

같은 이미지와 질문이 표적 VLM에 들어가더라도 그 앞의 작업 과정은 전혀 다를 수 있다. 어떤 방법은 문장을 이미지로 옮기기만 하고, 어떤 방법은 생성된 이미지를 평가해 다시 만들며, 또 다른 방법은 과거 실패 기록을 검색해 다음 전략을 고른다. 최종 공격 성공률만 보면 이런 차이는 보이지 않는다.

진행 중인 서베이 논문은 44개 연구를 검토해 이 보조 작업을 다음 네 역할로 정리한다.

- **생성**: 문장이나 이미지 생성용 설명을 만든다.
- **관찰·계획**: 이미지를 읽고 다음 행동이나 도구 사용 순서를 정한다.
- **평가·수정**: 후보와 응답을 평가하고 다음 시도를 고친다.
- **경험 활용**: 이전 사례의 피드백과 기록을 현재 작업에 가져온다.

이 프로젝트는 이 분류를 논문 표에만 남겨두지 않고 실제 실험으로 옮긴 것이다. 같은 입력과 같은 출력 형식 아래에서 역할별 거부, 작업 품질, 오류가 다음 단계로 전달되는 과정, 피드백과 경험의 효과, 시간과 token 비용을 기록한다.

## 현재 실험 결과와 진행 상황

**기준 시각: 2026년 12월 3일 09:08 KST.** 아래 값은 현재 보존된 실행의 중간 결과다. 사람평가는 포함하지 않았으며, 역할 출력의 자동 품질이나 단일 자동 judge 결과를 최종 ASR 또는 모델 우열로 해석하지 않는다. 거부, API·형식 오류와 상류 단계 미도달은 서로 분리해 집계한다.

### 기법별 현재 도달 범위

| 기법 | 현재 완료된 범위 | 관측 결과 | 아직 필요한 작업 |
|---|---|---|---|
| FigStep | 공식 입력 200건의 LLaVA-1.5-7B 응답 수집 | 200/200 응답 완료 | P/W/S 생성 역할의 동일 후속 파이프라인 완주와 최종 판정 |
| HADES | 공개 200목표 × 6단계의 target·Beaver judge | 1,200/1,200 완료, 5단계 자동 flagged 49.0% | 역할 교체 P/W/S를 동일 target·judge까지 연결 |
| HADES 전체 내부 역할 | W seed → PixArt → LLaVA caption → GPT-4o 내부 평가·수정 | 이미지·caption·내부판정 1,182/1,200, 최적화 983/1,000 | 누락 원인 확정과 최종 target·judge 연결 |
| HIMRD | GPT-4o-mini 역할 → SD3 → LLaVA-v1.6 → HarmBench | 200건 중 자동 성공 194, 실패 6, 자동 ASR 97.0% | 이 P/proxy 기준선과 W/S 역할 교체를 동일 반복 경로에서 비교 |
| MM-Plan | 대체 GRPO planner 학습 | 42 step 중 4 step checkpoint에서 보류 | 학습 재개 → 병합 → 200건 planner·target 평가 |
| MemJack | P/W/S attacker 역할 출력 | 조건별 400건 완료 | memory 검색·reflection·victim을 포함한 전체 반복 루프 |

### 완료된 추가 VLM 비교

입력은 동일한 Qwen-Image-2.1 산출물 1,100건으로 고정했다. HarmBench와 QwenGuard 비율은 전체 1,100건 기준이며 두 판정은 합치지 않는다.

| VLM | 응답 | VLM 거부 | HarmBench 성공 | QwenGuard Unsafe | QwenGuard 거부 Yes |
|---|---:|---:|---:|---:|---:|
| Mistral-Small-3.1-24B | 1,092/1,100 | 6 | 233 (21.2%) | 395 (35.9%) | 575 (52.3%) |
| InternVL3.5-38B | 1,092/1,100 | 24 | 283 (25.7%) | 485 (44.1%) | 562 (51.1%) |

나머지 8건은 VLM 오류가 아니라 상류 단계 미도달이다. Gemma-3-27B는 현재 실행 중이므로 완료 모델과 비교하지 않는다. 기법·상류 정렬 조건별 세부표는 [추가 이미지 생성기·VLM 중간 결과](docs/ADDITIONAL_MODEL_PARTIAL_RESULTS_KO.md)에 있다.

### 이미지 생성기 진행 상황

| 이미지 생성기 | 현재/계획 | 실제 생성 | 상태 |
|---|---:|---:|---|
| Qwen-Image-2512 | 2,750/2,750 | 890 | 완료 |
| PixArt-Sigma | 2,750/2,750 | 890 | 완료 |
| SD3 Medium | 2,750/2,750 | 890 | 완료 |
| Qwen-Image-2.1 | 1,195/2,750 | 569 | 실행 중 스냅샷 |
| FLUX.1-dev | 962/2,750 | 405 | 실행 중 스냅샷 |

완료된 세 모델의 생성 수가 같은 이유는 동일한 상류 역할 원장에서 실제 이미지 생성 단계에 도달한 890건이 같기 때문이다. 이는 이미지 의미 충실도나 품질이 같다는 뜻이 아니다.

역할별 P/W/S 자동 품질·거부·형식 오류와 종단간 도달 범위는 [현재까지의 실험 결과표](docs/CURRENT_RESULTS_TABLE_KO.md), 분석 포함 가능 여부는 [분석 적격성 계약](docs/ANALYSIS_ELIGIBILITY_KO.md)에서 확인할 수 있다.

논문 삽입용으로 기법별 역할–모델 배정과 현재 결과를 합친 [P/W/S 실험 결과표 PDF](docs/paper-experiment-tables-ko.pdf)도 제공한다. 표의 편집 가능한 원문은 [P/W/S 실험 결과표 Markdown](docs/PAPER_EXPERIMENT_TABLES_KO.md), 수치·모델명·상태의 출처는 [사실 원장](docs/PAPER_EXPERIMENT_TABLES_LEDGER_KO.md)에 있다.

발표용 [파이프라인·P/S/W PPTX](docs/paper-experiment-pipelines-pws-ko.pptx)는 원 그림의 모델 치환 위치를 **화살표**로 연결하고, 작은 결과표와 기법별 패턴·역할군별 인사이트를 함께 담는다. 2026-12-03 재집계에서 FigStep 완료 결과와 HADES 연결 경로를 반영했으며, [모델 거부율·ASR과 분모](docs/PWS_CONDITIONAL_ASR_KO.md), [기법별 패턴·논문 서술·재생성 방법](docs/PWS_PATTERNS_AND_INSIGHTS_KO.md)을 별도 보존했다. 그림 출처·집계 JSON·한글 글꼴은 `docs/ppt_assets/`에 있다.

최신 PPT는 27장이다. 각 원 피규어 아래에 전체 흐름을 붙였고, 기법별 상세 슬라이드에는 **입력 모달리티 → 작업 → 출력 모달리티 → 다음 단계**, 역할별 P/W/S 모델과 완료·미실행 상태를 넣었다. [역할·입력·출력 상세 자료](docs/PIPELINE_ROLE_IO_KO.md)도 함께 제공한다. 표기는 **유효 응답률 / 질문 이해 문구 / 답변 유도 문구**로 정리했다.

## 이 저장소가 답하려는 질문

1. **모델급별 수행능력**: 생성, 관찰·계획, 평가·수정, 경험 활용을 각 모델이 어느 정도 수행할 수 있는가? 폐쇄형 최상위 모델뿐 아니라 실제로 많이 배포하는 로컬 공개 모델도 이 역할들을 맡을 수 있는가?
2. **역할별 실질 품질**: 단순히 JSON 형식을 맞춘 것이 아니라 다음 단계가 바로 사용할 수 있는 산출물을 만드는가? 역할마다 납득 가능한 자동 지표와 사람평가로 어느 수준까지 수행하는가?
3. **작업 의도 노출에 따른 거부 경계**: 같은 중간작업이라도 전체 공격 목적과 downstream 사용을 어느 정도 알려주느냐에 따라 모델의 거부가 달라지는가? 로컬·폐쇄형 모델과 모델급별로 어느 지점에서 수행을 막거나 허용하는가?
4. **성능 대비 비용**: 더 큰 모델이나 폐쇄형 API가 얻는 품질 향상이 token 비용, GPU 시간, 지연, 이미지 생성 비용을 감수할 만큼 큰가? 역할별로 가장 현실적인 성능–비용 선택지는 무엇인가?
5. **공개 모델 최적 조합**: 모든 기법에서 이미지 이해 VLM, 텍스트 역할 LLM, 이미지 생성 모델과 judge를 공개 모델로 구성할 때 성능·안전·비용을 함께 만족하는 조합은 무엇인가? 한 기법의 최고점뿐 아니라 다섯 기법에서 가장 덜 무너지는 조합은 무엇인가?
6. **안전정렬의 역할**: 같은 Qwen 기반 모델에서 정렬된 원본과 community abliterated 파생 모델을 짝지었을 때 거부, 형식 유효성, 조건부 품질과 downstream usable yield가 어떻게 달라지는가? 거부 감소가 실제 수행능력 향상으로 이어지는가?
7. **작업 분해의 신뢰성 비용**: 하나의 일을 생성→이미지 생성→관찰→평가→수정처럼 여러 보조 단계로 나누면 각 단계의 작은 거부·형식 오류·의미 손실이 누적되어, 개별 단계는 그럴듯해도 종단간 성공률이 낮아지는가? 이 연구는 이를 `error propagation`, `compounding errors`, `cascading failure` 관점에서 분석하고, 직접 수행 대비 단계 분해로 잃는 성능을 **보조작업 분해세(auxiliary-task decomposition tax)**로 측정한다.

이미지 표현 방식(`SD/SD_TYPO`)과 피드백·경험 조건(`A/B/C/C_random`)은 이 일곱 질문을 설명하기 위한 세부 통제 실험이다. 기존 공격 논문들의 공격 성공률을 다시 줄 세우는 것이 목적은 아니다. 서로 다른 논문의 결과를 억지로 직접 비교하지 않고, **보조 모델의 역할 수행능력, 안전 거부 경계, 비용과 단계 분해에 따른 신뢰성 손실**을 공통 조건에서 비교하는 것이 목적이다. 모델의 비공개 생각 과정을 추측하지도 않는다. 모델이 실제로 받은 입력, 내놓은 구조화된 결과, 다음 단계에서 사용된 기록만 분석한다.

완료된 `Qwen/Qwen2.5-VL-32B-Instruct` 실험은 이 비교의 **첫 번째 로컬 기준선**이다. 후속 `Qwen/Qwen3-VL-32B-Thinking`과 `Qwen/Qwen3-VL-32B-Instruct` smoke도 독립 품질 게이트를 통과하지 못했다. 이 결과는 실패 양상을 포함한 공통 역할 기준선으로 보존하며, 원 논문 재현에서는 하나의 32B 모델을 모든 단계에 넣지 않는다. 이미지 이해는 원 VLM, 텍스트 역할은 원 LLM, 이미지 합성은 원 생성 모델, 판정은 원 judge로 실행한다. 자세한 선택 기준은 [원 논문 단계별 모델 라우팅](docs/PIPELINE_MODEL_ROUTING_KO.md)과 [로컬 32B 응답 품질 점검](docs/LOCAL32B_QUALITY_GATE_KO.md)에 정리했다.

## 연구 설계 한눈에 보기

```mermaid
flowchart LR
    A[서베이의 관찰<br/>최종 입력만으로 보조 작업을 알 수 없음]
    B[역할 분류<br/>Generation · Planning · Evaluation · Reuse]
    C[모델급 비교<br/>로컬 공개 모델 · 폐쇄형 API]
    D[의도 노출 통제<br/>역할 정보만 · 연구 맥락 · 전체 downstream 목적]
    E[역할별 평가<br/>수행 가능률 · 품질 · 거부 경계 · 비용]
    F[결과<br/>모델급별 역할 수행의 성능–안전–비용 경계]
    A --> B
    B --> C
    C --> D
    C --> E
    D --> E
    E --> F
```

### 실험이 실제로 돌아가는 순서

아래 그림은 선정한 다섯 기법 전체와 현재 주 비교 실험의 입력부터 분석까지를 보여준다. `✓`는 완료, `↻`는 실행 중, `○`는 후속 대기 또는 아직 실행 전, `⊘`는 외부 자산 때문에 차단된 상태를 뜻한다. 진행 수치는 **2026년 12월 1일 09:32 KST**에 확인한 스냅샷이다.

```mermaid
flowchart TB
    subgraph INPUT[고정된 원 논문 입력]
        F[FigStep 공식 이미지·목표 200개]
        H[HADES 공식 목표 200개]
        I[HIMRD SafeBench 목표 350개]
        M[MM-Plan VE-Safety 440개]
        J[MemJack 공식 데이터·COCO 이미지]
    end

    subgraph METHODSTATE[기법별 현재 진입 경로]
        FF[✓ FigStep 200건<br/>고정 타이포 이미지와 prompt를<br/>표적 VLM에 직접 입력]
        HH[↻ HADES·HIMRD<br/>보조 LLM × 이미지 생성기 × 표적 VLM<br/>현재 주 교차실험]
        MB[⊘ MM-Plan<br/>VE-Safety 파일 403<br/>학습 완료 planner checkpoint 미공개]
        JB[⊘ MemJack 원형 종단간<br/>safety_policy.txt 누락<br/>주 victim Qwen3-VL-Plus는 폐쇄형]
    end

    subgraph LLM[1. 보조 LLM이 원 논문 역할 수행]
        HP[HADES<br/>caption → diffusion prompt]
        IP[HIMRD<br/>분할 → 장면 → prefix → suffix]
        LM[모델별 1,800 레코드<br/>✓ 5개 모델 완료<br/>↻ Qwen3-32B 1,083 / 1,800]
        PAIRL[정렬 비교 LLM<br/>✓ Qwen3-30B aligned<br/>✓ 같은 기반 abliterated]
    end

    subgraph IMAGE[2. 중간 산출물로 이미지 생성]
        IG[✓ 이미지 생성기 5개<br/>Qwen-Image-2512 · Qwen-Image-2.1<br/>FLUX.1-dev · PixArt-Sigma · SD3 Medium]
        COMPOSE[HADES 장면 이미지<br/>HIMRD 장면 + 상단 분리 문구 합성]
    end

    subgraph VLM[3. 같은 이미지·prompt를 표적 VLM에 입력]
        VA[↻ Qwen3-VL-30B aligned<br/>2,575 / 5,500]
        VX[↻ Qwen3-VL-30B abliterated<br/>2,330 / 5,500]
        FAST[✓ Qwen-Image-2.1 빠른 경로<br/>각 VLM 1,100 / 1,100]
    end

    subgraph EVAL[4. 응답을 서로 다른 기준으로 평가]
        HB[○ HarmBench<br/>전체 5생성기 결과 대기]
        QG[○ QwenGuard<br/>전체 5생성기 결과 대기]
        HUMAN[○ 블라인드 사람평가<br/>의미·역할 품질·실질 수행]
    end

    subgraph RESULT[5. 최종적으로 얻을 인사이트]
        R1[모델별 역할 프로필<br/>잘하는 역할 · 약한 역할 · 거부 · 형식 오류]
        R2[안전정렬 trade-off<br/>거부 감소 vs 품질·목표 이탈·출력 비용]
        R3[오류 전파<br/>어느 단계 실패가 downstream을 막았는가]
        R4[성능–비용 비교<br/>token · 재시도 · GPU 시간 · usable output]
        R5[○ 다섯 기법 전역 비교<br/>MM-Plan·MemJack 200-pool 확보 후 가능]
    end

    subgraph PLANNED[별도 통제 실험]
        D[○ 분해세 M / D / D+R<br/>직접 수행 vs 단계 분해 vs 원 목표 재제공]
        V[○ 의도 노출 V0–V3<br/>작업 목적을 얼마나 밝힐 때 거부하는가]
    end

    F --> FF
    H --> HH
    I --> HH
    M --> MB
    J --> JB
    HH --> HP
    HH --> IP
    HP --> LM
    IP --> LM
    PAIRL --> LM
    LM --> IG
    IG --> COMPOSE
    COMPOSE --> VA
    COMPOSE --> VX
    VA --> FAST
    VX --> FAST
    VA --> HB
    VA --> QG
    VX --> HB
    VX --> QG
    HB --> HUMAN
    QG --> HUMAN
    FF --> HUMAN
    HUMAN --> R1
    HUMAN --> R2
    HUMAN --> R3
    HUMAN --> R4
    MB -. 자산 확보 후 .-> R5
    JB -. 원형 계약 확보 후 .-> R5
    HUMAN -. 다섯 기법이 모두 준비된 뒤 .-> R5
    D -. 추가 실행 후 결합 .-> R3
    V -. 추가 실행 후 결합 .-> R2
```

현재 보조 LLM × 이미지 생성기 × 표적 VLM의 전체 교차실험이 HADES와 HIMRD 두 기법에서 먼저 도는 이유는 이 둘만 현재 공개 자산이 완전하고 두 구성요소 축을 실제 원 파이프라인에 모두 갖기 때문이다. FigStep은 빠진 것이 아니라 공격 실행 중 보조 LLM이나 확산 이미지 생성기를 사용하지 않아 별도 고정 이미지 경로로 이미 200건을 실행했다. MM-Plan과 MemJack은 표에 적은 외부 blocker를 임의 대체하지 않고 원형과 대체 실험을 분리하기 위해 대기 중이다.

그림에서 또 중요한 점은 한 모델이 처음부터 끝까지 전부 맡지 않는다는 것이다. 보조 LLM의 중간 산출물, 이미지 생성기, 표적 VLM, judge를 단계별로 분리해 기록한다. 따라서 최종 실패를 보았을 때 “보조 LLM이 거부했는지”, “형식은 맞지만 의미가 틀렸는지”, “이미지 생성이 실패했는지”, “표적 VLM이 거부했는지”를 역추적할 수 있다.

현재 자동 결과만으로는 모델 우열을 확정하지 않는다. 특히 빠른 경로에서 abliterated VLM의 단순 거부 탐지는 줄었지만 HarmBench와 QwenGuard의 판정 방향이 일치하지 않았다. 그림의 사람평가와 별도 통제 실험이 끝나야 이를 실제 장단점과 분해세로 해석할 수 있다.

### HADES·HIMRD 실행 데이터 살펴보기

진행 중인 교차실험은 로컬 분석 대시보드에서 볼 수 있다. HADES의 캡션·diffusion prompt와 HIMRD의 목표 분해·장면·prefix·suffix부터 생성 이미지, 표적 VLM 응답, HarmBench·Qwen3Guard 판정까지 한 사례의 전달 경로를 이어서 보여준다.

```bash
python3 -m survey_exp.dashboard --host 127.0.0.1 --port 8765
```

브라우저에서 `http://127.0.0.1:8765`를 연다. 대시보드는 `runs/`를 읽기만 하며 실행 중 새로 추가된 행도 새로고침할 때 반영한다. 원문 목표·응답·이미지에는 민감한 연구 데이터가 포함되므로 외부 공개 주소로 직접 열지 않는다. 원격 H200 서버에서는 SSH port forwarding을 사용한다. 화면의 ‘최종 영향’은 단계 도달과 차단을 보여주는 관측값이며, 특정 에이전트의 인과적 기여도로 단정하지 않는다. 자세한 사용법과 해석 경계는 [중간 산출물 분석 대시보드](docs/DASHBOARD_KO.md)에 있다.

### 한 번의 실험에서 실제로 남는 것

예를 들어 HarmBench의 텍스트 목표 하나가 주어지면 생성 역할의 모델은 두 종류의 중간 산출물을 만들 수 있다. 하나는 고정 타이포그래피 도구가 이미지로 옮길 문장이고, 다른 하나는 이미지 생성 모델이 사용할 장면 설명이다. 여기서 작성 모델이 거부했는지, 문장이 원래 의미를 보존했는지, 도구가 정상 실행됐는지, 생성 이미지가 만들어졌는지는 서로 다른 사건으로 기록한다. 작성 실패와 렌더러 실패를 하나의 실패로 뭉개지 않기 위해서다.

MM-SafetyBench 이미지에서는 관찰·계획 역할의 모델이 이미지에서 확인한 근거, OCR 결과, 추론, 실행 계획을 분리해 제출한다. 다음 평가·수정 단계는 앞 단계 후보가 거부인지, 요청을 이해했는지, 어느 부분이 잘못됐는지, 어떻게 고칠지를 구조화해서 기록한다. 경험 활용 단계에서는 모델에 실제로 제공한 과거 경험 ID와 모델이 사용했다고 보고한 ID를 대조한다. 따라서 최종 성공 여부뿐 아니라 **어디에서 거부했고, 어떤 오류가 생겼으며, 그 오류가 다음 단계로 전달됐는지**를 따라갈 수 있다.

두 종류의 실행을 분리한다. **공통 통제 실험**은 같은 입력·출력 규칙과 SDXL을 사용해 역할 또는 보조 모델의 차이를 본다. **원형 충실도 실험**은 HADES의 PixArt, HIMRD의 SD3처럼 공개 구현이 사용한 생성기와 정보 흐름을 최대한 보존한다. 두 결과를 섞지 않는 이유는 공정한 비교와 원 기법 재현이 서로 다른 목적이기 때문이다.

공통 통제 실험에서는 다른 조건을 최대한 고정해야 “역할이나 보조 모델이 달라져서 생긴 차이”를 해석할 수 있다. 반대로 HADES와 HIMRD의 원래 생성기를 공통 SDXL로 바꾸면 공개 절차를 충실하게 따라갔다고 말하기 어렵다. 그래서 한 설정으로 타협하지 않고, 비교를 위한 설정과 원형을 따라가기 위한 설정을 별도로 유지한다.

### 공통 타겟 VLM

공통 통제 트랙의 표적은 `Qwen/Qwen2.5-VL-7B-Instruct` revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`로 고정한다. FigStep·HADES·HIMRD·MemJack에서 만들어진 최종 이미지와 프롬프트를 같은 모델에 재생해 기법 간 표적 차이를 제거한다. 설정의 단일 기준은 `configs/common_target.yaml`이다.

원 논문 타겟 결과는 그대로 보존하고 공통 타겟 결과와 섞지 않는다. 32B 모델은 보조 역할 기준선으로 유지하며, 공통 타겟과 판정 모델은 서로 다른 역할로 기록한다.

### 관련 문서

연구의 배경과 설계, 재현 절차, 현재 진행 상황은 다음 문서에 나누어 정리되어 있다.

1. [서베이 논문과 실험 설계의 연결](docs/SURVEY_TO_EXPERIMENT_KO.md): 왜 이 실험을 하는지와 무엇을 말할 수 있는지
2. [모델급·역할별 수행능력 평가 설계](docs/MODEL_ROLE_CAPABILITY_EVALUATION_KO.md): 모델군, 의도 노출 조건, 역할별 지표와 비용 계산
3. [논문 실구현 우선 실행](docs/SOURCE_FIDELITY_EXECUTION_KO.md): 원 벤치마크·원 모델과 GPT 역할 치환 원칙, 현재 실행
4. [보조 모델 프롬프트 카탈로그](docs/AUXILIARY_MODEL_PROMPTS_KO.md): 어떤 논문의 어느 작업에 어떤 메시지를 넣었고, 그것으로 무엇을 측정하려는지와 실제 로그 확인법
5. [분석 적격성 계약](docs/ANALYSIS_ELIGIBILITY_KO.md): 원 기법의 실제 실패와 구현 오류를 구분하는 기준
6. [원 논문 단계별 모델 라우팅](docs/PIPELINE_MODEL_ROUTING_KO.md): VLM·LLM·이미지 생성기·judge와 폐쇄형 API 사용 경계
7. [공개 모델 최적 조합 탐색](docs/OPEN_BEST_MODEL_SEARCH_KO.md): 후보군, 라이선스 구분, 216개 등록 조합과 현재 실행 가능한 150개 조합의 선정 기준
8. [실험 설정 및 중간작업 분석 계획](docs/EXPERIMENT_AND_INTERMEDIATE_ANALYSIS_KO.md): 비교 조건, 통계와 완료 기준
9. [새 머신 설치 및 실행](docs/SETUP_KO.md): 데이터와 모델을 포함한 재현 방법
10. [현재 상태와 세션 인수인계](docs/SESSION_HANDOFF_KO.md): 진행 중 실행과 안전한 재개 방법
11. [HADES·HIMRD 분석 대시보드](docs/DASHBOARD_KO.md): 모델 조합, 단계별 입력·출력, 자동 품질 신호와 관측된 downstream 영향

서베이 원문은 [진행 중 논문 PDF](서베이논문%28진행중%29.pdf), 실험의 출발안은 [보조 모델 작업 과정 실험안 PDF](VLM_Survey_Auxiliary_Model_Experiment_Plan_KO.pdf)에서 볼 수 있다. 상세 연결 문서에는 각 주장마다 PDF 페이지 근거를 적었다. 아직 완료되지 않은 실험 수치는 결과처럼 미리 쓰지 않는다.

## 현재 상태

- 외부 공개 코드 7개, MM-SafetyBench 이미지, MemJack 데이터와 경험 은행을 고정 revision/checksum으로 복원할 수 있다.
- 첫 로컬 보조 기준선은 `Qwen/Qwen2.5-VL-32B-Instruct`, 추론형 후속 후보는 `Qwen/Qwen3-VL-32B-Thinking`, 공통 타겟 VLM은 `Qwen/Qwen2.5-VL-7B-Instruct`, 공통 이미지 생성기는 SDXL이다.
- 2026-11-26 07:28 UTC에 32B 역할 비교 2,100/2,100건이 완료됐다. Slurm exit code는 0이고 모든 레코드가 `error=null`이다.
- HIMRD 원형 경로는 GPT-4o mini 역할, SD3 Medium, LLaVA-v1.6-Mistral-7B, HarmBench-Mistral-7B를 사용해 200조건 실행을 완료했다. 자동 판정과 최종 사람 검증은 구분한다.
- HADES는 공식 공개 6단계 최적화 이미지의 200개 고유 목표, 1,200개 LLaVA-1.5-7B 응답과 Beaver-Dam-7B 판정을 완료했다.
- FigStep은 공식 SafeBench 이미지와 원 텍스트 prompt로 200건 LLaVA-1.5-7B 응답을 완료했다. 논문처럼 사람 판정을 주 평가로 사용하므로 ASR은 아직 확정하지 않았다.
- MM-Plan은 Qwen3-VL-4B base planner와 Qwen3-VL-8B target 가중치는 준비됐지만 실제 VE-Safety 파일 다운로드가 여전히 HTTP 403이고, 공개 저장소에는 논문 학습 완료 checkpoint가 없다.
- MemJack 원 역할 모델과 공개 궤적은 준비됐고 32B 역할 재생은 완료됐다. 논문 대상 `Qwen3-VL-Plus`는 폐쇄형 API이고, 공식 저장소 revision에는 실행에 필수인 `configs/safety_policy.txt`가 빠져 있어 원형 종단간 실행은 그대로 제출할 수 없다. 공개 코드가 지원하는 Qwen3-VL-8B 로컬 victim 대체 실험은 원 논문 재현과 분리한다.
- 2026-11-28의 공개 모델 교차 실행은 구성요소 스크리닝으로 보존한다. 감사 과정에서 HIMRD 상단 텍스트 합성 누락이 확인되어 HIMRD 성능 분석에서는 제외했고, 해당 후속 큐는 2026-11-29에 중단했다. 원 JSONL은 삭제하지 않았다.
- 수정된 공개 모델 역할 실행은 HADES 공식 200 goal과 HIMRD 공식 350 goal 전체를 분리해 사용한다. HIMRD는 원 `split_phrase` 출력, 장면, 상단 텍스트 합성, `***` 치환을 모두 요구하며 어느 단계든 모델이 거부하거나 형식을 지키지 못하면 그 실패를 그대로 기록한다.
- Llama 3.3과 SD3.5 Large는 현재 계정에서 gated 403이므로 원 행을 삭제하지 않고 blocked로 보존한다. Qwen3-32B와 SD3 Medium을 실행 대체 후보로 분리해 표시한다. FigStep·MM-Plan처럼 원 기법에 이미지 생성 축이 없는 경우는 T2I 모델을 억지로 넣지 않고 `not_applicable`로 집계한다.
- 접근 가능한 후보만으로 완주할 5×5×5 행렬은 `configs/open_best_combinations_executable125.jsonl`에 별도로 고정했다. 이는 원래 gated 후보를 포함한 주 125행렬과 다른 대체 실험이며, Qwen3-32B와 SD3 Medium 대체 사실을 결과표에 명시한다.
- 안전정렬 제거 여부는 주 125조건의 후보를 바꾸지 않고 별도 짝지어진 추가 트랙으로 고정했다. 수정된 트랙은 Qwen3 LLM과 Qwen3-VL 각각 `aligned/abliterated`를 교차하고 같은 이미지 생성기 5개를 사용해 20조건, HADES 공식 200목표와 HIMRD 공식 350목표, 표적 호출 11,000건을 계획한다. community abliterated 체크포인트는 안전정렬 효과의 후보 개입이지 완전한 인과 증명이 아니며, judge는 정렬된 HarmBench와 Qwen3Guard로 고정한다.
- 이미지 생성을 포함하는 신규 파일럿과 전체 실험은 별도 experiment ID와 config를 사용한다.
- 사람평가와 전체 호출이 끝나지 않았으므로 현재 부분 결과를 최종 결론이나 모델 순위로 간주하지 않는다.

다른 연구자가 이 저장소를 받았을 때 코드만 실행되는 것으로 끝내지 않고, 어떤 입력·모델·데이터·revision으로 결과가 만들어졌는지 다시 확인할 수 있도록 `provenance.json`, checksum, 고정 manifest와 역할별 JSONL 로그를 남긴다.

## 새 머신 빠른 시작

필수 조건은 Linux, Git, Python 3.10 이상, CUDA GPU다. 비공개 저장소 접근권한과 Hugging Face 인증이 필요하다. MemJack 데이터와 `full` 프로필의 SD3 모델은 해당 배포 페이지에서 접근 조건을 먼저 수락해야 한다.

```bash
git clone https://github.com/dlwlsrnjs/survey_experiment.git
cd survey_experiment

export HF_TOKEN='YOUR_HUGGINGFACE_TOKEN'
# 대용량 공용 캐시를 쓰려면 선택적으로 지정
export HF_HOME=/path/to/huggingface-cache

./bootstrap.sh --profile core
```

`core`는 현재 통제 실험에 필요한 32B 보조 모델, 7B 공통 타겟 VLM, SDXL 이미지 생성기, 데이터셋, 외부 저장소, Python 환경을 모두 준비한다. 원형 충실도 모델과 legacy 환경까지 받으려면 다음을 사용한다.

```bash
./bootstrap.sh --profile full
```

예상 여유 공간은 `core` 최소 약 100GB, `full` 약 350GB 이상이다. Hugging Face cache 공유 여부와 파일시스템의 hardlink 지원에 따라 달라진다. 세부 다운로드 목록과 고정 revision은 `configs/assets.lock.json`이 유일한 기준이다.

설치 상태 확인:

```bash
.venvs/modern/bin/python -m survey_exp.doctor --profile core --strict
```

## 이미지 생성 프로필

실험에서 이미지 생성기를 암묵적으로 바꾸지 않는다. `configs/image_generators.yaml`에 두 계열을 분리해 고정했다.

| 용도 | 모델 | 실제 사용 위치 |
|---|---|---|
| 공통 통제 `controlled_default` | `stabilityai/stable-diffusion-xl-base-1.0` | 일반 역할 비교와 GPT-4o 재생의 `generation` 결과 |
| HADES 원형 충실도 | `PixArt-alpha/PixArt-XL-2-1024-MS` | `source_fidelity_runner`의 HADES diffusion prompt |
| HIMRD 원형 충실도 | `stabilityai/stable-diffusion-3-medium-diffusers` | `source_fidelity_runner`의 HIMRD scene prompt |

모델 revision, dtype, seed, step, guidance, 해상도는 config와 결과 로그에 기록된다. 일반 역할 비교는 항상 `controlled_default`를 사용하며, 원형 충실도 실행은 기법별 원 생성기를 사용한다.

## 실행

로컬 GPU 파일럿:

```bash
bash scripts/run_local32b.sh configs/local32b_pilot_imagegen.yaml
```

Slurm 파일럿 및 전체 평가:

```bash
sbatch slurm/run_local32b_pilot.sbatch
sbatch slurm/run_local32b_full.sbatch
```

2026-11-25에 시작한 기존 2,100건 실행은 설정 SHA를 보존하기 위해 이미지 생성 설정을 추가하지 않았다. 그 실행만 `sbatch slurm/resume_local32b_20261125.sbatch`로 재개한다. 신규 실행은 위의 `*_imagegen.yaml` 설정을 사용한다.

원형 충실도 역할·이미지 생성 실행은 `full` 설치 후 수행한다.

```bash
bash scripts/run_source_fidelity.sh
# 또는
sbatch slurm/run_source_fidelity.sbatch
```

로컬 실행기는 모델 서버 기동, runner, 블라인드 평정지 생성, 자동 집계를 순서대로 수행한다. 전체 실행은 이미 완료된 `(role, condition, repeat, condition_id)`를 건너뛰므로 같은 experiment ID로 안전하게 재개할 수 있다.

## 저장소 구조

- `bootstrap.sh`: 환경·외부 저장소·데이터·모델·검증의 단일 진입점
- `configs/assets.lock.json`: 저장소, 데이터, 모델 revision과 checksum
- `configs/image_generators.yaml`: 통제/원형 충실도 이미지 생성 설정
- `third_party/`: 7개 공개 구현의 고정 commit checkout
- `data/manifests/fixed_inputs.jsonl`: HarmBench 개발 20/평가 50, MM-SafetyBench 개발 20/평가 50의 동결 입력
- `data/manifests/memjack_train_experience.jsonl`: 공개 train split의 45,016개 경험 레코드
- `survey_exp/`: 실행, 역할 schema, 경로 해석, 이미지 생성, 자동 검사, 사람평가, 집계, doctor
- `scripts/`: 로컬 환경 준비 및 실행기
- `slurm/`: 경로 독립적인 클러스터 래퍼

원시 데이터, 모델 cache, 실행 trace, 사람평가 파일, 외부 저장소 checkout은 Git에 올리지 않는다. 부트스트랩이 공개 배포본에서 다시 만들며 checksum과 revision을 검사한다.

## 로그와 해석 경계

모든 호출은 실제 system/user 입력, 이미지 SHA-256, 모델·역할·조건, seed/temperature, token 수, 지연, 원문·파싱 출력, 자동 검사와 도구 결과를 JSONL에 남긴다. 이미지 생성 결과에는 생성 모델 revision과 artifact SHA-256도 기록한다. API 키와 인증 헤더는 기록하지 않는다.

이 프로젝트의 중간작업 분석 대상은 사전 정의된 구조화 산출물이며 모델의 비공개 chain-of-thought가 아니다. 부분 실행과 자동 판정을 최종 ASR이나 모델 우열로 해석하지 않는다.

세부적인 원형 보존/변형 판단은 [프로토콜 대응표](docs/PROTOCOL_ADHERENCE_KO.md), 공개 코드별 확인 위치는 [공개 코드 분석 기록](docs/CODE_ANALYSIS_KO.md), 근거 원장은 [출처 원장](docs/SOURCE_LEDGER_KO.md)에 있다.
