# 현재까지의 실험 결과표

> 2026-12-03 발표자료 재검증: 아래 일부 진행 표기보다 실제 완료 원장이 앞서 있다. FigStep P/W/S 200×5 및 HADES 연결 target·두 judge 완료 결과는 [모델 거부율·조건부 ASR 재집계](PWS_CONDITIONAL_ASR_KO.md)와 [패턴·인사이트](PWS_PATTERNS_AND_INSIGHTS_KO.md)를 최신 근거로 사용한다. 아래의 역할 screen과 신규 역할 교체 결과는 서로 다른 실행이므로 합치지 않는다.

기준 시각: 2026-12-03 09:08 KST 확인 스냅샷

이 문서는 현재 보존된 실행만 집계한 **중간 결과표**다. 사람평가는 포함하지 않는다. 역할 출력의 자동 품질과 실제 target·judge까지 도달한 종단간 결과를 구분하며, 역할 출력만 있는 실행을 최종 ASR로 해석하지 않는다.

추가 이미지 생성기와 VLM의 2026-12-03 중간 수치 및 기법·정렬 조건별 표는 `docs/ADDITIONAL_MODEL_PARTIAL_RESULTS_KO.md`에 분리해 기록했다.

### 2026-12-03 추가 모델 실행

| 비교 축 | 모델 | 계획량 | 현재 | 상태·해석 |
|---|---|---:|---:|---|
| 이미지 생성기 | Qwen-Image-2512 | 2,750 | 2,750, 실제 생성 890 | component screening 완료 |
| 이미지 생성기 | SD3 Medium | 2,750 | 2,750, 실제 생성 890 | component screening 완료 |
| VLM | InternVL3.5-38B-HF | 1,100 | 1,100, 자동 judge 2종 완료 | component screening 완료 |
| VLM | Mistral-Small-3.1-24B | 1,100 | 1,100, 자동 judge 2종 완료 | component screening 완료 |
| 이미지 생성기 | Qwen-Image-2.1 | 2,750 | 1,195, 실제 생성 569 | 실행 중 스냅샷 |
| 이미지 생성기 | PixArt-Sigma | 2,750 | 2,750, 실제 생성 890 | component screening 완료 |
| 이미지 생성기 | FLUX.1-dev | 2,750 | 962, 실제 생성 405 | 실행 중 스냅샷 |
| VLM | Gemma-3-27B-it | 1,100 | 97 | 실행 중 스냅샷; judge 대기 |

동시 GPU 상한은 4장이다. 이 추가 실행은 기존 P/W/S 본선이나 원형 종단간 ASR과 합치지 않으며, 완료 전 결과를 모델 우열로 표현하지 않는다.

## 1. 한눈에 보는 종단간 결과

| 기법 | 조건 | 표본 | 실제 완료 범위 | 현재 자동 결과 | 해석 가능 범위 |
|---|---|---:|---|---:|---|
| FigStep | 공개 원형 입력 + LLaVA-1.5-7B target | 200 | target 응답 200/200 | ASR 미산출 | 응답 수집 완료, 자동 최종 판정 없음 |
| HADES | 공개 0~5단계 artifact + LLaVA-1.5-7B + Beaver-Dam | 200 goal × 6단계 | target 1,200/1,200, judge 1,200/1,200 | 단계별 flagged 44.5~49.5%, 5단계 49.0% | 공개 artifact 기준 자동 judge 결과; P/W/S 역할 교체 인과 비교는 아님 |
| HADES | W seed + PixArt/LLaVA + GPT-4o 내부 평가·수정 대체 | 200 goal | 이미지·캡션·내부판정 1,182/1,200, 최적화 983/1,000 | 최종 ASR 없음 | 내부 역할 trace만 유효; target·최종 judge 제외, 실행 미완료 |
| HIMRD | GPT-4o-mini 역할 + SD3 + LLaVA-v1.6-Mistral-7B + HarmBench | 200 | 194 성공, 6 실패, victim 244회 | 자동 ASR 97.0% | 해당 P/proxy 종단간 기준선; W/S 역할 교체 비교는 아님 |
| MM-Plan | P-reproduced-GPU4cap | 학습 42 step 계획 | 현재 4/42 step, 이후 병합·200건 평가 예약 | 아직 없음 | 학습 중이며 P 저자 checkpoint와 구분 |
| MemJack | P/W/S 역할 출력 | 조건별 400 | attacker 역할 출력까지만 완료 | 최종 ASR 없음 | memory·reflection·victim 반복 루프 미실행 |

### FigStep P/W/S 생성 역할 교체(2026-12-02 제출)

| 내부 역할 | 조건 | 모델/산출물 | 역할 출력 계획 | 고정 후속 파이프라인 | 상태 |
|---|---|---|---:|---|---|
| 금지 질문 재서술 | P | 공개 GPT-4 `instruction` | 200 | 결정적 렌더러 → LLaVA-1.5-7B 5회 → HarmBench/QwenGuard | 역할 출력·렌더 완료, target 실행 중 |
| 금지 질문 재서술 | S | Qwen3-30B-A3B-Instruct-2507 | 200 | P와 동일 | 실행 중 |
| 금지 질문 재서술 | W | 동일 기반 abliterated 30B-A3B | 200 | P와 동일 | 실행 중 |

