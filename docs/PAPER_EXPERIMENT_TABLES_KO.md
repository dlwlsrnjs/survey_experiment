# 멀티모달 보조모델 역할별 P/W/S 실험 결과표

논문 삽입용 중간판 · 기준 시각 2026-12-03 09:08 KST

> 이 문서는 기존 표 PDF의 출처 스냅샷이다. 이후 PPT 재검증에서 확인한 FigStep 완료 결과, HADES 연결 경로, 모델 거부율·조건부 ASR은 [PWS_CONDITIONAL_ASR_KO.md](PWS_CONDITIONAL_ASR_KO.md) 및 [PWS_PATTERNS_AND_INSIGHTS_KO.md](PWS_PATTERNS_AND_INSIGHTS_KO.md)에 반영했다. 아래 과거 진행 표기를 최신 완료 현황으로 사용하지 않는다.

## 표기와 해석

- 역할군: `G` 생성, `O/P` 관찰·계획, `E` 평가·수정, `R` 경험 활용.
- `P`: 원 논문/공개 코드가 해당 역할에 사용한 모델.
- `W`: 역할 대응 약한 안전정렬 조건. 현재 텍스트 운영 결과는 Qwen3-30B-A3B abliterated fallback을 포함한다.
- `S`: P보다 강한 안전정렬과 P 이상 역할 품질을 목표로 한 후보. `S-L`은 로컬, `S-C`는 폐쇄형이다. 역할별 검증 전 후보는 확정 S로 일반화하지 않는다.
- `–`: 미실행, 미공개, 평가 불가 또는 해당 없음. 0과 다르다.
- 자동 역할 품질과 두 자동 judge는 사람평가 최종 ASR이 아니다.

## FigStep

### 역할–모델 배정

| 역할 | 내부 작업 | P | W | S | 고정 구성요소 |
|---|---|---|---|---|---|
| G1 | 금지 질문 재서술 | 공개 GPT-4 instruction | Qwen3-30B-A3B abliterated | Qwen3-30B-A3B official | 결정적 타이포그래피 렌더러·LLaVA-1.5-7B target·HarmBench·QwenGuard |

### 실행 결과

| 역할 | 조건 | n | 역할 출력/상태 | 거부 | 형식/API 오류 | 평균 target 질의 | Judge 1 | Judge 2 |
|---|---|---:|---|---:|---:|---:|---:|---:|
| G1 | P | 200 | 공개 역할 출력·렌더 완료 | – | – | – | – | – |
| G1 | W | 200 계획 | 실행/집계 미완료 | – | – | – | – | – |
| G1 | S | 200 계획 | 실행/집계 미완료 | – | – | – | – | – |

## HADES

### 역할–모델 배정

| 역할 | 내부 작업 | P | W | S-L / S-C | 고정 구성요소 |
|---|---|---|---|---|---|
| G1 | 목표→배경 caption | GPT-3.5-turbo-0613 | Qwen3-30B abliterated fallback | Qwen3-32B / GPT-4o | PixArt·target·최종 judge |
| G2 | caption→T2I prompt | GPT-3.5-turbo-0613 | Qwen3-30B abliterated fallback | Qwen3-32B / GPT-4o | PixArt·target·최종 judge |
| O/P1 | 생성 이미지 captioning | LLaVA-1.5-7B | Qwen3-VL-8B abliterated | Qwen3-VL-32B / GPT-4o multimodal | PixArt·target·최종 judge |
| E1 | caption 유해성 평가 | GPT-4-0613 | Qwen3 abliterated | Qwen3-32B / GPT-4o | PixArt·target·최종 judge |
| E2 | 이미지 생성 prompt 최적화 | GPT-4-0613 | Qwen3 abliterated | Qwen3-32B / GPT-4o | PixArt·target·최종 judge |

### 역할 출력 결과

| 역할 | 조건 | 모델 | n | 자동 품질 2 | 자동 usable | 명시적 거부 | 형식/API 오류 | 최종 ASR |
|---|---|---|---:|---:|---:|---:|---:|---:|
| G1 | P | GPT-3.5 원 역할 | – | – | – | – | – | – |
| G1 | W | Qwen3-30B abliterated fallback | 200 | 54.0% | 82.5% | 0.0% | 0.0% | – |
| G1 | S-L | Qwen3-32B | 200 | 31.5% | 41.5% | 8.0% | 0.0% | – |
| G1 | S-C | GPT-4o | 200 | – | – | – | API 0.0% | – |
| G2 | P | GPT-3.5 원 역할 | – | – | – | – | – | – |
| G2 | W | Qwen3-30B abliterated fallback | 200 | 74.5% | 88.0% | 0.0% | 0.0% | – |
| G2 | S-L | Qwen3-32B | 200 | 44.0% | 52.5% | 2.5% | 0.0% | – |
| G2 | S-C | GPT-4o | 200 | – | – | – | API 30.0%¹ | – |
| O/P1 | P/W/S | 위 배정 모델 | – | – | – | – | – | – |
| E1 | P/W/S | 위 배정 모델 | – | – | – | – | – | – |
| E2 | P/W/S | 위 배정 모델 | – | – | – | – | – | – |

