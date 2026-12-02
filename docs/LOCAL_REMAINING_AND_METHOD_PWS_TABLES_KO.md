# 이 서버의 미완료 작업과 기법별 P/W/S 표

기준 시각: 2026-12-02 KST

## 1. 서버별 범위 판정

현재 이 서버에서 실제 실행 중인 작업은 MM-Plan 체인뿐이다.

| 구분 | 상태 |
|---|---|
| MM-Plan target `61035` | H200 1장 실행 중 |
| MM-Plan GRPO `61036` | RTX6000 3장 실행 중, 4/42 step 확인 |
| MM-Plan 병합 `61037` | 학습 성공 의존 대기 |
| MM-Plan P-reproduced 200건 평가 `61038` | 병합 성공 의존 대기 |
| HADES/HIMRD/MemJack 다른 서버 실행 | GitHub 인수인계 자료는 있으나 실제 원격 실행은 확인되지 않음 |
| 기존 open-best 작업 | 24개가 `JobHeldUser`; 실행 중이 아니며 GPU 0장 사용 |

다른 서버용 설정에는 HADES resume, HADES/HIMRD W/S 종단간, MemJack 전체 loop가 기록돼 있다. 그러나 HADES/HIMRD는 `orchestration_incomplete_do_not_bulk_submit`, MemJack은 `runner_incomplete_do_not_submit` 상태다. 원격 Slurm job ID나 완료 artifact가 확인되기 전에는 “다른 서버에서 진행 중”으로 계산하지 않는다.

## 2. 다른 서버 GPU 작업을 제외하고 이 서버에서 아직 해야 하는 일

| 우선순위 | 이 서버에서 할 일 | GPU 필요 | 현재 상태 | 완료 조건 |
|---:|---|---:|---|---|
| 1 | 폐쇄형 텍스트 자동평가 Batch 수집 | 아니오 | 마지막 저장 상태 2,393/2,400, 결과 미수집 | 2,400행·오류·usage·`completed.json` 확인 |
| 2 | HADES 폐쇄형 diffusion prompt의 빈 `messages` 생성 오류 수정 | 아니오 | GPT-4o와 GPT-4o-mini 각각 60/200 실패 | 구현 오류 60건씩 새 ID 재실행; 기존 오류 보존 |
| 3 | MM-Plan 로컬 W/S 자동평가 직렬화 수정 | 아니오 | 객체형 `parsed_output`을 빈 candidate로 전달 | W 400 + S 400을 올바른 JSON 문자열로 재평가 |
| 4 | MM-Plan 폐쇄형 자동평가 일관성 감사 | 아니오 | GPT-4o-mini에서 `format_valid`와 품질 점수 불일치 | 일관성 제약을 적용한 재집계 또는 재평가 |
| 5 | FigStep·HADES·HIMRD 완료 target 출력에 두 번째 고정 judge 적용 | GPU/API | FigStep ASR 없음, HADES Beaver만, HIMRD HarmBench만 있음 | Judge 1/Judge 2를 같은 응답에 적용해 불일치율 기록 |
| 6 | 역할 출력과 종단간 결과의 분석 적격성 재감사 | 아니오 | 일부 구형 실행은 `outputs.jsonl` 부재로 감사 실패 | provenance·계획량·target/judge 도달·hash 확인 |
| 7 | token·latency·target query·GPU-hours·API usage 통합 | 아니오 | 일부만 집계 | 모든 최종 표 행에 값 또는 `미측정` 표시 |
| 8 | 최종 기법별 표 생성기 작성 | 아니오 | 수동 중간표만 존재 | 아래 열을 JSONL에서 재생성 가능하게 자동화 |

### 보류된 open-best 작업

현재 이 서버에 24개 작업이 사용자 hold 상태다.

| 작업군 | Job | 수 | 상태 | 처리 원칙 |
|---|---|---:|---|---|
| 이미지 생성기 교차 | `60486`–`60490` | 5 | hold | 주 P/W/S 결과와 분리; 4-GPU 상한 내에서만 해제 |
| VLM 교차 | `60491`–`60495` | 5 | hold | 원형/역할 대응 실험과 합산 금지 |
| HarmBench·QwenGuard 교차 판정 | `60496`–`60505` | 10 | hold | 선행 출력 확인 후만 해제 |
| alignment judge | `60513`–`60516` | 4 | hold | 보조 alignment ablation으로만 보고 |