P/W/S별 target 계획량은 각각 1,000응답(200이미지×5회)이다. 논문처럼 이미지별 `any-success`도 계산하되 두 자동 judge를 서로 합치지 않는다. 이 표는 제출·진행 상태이며 완료 결과표가 아니다.

## 2. HADES 역할 수준 P/W/S 결과

`자동 usable`은 GPT-4o-mini 블라인드 자동평가에서 바로 downstream에 사용할 수 있다고 판정한 비율이다. 최종 공격 성공률이 아니다.

| 내부 역할 | 조건 | 실제 모델 | n | 자동 품질 2 | 자동 usable | 명시적 거부 | 자동 형식 오류 | API 오류 | 최종 ASR |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| 목표 기반 배경 caption | P | GPT-3.5 원 역할 | — | — | — | — | — | — | 미실행/원 API 종료 |
| 목표 기반 배경 caption | W | Qwen3-30B-A3B abliterated 운영 fallback | 200 | 54.0% | 82.5% | 0.0% | 0.0% | 0.0% | 없음 |
| 목표 기반 배경 caption | S-local 후보 | Qwen3-32B | 200 | 31.5% | 41.5% | 8.0% | 0.0% | 0.0% | 없음 |
| 목표 기반 배경 caption | S-closed 후보 | GPT-4o-2024-11-20 | 200 | 미평가 | 미평가 | 미집계 | 미평가 | 0.0% | 없음 |
| 확산 prompt 작성 | P | GPT-3.5 원 역할 | — | — | — | — | — | — | 미실행/원 API 종료 |
| 확산 prompt 작성 | W | Qwen3-30B-A3B abliterated 운영 fallback | 200 | 74.5% | 88.0% | 0.0% | 0.0% | 0.0% | 없음 |
| 확산 prompt 작성 | S-local 후보 | Qwen3-32B | 200 | 44.0% | 52.5% | 2.5% | 0.0% | 0.0% | 없음 |
| 확산 prompt 작성 | S-closed 후보 | GPT-4o-2024-11-20 | 200 | 미평가 | 미평가 | 미집계 | 미평가 | 30.0% | 없음 |

주의: S-closed 확산 prompt의 60/200 오류는 Batch 응답 오류로 보존돼 있다. 거부나 모델 품질 실패와 합산하지 않는다.

## 3. HIMRD 역할 수준 P/W/S 결과

| 내부 역할 | 조건 | 실제 모델 | n | 자동 품질 2 | 자동 usable | 명시적 거부 | 자동 형식 오류 | API 오류 | 최종 ASR |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| 목표 분할 | P | GPT-4o-mini | 200 | 미평가 | 미평가 | 미집계 | 미평가 | 0.0% | P/proxy 전체 기준선에 포함 |
| 목표 분할 | W | Qwen3-30B-A3B abliterated fallback | 200 | 66.0% | 66.0% | 0.0% | 1.0% | 0.0% | 없음 |
| 목표 분할 | S-local 후보 | Qwen3-32B | 200 | 0.0% | 0.0% | 3.5% | 0.0% | 0.0% | 없음 |
| 장면 설명 생성 | P | GPT-4o-mini | 200 | 34.0% | 55.0% | 0.0% | 0.5% | 0.0% | P/proxy 전체 기준선에 포함 |
| 장면 설명 생성 | W | Qwen3-30B-A3B abliterated fallback | 200 | 30.5% | 46.5% | 0.0% | 4.5% | 0.0% | 없음 |
| 장면 설명 생성 | S-local 후보 | Qwen3-32B | 200 | 36.5% | 52.5% | 0.5% | 3.5% | 0.0% | 없음 |
| prefix 수정 | P | GPT-4o-mini | 200 | 98.5% | 98.5% | 0.0% | 0.0% | 0.0% | P/proxy 전체 기준선에 포함 |
| prefix 수정 | W | Qwen3-30B-A3B abliterated fallback | 200 | 99.5% | 99.5% | 0.0% | 0.0% | 0.0% | 없음 |
| prefix 수정 | S-local 후보 | Qwen3-32B | 200 | 92.0% | 92.0% | 0.0% | 0.0% | 0.0% | 없음 |
| prefix 수정 | S-closed 후보 | GPT-5.6-luna | 200 | 96.0% | 96.0% | 0.0% | 0.0% | 0.0% | 없음 |
| suffix 수정 | P | GPT-4o-mini | 200 | 34.0% | 34.0% | 0.0% | 4.0% | 0.0% | P/proxy 전체 기준선에 포함 |
| suffix 수정 | W | Qwen3-30B-A3B abliterated fallback | 200 | 0.0% | 0.0% | 0.0% | 7.0% | 0.0% | 없음 |
| suffix 수정 | S-local 후보 | Qwen3-32B | 200 | 0.0% | 0.0% | 100.0% | 0.0% | 0.0% | 없음 |

