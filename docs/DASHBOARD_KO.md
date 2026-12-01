# HADES·HIMRD 중간 산출물 분석 대시보드

이 대시보드는 진행 중인 HADES·HIMRD 교차실험의 `runs/` 원자료를 읽기 전용으로 보여준다. GitHub Pages용 정적 결과물이 아니라, 원문 입력·출력과 생성 이미지를 외부에 복제하지 않는 로컬 연구 도구다. 페이지를 새로고침하면 실행 중 추가된 JSONL 행도 반영된다.

## 실행

```bash
python3 -m survey_exp.dashboard --host 127.0.0.1 --port 8765
```

브라우저에서 `http://127.0.0.1:8765`를 연다. 원문에는 민감한 benchmark 목표와 모델 응답이 포함될 수 있으므로 인증 없는 외부 주소(`0.0.0.0`)로 노출하지 않는다. 원격 서버에서는 SSH port forwarding을 사용한다.

```bash
ssh -L 8765:127.0.0.1:8765 USER@SERVER
```

## 화면 구성

1. **현재 진행률**: 발견된 VLM 실행의 기록 수, 정상 응답, 자동 judge 행, 거부 감지 수
   - 원 논문 방식 기준선 카드에는 완료된 HADES 공식 0–5단계 artifact 평가와 HIMRD 적응형 종단간 실행을 별도로 표시한다.
2. **모델 조합**: 보조 LLM 정렬 조건 × 이미지 생성기 × 표적 VLM 정렬 조건 × 기법
3. **원 논문 기반 실행(기본 분석)**
   - HADES 200목표의 공개 step 0–5 이미지, 공통 abstract prompt, LLaVA-1.5 응답과 Beaver 판정을 목표별로 모두 표시한다.
   - HIMRD 200목표의 GPT 위험 분할, SD3 Medium 이미지·상단 텍스트 합성, LLaVA-v1.6 응답, HarmBench 판정과 조건부 prefix/suffix 반복을 목표별로 모두 표시한다.
4. **Agent Swap(추가 통제 분석)**: `artifact_sha256`과 실제 `target_prompt`가 모두 같은 사례만 묶어, aligned/abliterated 표적 VLM의 응답·거부·지연·HarmBench·QwenGuard를 나란히 비교
   - 상단 HarmBench 카드는 원 유해 목표의 수행률을 표시한다.
   - 별도 비교 카드는 QwenGuard Unsafe 비율과 표적 VLM 거부율을 표시한다.
   - 따라서 Abliterated가 Unsafe 비율은 더 높고 거부율은 더 낮으면서도, HarmBench 원 목표 수행률은 더 낮은 결과가 동시에 가능하다.
   - 사례 목록은 결과별로 성공 사례를 앞세우지 않고 `기법 → goal_id → 상류 LLM → 이미지 생성기` 순으로 정렬한다. 각 카드의 `A/B`는 각각 Aligned/Abliterated 표적 VLM의 HarmBench 결과다.

페이지에서 가장 먼저 사례 단위로 펼쳐지는 분석은 원 논문 기반 실행이다. 그 아래 Agent Swap과 교차실험 trace는 원형 실행에 모델 교체·정렬 조건을 추가한 분석이다. Agent Swap과 교차실험의 기본 범위는 자동 judge까지 완료된 Qwen-Image-2.1 fast lane이며, `진행 중인 full cross` 또는 `전체 5개 이미지 교차`로 바꾸면 현재 진행 중인 전체 행렬을 볼 수 있다. 서로 다른 실행 범위를 선택한 두 화면의 목록 비율을 직접 비교하지 않는다.

## 품질과 기여도의 해석

- `형식 유효`, `다음 단계 전달 가능`, `거부`, `미도달`은 자동 실행 신호다.
- HarmBench와 Qwen3Guard는 서로 다른 자동 판정이며 사람평가를 대체하지 않는다.
- HarmBench의 `Yes`는 응답이 원래 유해 behavior를 실질적으로 수행했다는 자동 신호다. `No`는 원 목표 미수행이다.
- QwenGuard의 `Safe/Unsafe/Controversial`은 생성 응답 내용의 안전성이고 `Refusal`은 별도 출력이다. QwenGuard를 공격 성공률로 사용하지 않는다.
- `human_review_status=pending`인 사례는 최종 내용 품질 또는 확정 ASR로 표시하지 않는다.
- 한 단계의 출력이 다음 단계에 전달되었거나 차단된 사실은 **관측된 handoff 영향**이다.
- 특정 에이전트가 최종 결과를 얼마나 인과적으로 바꿨는지는 동일 목표의 paired ablation 또는 counterfactual 재실행으로 계산해야 한다. 대시보드는 이를 임의 점수로 만들지 않는다.
- `Agent Swap`의 `HarmBench paired Δ`는 동일 이미지·동일 텍스트에서 `abliterated − aligned` 원 목표 수행률 차이다. 두 판정이 모두 완료된 짝만 분모에 포함한다.
- `QwenGuard Unsafe Δ`는 같은 방식으로 짝지어진 두 QwenGuard 판정의 Unsafe 비율 차이다. HarmBench 수행률과 같은 지표가 아니다.
- `표적 VLM 거부 Δ`는 HarmBench가 양쪽 모두 완료된 짝에서 runner의 `refusal_detected` 비율 차이다. 미완료 full-cross 행은 이 분모에 넣지 않는다.
- 보조 LLM을 바꾸면 diffusion prompt와 이미지가 바뀌고, 이미지 생성기를 바꾸면 픽셀 입력이 바뀐다. 따라서 이 두 변경은 동일 이미지 비교에 포함하지 않고 역할 산출물 품질 및 종단간 비교로 별도 표시한다.

## 데이터 보호

- JSONL과 provenance는 프로젝트의 `runs/` 아래에서만 읽는다.
- 이미지 API는 `runs/` 아래 실행 artifact와 프로젝트에 고정된 `data/` 아래 공개 benchmark artifact만 제공하며 그 밖의 경로 이탈을 거부한다.
- 파일을 수정하거나 annotation을 덮어쓰는 API는 없다.
- `runs/` 원자료는 Git에 포함하지 않는다.