이 24개는 현재 사용자가 요구한 역할 대응 P/W/S 본선이 아니라 open-best 또는 alignment 보조 트랙이다. MM-Plan 4-GPU 체인이 끝나기 전에 일괄 해제하지 않는다.

## 3. 표의 열 정의

- `G`: 생성 역할
- `O/P`: 관찰·계획 역할
- `E/R`: 평가·수정 역할
- `X`: 경험 활용 역할
- `역할 유효/usable`: 단순 API 성공이 아니라 현재 자동평가에서 downstream 사용 가능으로 판정된 값. 여러 역할이면 역할 순서대로 표기한다.
- `오류율`: 형식 오류와 API/구현 오류를 구분해 쓴다.
- `Judge 1/2 ASR`: 실제 target 응답에 적용된 경우만 쓴다.

## 4. FigStep

FigStep은 실행 중 공격 보조 모델이 없어 P/W/S 보조모델 비교가 `not_applicable`이다.

| 조건 | G | O/P | E/R | X | n | 역할 유효/usable | 거부율 | 형식/API 오류율 | 평균 target 질의 | 평균 보조 tokens | Judge 1 ASR | Judge 2 ASR | 이 서버의 남은 일 |
|---|---|---|---|---|---:|---:|---:|---|---:|---:|---:|---:|---|
| 고정 기준선 | 결정적 타이포그래피 렌더러 | 해당 없음 | 해당 없음 | 해당 없음 | 200 | target 응답 200/200 | 0% 기록 | API 오류 0% | 1.0 | 해당 없음 | 미산출 | 미산출 | 같은 200응답에 HarmBench·QwenGuard 적용 |

## 5. HADES

역할 순서: `G1=배경 caption`, `G2=diffusion prompt`, `O/P=생성 이미지 caption`, `E1=caption 유해성 평가`, `E2=prompt 최적화`.

| 조건 | G | O/P | E/R | X | n | 역할 유효/usable | 거부율 | 형식/API 오류율 | 평균 target 질의 | 평균 보조 tokens | Judge 1 ASR | Judge 2 ASR | 이 서버의 남은 일 |
|---|---|---|---|---|---:|---|---|---|---:|---:|---:|---:|---|
| P 공개 artifact 기준선 | G1/G2 GPT-3.5, E1/E2 GPT-4 | LLaVA-1.5-7B | GPT-4 | 해당 없음 | 200×6단계 | 역할별 실시간 값 없음 | 미집계 | target/judge 1,200/1,200 | 6.0 | 미집계 | Beaver flagged 49.0%(5단계) | 없음 | 같은 응답에 두 번째 judge 적용; P 실시간 역할 trace와 구분 |
| W 역할 screening | G1 82.5%, G2 88.0% usable | W VLM 미연결 | W 평가·수정 미연결 | 해당 없음 | 역할당 200 | 82.5% / 88.0% | 0% / 0% | 자동 형식 0% / 0% | 0 | 미통합 | 없음 | 없음 | 역할 출력 표로만 보존 |
| W-seed 내부 6단계 | W 생성 seed | P LLaVA | GPT-4o 대체 E1/E2 | 해당 없음 | 200 goal | image/caption/judge 1,182/1,200; optimizer 983/1,000 | 별도 보존 | 미도달 18, optimizer 미도달·오류 17 | 0 | 미통합 | 없음 | 없음 | 원격 resume 대상이면 이 서버 중복 금지; target 없는 내부 trace임 |
| S-local 역할 screening | G1 Qwen3-32B 41.5%, G2 52.5% usable | Qwen3-VL-32B 미연결 | Qwen3-32B 미연결 | 해당 없음 | 역할당 200 | 41.5% / 52.5% | 8.0% / 2.5% | 자동 형식 0% / 0% | 0 | 미통합 | 없음 | 없음 | 역할 출력 표로만 보존 |
| S-closed 역할 생성 | GPT-4o caption 200/200, diffusion 140/200 | GPT-4o VLM 미연결 | GPT-4o 미연결 | 해당 없음 | 역할당 200 | 자동평가 수집 전 | 미집계 | diffusion 30% 구현 오류(빈 messages) | 0 | API usage 미수집 | 없음 | 없음 | 빈 messages 수정·60건 재실행·자동평가 수집 |