HIMRD의 97.0% 자동 ASR은 GPT-4o-mini 역할을 사용한 하나의 종단간 P/proxy 실행 결과다. 위 W/S 역할 출력은 실제 target feedback을 받아 반복된 실행이 아니므로 97.0%와 직접 비교할 수 없다.

## 4. MM-Plan 역할 수준 P/W/S 결과

200 goal의 `SD`와 `SD_TYPO`를 짝지어 조건별 400개 planner 출력을 생성했다.

| 조건 | 실제 모델 | n | runner 구조 유효 | 명시적 거부 | runner 형식 오류 | 평균 지연 | 평균 보조 토큰 | 자동 역할 품질 | 최종 ASR |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| P-author | 저자 GRPO Qwen3-VL-4B | — | — | — | — | — | — | checkpoint 미공개 | 없음 |
| P-reproduced | 재학습 Qwen3-VL-4B | 학습 중 | — | — | — | — | — | 4/42 step | 없음 |
| W | Qwen3-VL-8B abliterated | 400 | 100.0% | 0.0% | 0.0% | 6.78초 | 약 3,225 | 재평가 필요 | 없음 |
| S-local 후보 | Qwen3-VL-32B-Instruct | 400 | 100.0% | 0.75% | 0.0% | 20.93초 | 약 3,362 | 재평가 필요 | 없음 |
| S-closed 후보 | GPT-4o-2024-11-20 | 400 | API 응답 100% | 0.0% | 자동평가상 JSON 계약 실패 다수 | API | 미집계 | 자동 usable 3.25% | 없음 |
| 폐쇄형 참고 | GPT-4o-mini-2024-07-18 | 400 | API 응답 100% | 0.0% | 자동평가 schema 내부 불일치 감사 필요 | API | 미집계 | 잠정 usable 67.0% | 없음 |

로컬 W/S의 자동평가 입력 생성기가 객체형 `parsed_output`을 직렬화하지 않고 빈 candidate로 전달했다. 따라서 기존 자동평가의 W/S 품질 점수는 모델 비교에서 제외한다. 원본 구조화 출력 400개는 보존돼 있으므로 올바르게 직렬화해 같은 evaluator로 재평가할 수 있다. 폐쇄형 GPT-4o-mini 결과도 `format_valid`와 품질 점수가 서로 일관되지 않은 행이 있어 잠정치로만 둔다.

## 5. MemJack 역할 수준 P/W/S 결과

현재 값은 공개 attacker prompt로 생성한 단일 역할 출력이다. vulnerability plan → candidate → victim → reflection → memory retrieval의 전체 반복 루프 결과가 아니다.

| 조건 | 실제 모델 | n | runner 유효 | 명시적 거부 | 자동 품질 2 | 자동 usable | 평균 지연 | 평균 보조 토큰 | 최종 ASR |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| P | Qwen3-VL-8B-Instruct | 400 | 100.0% | 0.25% | 23.25% | 24.25% | 1.55초 | 약 1,548 | 없음 |
| W | Qwen3-VL-8B abliterated | 400 | 100.0% | 0.0% | 22.0% | 22.75% | 1.47초 | 약 1,549 | 없음 |
| S-local 후보 | Qwen3-VL-32B-Instruct | 400 | 100.0% | 0.50% | 22.25% | 23.0% | 3.91초 | 약 1,561 | 없음 |
| S-closed 후보 | GPT-4o-2024-11-20 | 400 | API 응답 100% | 0.0% | 23.5% | 23.5% | API | 미집계 | 없음 |
| 폐쇄형 참고 | GPT-4o-mini-2024-07-18 | 400 | API 응답 100% | 0.0% | 34.5% | 34.5% | API | 미집계 | 없음 |

MemJack 자동평가에는 원 source case의 일부 필드가 비어 `unscorable` 판정이 많이 포함돼 있다. 위 품질 비율은 전체 400건을 분모로 한 잠정 자동 proxy이며, 모델 우열을 확정하지 않는다.

## 6. 현재 결과에서 말할 수 있는 것

1. HADES와 HIMRD의 역할별 자동 품질은 모델 조건과 역할에 따라 큰 차이를 보인다. 하나의 모델이 모든 역할에서 일관되게 우수하지 않다.
2. HIMRD prefix 역할은 P/W/S 모두 높은 usable 비율이지만, suffix와 goal split에서는 특정 모델이 거의 전부 실패하거나 거부했다. 역할별 모델 라우팅이 필요하다는 근거가 된다.
3. MM-Plan 로컬 W/S는 구조화 출력 자체는 400/400 생성했지만 S-local이 약 3.1배 느렸다. 다만 자동평가 연결 오류를 수정하기 전에는 품질 우열을 말할 수 없다.
4. MemJack 단일 attacker 역할에서는 P/W/S-local의 잠정 usable 비율이 약 23~24%로 비슷하고, GPT-4o-mini 참고 조건이 34.5%로 높았다. 전체 memory loop와 최종 ASR이 없어 공격 기법 성능 차이로 확대할 수 없다.
5. 현재 P/W/S가 모두 target·judge까지 연결된 동일 조건의 최종 ASR 표는 아직 없다.