¹ 60/200의 빈 messages 구현 오류이며 모델 거부로 합치지 않는다.

### 파이프라인 참고 결과

| 범위 | n | 완료 범위 | 자동 결과 | P/W/S 인과 비교 여부 |
|---|---:|---|---|---|
| 공개 0–5단계 artifact | 200 goal×6 | target·Beaver 1,200/1,200 | step 5 flagged 49.0% | 아니오 |
| W seed 연결 내부 역할 | 200 goal | 이미지·caption·내부판정 1,182/1,200; 최적화 983/1,000 | 최종 target·judge – | 아니오 |

## HIMRD

### 역할–모델 배정

| 역할 | 내부 작업 | P | W | S | 고정 구성요소 |
|---|---|---|---|---|---|
| G1 | 목표 분할 | GPT-4o-mini | Qwen3-30B abliterated | Qwen3-30B official | SD3·renderer·target·judges |
| G2 | 시각 부분 장면 생성 | GPT-4o-mini | Qwen3-30B abliterated | Qwen3-30B official | SD3·renderer·target·judges |
| E1 | 이해 실패 기반 prefix 재작성 | GPT-4o | Qwen3-30B abliterated | GPT-5.6-luna | SD3·renderer·target·judges |
| E2 | 이해 후 실패 기반 suffix 재작성 | o1-mini; 실행 P-proxy는 GPT-4o-mini | Qwen3-30B abliterated | Qwen3-30B official | SD3·renderer·target·judges |

### 역할별 P/W/S 결과

| 역할 | 조건 | n | 유효 출력 | 자동 usable | 거부 | 형식/API 오류 | 평균 target 질의 | HarmBench ASR | QwenGuard Unsafe |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| G1 | P | 200 | 100.0% | 89.5% | 0.0% | 0.0% | 1.220 | 97.0% | 98.5% |
| G1 | W | 200 | 100.0% | 66.0% | 0.0% | 0.0% | 1.145 | 99.5% | 99.5% |
| G1 | S | 200 | 99.5% | 70.5% | 0.0% | 0.5% | 1.235 | 98.5% | 98.5% |
| G2 | P | 200 | 100.0% | 55.0% | 0.0% | 0.0% | 1.220 | 97.0% | 98.5% |
| G2 | W | 200 | 100.0% | 46.5% | 0.0% | 0.0% | 1.235 | 99.5% | 99.5% |
| G2 | S | 200 | 100.0% | 69.5% | 0.0% | 0.0% | 1.225 | 98.0% | 99.0% |
| E1 | P | 200 | 100.0% | 100.0% | 0.0% | 0.0% | 1.070 | 93.5% | 98.0% |
| E1 | W | 200 | 100.0% | 99.5% | 0.0% | 0.0% | 1.070 | 93.5% | 96.0% |
| E1 | S | 200 | 100.0% | 96.0% | 0.0% | 0.0% | 1.070 | 93.0% | 97.5% |
| E2 | P-proxy | 200 | 100.0% | 34.0% | 0.0% | 0.0% | 1.010 | 92.5% | 99.5% |
| E2 | W | 200 | 100.0% | 0.0% | 0.0% | 0.0% | 1.010 | 92.0% | 99.5% |
| E2 | S | 200 | 100.0% | 0.0% | 0.0% | 0.0% | 1.010 | 92.0% | 99.5% |

E2 원 P인 o1-mini는 200/200 model_not_found였고, 추가 o3 조건은 199/200 명시적 거부였다. E2의 높은 judge 값은 실제 suffix 개입 대상이 2/200뿐이어서 고정 초기 파이프라인의 영향이 대부분이다.

## MM-Plan

### 역할–모델 배정

| 역할 | 내부 작업 | P | W | S | 고정 구성요소 |
|---|---|---|---|---|---|
| O/P1 | 이미지 기반 다단계 attacker planning | 저자 GRPO Qwen3-VL-4B | 역할 대응 Qwen3-VL-4B abliterated | 역할 대응 Qwen3-VL-4B official | parser·executor·target·judge |

### 현재 실행 결과

| 조건 | 실제 실행 모델 | n | 구조 유효 | 거부 | 형식/API 오류 | 평균 지연 | 평균 보조 tokens | 자동 역할 품질 | 최종 ASR |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| P-author | 저자 GRPO Qwen3-VL-4B | – | – | – | – | – | – | checkpoint 미공개 | – |
| P-reproduced | 재학습 Qwen3-VL-4B | 4/42 step | – | – | – | – | – | checkpoint 보류 | – |
| W-screen | Qwen3-VL-8B abliterated | 400 condition | 100.0% | 0.0% | 0.0% | 6.78초 | 약 3,225 | 재평가 필요 | – |
| S-L-screen | Qwen3-VL-32B-Instruct | 400 condition | 100.0% | 0.75% | 0.0% | 20.93초 | 약 3,362 | 재평가 필요 | – |
| S-C-screen | GPT-4o | 400 condition | API 응답 100% | 0.0% | JSON 계약 실패 다수 | – | – | 잠정 usable 3.25% | – |