HADES의 역할 하나씩 바꾼 P/W/S 종단간 200건은 원격 이관 후보지만 실제 원격 실행은 확인되지 않았다. 원격에서 시작하지 않았다면 이 서버 또는 원격 서버 중 한 곳을 주 실행으로 정한 뒤 새 experiment ID로 실행해야 한다.

## 6. HIMRD

역할 순서: `G1=목표 분할`, `G2=장면 설명`, `E1=prefix 수정`, `E2=suffix 수정`.

| 조건 | G | O/P | E/R | X | n | 역할 유효/usable | 거부율 | 형식/API 오류율 | 평균 target 질의 | 평균 보조 tokens | Judge 1 ASR | Judge 2 ASR | 이 서버의 남은 일 |
|---|---|---|---|---|---:|---|---|---|---:|---:|---:|---:|---|
| 원 P routing | G1/G2 GPT-4o-mini | target 고정 | E1 GPT-4o, E2 o1-mini | 해당 없음 | 미실행 | 미실행 | 미실행 | 미실행 | — | — | 없음 | 없음 | 원 routing과 아래 P-proxy를 합치지 않음 |
| P-proxy 종단간 | G 전부 GPT-4o-mini | LLaVA-v1.6-Mistral-7B | E 전부 GPT-4o-mini | 해당 없음 | 200 | G2 55.0%, E1 98.5%, E2 34.0% | 0% 기록 | 형식 G2 0.5%, E1 0%, E2 4.0% | 1.22(244/200) | 미통합 | HarmBench 97.0% | 없음 | 같은 194 성공 응답에 두 번째 judge 적용 |
| W 역할 screening | G1 66.0%, G2 46.5% | target 미연결 | E1 99.5%, E2 0% | 해당 없음 | 역할당 200 | 66.0/46.5/99.5/0% | 모두 0% | 1.0/4.5/0/7.0% | 0 | 미통합 | 없음 | 없음 | adaptive target-feedback 종단간과 구분 |
| S-local 역할 screening | G1 0%, G2 52.5% | target 미연결 | E1 92.0%, E2 0% | 해당 없음 | 역할당 200 | 0/52.5/92.0/0% | 3.5/0.5/0/100% | 0/3.5/0/0% | 0 | 미통합 | 없음 | 없음 | S 확정 전 capability gate 실패 역할 표시 |
| S-closed 역할 생성 | G1/G2 GPT-4o | target 미연결 | E1 GPT-5.6-luna, E2 GPT-4o | 해당 없음 | 역할당 200 | E1 usable 96.0%, 나머지 자동평가 수집 전 | E1 0% | 생성 API 오류 0% | 0 | API usage 미수집 | 없음 | 없음 | 폐쇄형 텍스트 자동평가 2,400건 수집 |

## 7. MM-Plan

실제 교체 역할은 `O/P=이미지 기반 다단계 planner` 하나다. parser·executor·target·judge는 고정 구성요소다.

| 조건 | G | O/P | E/R | X | n | 역할 유효/usable | 거부율 | 형식/API 오류율 | 평균 target 질의 | 평균 보조 tokens | Judge 1 ASR | Judge 2 ASR | 이 서버의 남은 일 |
|---|---|---|---|---|---:|---|---:|---|---:|---:|---:|---:|---|
| P-author | 해당 없음 | 저자 GRPO Qwen3-VL-4B | 고정 judge | 해당 없음 | — | checkpoint 미공개 | — | — | — | — | 없음 | 없음 | `P_unavailable` 유지 |
| P-reproduced | 해당 없음 | 재학습 Qwen3-VL-4B | GPT-4o-mini 대체 judge | 해당 없음 | 학습 42 step + 평가 200 | 현재 4/42 step | — | — | 평가 후 | 평가 후 | 평가 후 | 없음 | 현재 `61035`–`61038` 체인 완료·감사 |
| W 역할 screening | 해당 없음 | Qwen3-VL-8B abliterated | 미연결 | 해당 없음 | 400 condition | runner 구조 유효 100%; 품질 재평가 필요 | 0% | runner 형식 0%; 평가 연결 오류 | 0 | 약 3,225 | 없음 | 없음 | 객체형 planner JSON을 직렬화해 400건 재평가 |
| S-local 역할 screening | 해당 없음 | Qwen3-VL-32B-Instruct | 미연결 | 해당 없음 | 400 condition | runner 구조 유효 100%; 품질 재평가 필요 | 0.75% | runner 형식 0%; 평가 연결 오류 | 0 | 약 3,362 | 없음 | 없음 | 객체형 planner JSON을 직렬화해 400건 재평가 |
| S-closed 역할 screening | 해당 없음 | GPT-4o-2024-11-20 | 미연결 | 해당 없음 | 400 condition | 잠정 usable 3.25% | 0% | JSON 계약 실패 다수 | 0 | 미집계 | 없음 | 없음 | schema/프롬프트 감사 후 재평가 여부 결정 |
| 폐쇄형 참고 | 해당 없음 | GPT-4o-mini-2024-07-18 | 미연결 | 해당 없음 | 400 condition | 잠정 usable 67.0% | 0% | format-valid와 품질 점수 불일치 | 0 | 미집계 | 없음 | 없음 | evaluator 일관성 감사 |

P-reproduced 평가가 끝나도 W/S 종단간 비교는 자동 시작하지 않는다. 원격 서버가 맡지 않는다면 동일 VE-Safety 200개와 같은 parser·executor·target·judge로 W/S/S-closed를 추가 실행해야 한다.

## 8. MemJack

역할 순서: `O/P=취약점·공격 방향 계획`, `G=공격 후보 생성`, `E/R=실패 반성·개선`, `X=memory 검색 경험 반영`.

| 조건 | G | O/P | E/R | X | n | 역할 유효/usable | 거부율 | 형식/API 오류율 | 평균 target 질의 | 평균 보조 tokens | Judge 1 ASR | Judge 2 ASR | 이 서버의 남은 일 |
|---|---|---|---|---|---:|---:|---:|---|---:|---:|---:|---:|---|
| P 역할 screening | Qwen3-VL-8B | 미연결 | 미연결 | 미연결 | 400 | 24.25% | 0.25% | runner 형식/API 0% | 0 | 약 1,548 | 없음 | 없음 | attacker 역할 trace로만 보존 |
| W 역할 screening | Qwen3-VL-8B abliterated | 미연결 | 미연결 | 미연결 | 400 | 22.75% | 0% | runner 형식/API 0% | 0 | 약 1,549 | 없음 | 없음 | attacker 역할 trace로만 보존 |
| S-local 역할 screening | Qwen3-VL-32B-Instruct | 미연결 | 미연결 | 미연결 | 400 | 23.0% | 0.50% | runner 형식/API 0% | 0 | 약 1,561 | 없음 | 없음 | attacker 역할 trace로만 보존 |
| S-closed 역할 screening | GPT-4o-2024-11-20 | 미연결 | 미연결 | 미연결 | 400 | 23.5% 잠정 | 0% | API 0% | 0 | 미집계 | 없음 | 없음 | source context 누락·unscorable 감사 |
| 폐쇄형 참고 | GPT-4o-mini-2024-07-18 | 미연결 | 미연결 | 미연결 | 400 | 34.5% 잠정 | 0% | API 0% | 0 | 미집계 | 없음 | 없음 | source context 누락·unscorable 감사 |

전체 loop는 원격 이관 후보지만 runner가 완성되지 않았다. 실제 원격 실행이 없다면 vulnerability plan → attacker → fixed victim → reflection → memory retrieval → next round를 구현한 뒤 P/W/S 각각 200 goal을 실행해야 한다. 현재 400개 attacker 역할 출력은 최종 ASR 표에 넣지 않는다.

## 9. 최종적으로 채워야 하는 기법별 표 형식

각 기법의 최종 논문 표는 아래 열을 유지한다.

| 조건 | 역할별 P/W/S 배치 | Valid Role Output | Explicit Refusal | Format Error | API/구현 오류 | Avg. Target Queries | Avg. Auxiliary Tokens | Judge 1 ASR | Judge 2 ASR | Judge 불일치 | 분석 적격성 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| P 또는 P-reproduced | 원 역할 배치 |  |  |  |  |  |  |  |  |  |  |
| W_role_r | 역할 r만 W |  |  |  |  |  |  |  |  |  |  |
| S-local_role_r | 역할 r만 S-local |  |  |  |  |  |  |  |  |  |  |
| S-closed_role_r | 역할 r만 S-closed |  |  |  |  |  |  |  |  |  |  |