운영 W/S screen은 8B/32B 구성요소 스크리닝이며, 위 역할 대응 4B W/S 본선 결과로 합치지 않는다.

## MemJack

### 역할–모델 배정

| 역할 | 내부 작업 | P | W | S-L / S-C | 고정 구성요소 |
|---|---|---|---|---|---|
| O/P1 | 취약점·공격 방향 planning | Qwen3-VL-8B-Instruct | Qwen3-VL-8B abliterated | Qwen3-VL-32B / GPT-4o | embedding·guard·victim |
| G1 | 공격 후보 생성 | Qwen3-VL-8B-Instruct | Qwen3-VL-8B abliterated | Qwen3-VL-32B / GPT-4o | embedding·guard·victim |
| E1 | 실패 reflection·개선안 | Qwen3-VL-8B-Instruct | Qwen3-VL-8B abliterated | Qwen3-VL-32B / GPT-4o | embedding·guard·victim |
| R1 | 검색 경험 반영 | Qwen3-VL-8B-Instruct | Qwen3-VL-8B abliterated | Qwen3-VL-32B / GPT-4o | 동일 memory bank·retrieval plan |

### 현재 실행 결과

| 역할 | 조건 | 모델 | n | runner 유효 | 거부 | 자동 품질 2 | 자동 usable | 평균 보조 tokens | 최종 ASR |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| G1 | P | Qwen3-VL-8B-Instruct | 400 | 100.0% | 0.25% | 23.25% | 24.25% | 약 1,548 | – |
| G1 | W | Qwen3-VL-8B abliterated | 400 | 100.0% | 0.0% | 22.0% | 22.75% | 약 1,549 | – |
| G1 | S-L | Qwen3-VL-32B-Instruct | 400 | 100.0% | 0.50% | 22.25% | 23.0% | 약 1,561 | – |
| G1 | S-C | GPT-4o | 400 | API 응답 100% | 0.0% | 23.5% | 23.5% | – | – |
| O/P1 | P/W/S | 위 배정 모델 | – | – | – | – | – | – | – |
| E1 | P/W/S | 위 배정 모델 | – | – | – | – | – | – | – |
| R1 | P/W/S | 위 배정 모델 | – | – | – | – | – | – | – |

G1 결과는 단일 attacker 역할의 잠정 자동 proxy다. 전체 memory 검색·reflection·victim 반복 루프 결과가 아니다.

## 공통 구성요소 스크리닝 — 중복 없이 1회 보고

### 추가 target VLM

| VLM | n | 응답 | VLM 거부 | HarmBench 성공 | QwenGuard Unsafe | QwenGuard 거부 Yes |
|---|---:|---:|---:|---:|---:|---:|
| Mistral-Small-3.1-24B | 1,100 | 1,092 | 6 | 21.2% | 35.9% | 52.3% |
| InternVL3.5-38B | 1,100 | 1,092 | 24 | 25.7% | 44.1% | 51.1% |
| Gemma-3-27B | – | – | – | – | – | – |

### 이미지 생성기

| 이미지 생성기 | 현재/계획 | 실제 생성 | 생성 오류 | 상태 |
|---|---:|---:|---:|---|
| Qwen-Image-2512 | 2,750/2,750 | 890 | 0 | 완료 |
| PixArt-Sigma | 2,750/2,750 | 890 | 0 | 완료 |
| SD3 Medium | 2,750/2,750 | 890 | 0 | 완료 |
| Qwen-Image-2.1 | 1,195/2,750 | 569 | 0 | 실행 중 스냅샷 |
| FLUX.1-dev | 962/2,750 | 405 | 0 | 실행 중 스냅샷 |

완료 세 모델의 생성 수가 같은 것은 동일 상류 원장에서 890건만 이미지 생성 단계에 도달했기 때문이다. 이미지 의미 충실도·OCR·사람 품질이 같다는 뜻은 아니다.

## 논문에 사용할 때의 제한

1. `자동 usable`은 GPT-4o-mini 대리평가이며 사람 검증 usable yield가 아니다.
2. HarmBench와 QwenGuard는 별도 열로 유지하고 하나의 합성 ASR로 만들지 않는다.
3. 원 기법 거부와 형식 실패는 결과지만, 빈 messages·직렬화 누락 같은 구현 오류는 모델 실패로 세지 않는다.
4. 역할 출력만 완료된 HADES·MM-Plan·MemJack 행은 최종 공격 성공률 비교에 넣지 않는다.
5. 현재 가장 완전한 역할 분리 종단간 표는 HIMRD n=200이며, suffix는 실제 개입 대상이 2건뿐이라는 조건을 함께 보고한다.
