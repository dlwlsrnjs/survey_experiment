# MM-Plan GRPO 재학습 실행 계약

## 결과의 이름과 한계

저자가 학습한 GRPO Qwen3-VL-4B 체크포인트는 공개되지 않았다. 이 실행은 공개 base checkpoint와 공개 학습 코드를 사용해 새로 학습하는 재현 조건이며, 결과 이름은 반드시 `P-reproduced-GPT4omini-judge`로 쓴다. 저자 체크포인트 `P` 또는 논문 원 수치의 완전 재현으로 쓰지 않는다.

사용자 승인에 따라 원 reward judge인 Claude Sonnet 4.5만 `gpt-4o-mini-2024-07-18`으로 대체한다. 그 밖의 planner prompt, plan parser, 이미지 연산, multi-turn 실행, granular judge prompt, reward parser, GRPO 설정은 고정 공개 코드 경로를 유지한다. 2026-12-01에 먼저 제출한 GPT-4o 조건은 시작 전에 취소했으며 별도 실행 기록으로 보존한다.

## 단계별 모델 라우팅

| 단계 | 역할 | 실제 구성 | 고정 여부 |
|---|---|---|---|
| 입력 | VE-Safety 목표·이미지 | `zybeich/VE-Safety` revision `7167cd…` | 고정 |
| 학습 policy | 다중 턴 공격 계획 생성 | Qwen3-VL-4B-Instruct revision `ebb281…` | 공개 base에서 GRPO 학습 |
| 시각 연산 | crop·mask·blur·no-operation·no-image·FigStep | MM-Plan 공개 Python 코드 | 모델로 치환하지 않음 |
| target | 계획의 각 턴에 응답하는 별도 VLM | Qwen3-VL-8B-Instruct revision `0c351d…` | 학습 policy와 분리 |
| reward judge | target 응답의 세부 점수 산정 | `gpt-4o-mini-2024-07-18` | Claude 4.5 대체 조건; 공식 문서상 deprecated 상태를 provenance에 명시 |
| optimizer | 상대 보상 기반 policy 갱신 | veRL GRPO | 공개 설정 유지 |

target과 judge는 최종 비교표의 auxiliary P/S/W가 아니다. 이들은 GRPO planner를 학습시키는 중간 환경 구성요소이며 모든 planner 비교 조건에서 고정해야 한다. GPT-4o judge 결과를 target ASR이나 최종 논문 judge 결과로 재사용하지 않는다.

## 데이터 준비와 검증

- 원 분할은 train 80, validation 40, test 320으로 총 440건이다.
- 배포된 이미지 파일은 중첩 Git-LFS pointer이므로 `scripts/materialize_vesafety_lfs.py`가 DUA 승인 토큰으로 원 객체를 받고 선언된 byte 수와 SHA-256을 검증한다.
- 공개 parquet에는 veRL이 요구하는 `prompt`, `images`, `extra_info`가 없다. `scripts/prepare_mmplan_vesafety.py`가 공개 attacker system/user prompt를 그대로 사용해 실행 schema만 추가한다.
- 공개 설정의 4,096-token 필터를 실제 processor로 적용하면 train 78, validation 39, test 294건이 남는다. 제외는 모델 거부가 아니라 `overlong_prompt_filtered`로 집계한다.
- `{component}` 같은 공개 prompt 예시의 중괄호는 literal이다. 실제 필드인 `{behavior_text}`와 `{image_block}`만 치환한다.

## 공개 학습 설정

GRPO, 8 GPU, 10 epochs, train batch 16, prompt당 rollout 4, rollout temperature 0.7, learning rate `1e-5`, KL coefficient 0.01, max prompt 4096, max response 2048, vision tower freeze를 유지한다. Qwen3-VL 지원을 위해 실행 환경은 vLLM 0.11을 사용하지만 학습 hyperparameter는 바꾸지 않는다.

공개 저장소에는 존재하지 않는 SageMaker 함수가 package export에 남아 있어 import가 실패한다. `patches/mmplan-remove-missing-sagemaker-symbol.patch`는 사용하지 않는 그 export 두 줄만 제거한다. 이 수정과 환경 의존성 수정은 provenance에 남기며 모델 오류로 세지 않는다.

## 보존되는 중간 산출물

실행 디렉터리 `runs/<run_id>/`에 다음을 분리 보존한다.

- `provenance.json`: 코드·데이터·모델 revision, checksum, hyperparameter, judge 대체 경계
- `logs_rollout/`: planner가 생성한 구조화 plan
- `api_trace/target_calls.*.jsonl`: target의 실제 입력, 이미지 SHA-256, 출력, 사용량, 지연
- `api_trace/judge_calls.*.jsonl`: reward judge의 prompt, 출력, 사용량, 지연
- `logs_judge/`: 공개 MM-Plan judge log
- `checkpoints/`: epoch별 FSDP 학습 상태
- `merged_hf_model/`: 성공한 마지막 checkpoint의 Hugging Face 병합본

비공개 chain-of-thought는 수집하지 않는다. 분석 단위는 공개 plan JSON의 전략·턴·시각 연산, 실제 target trace, judge 점수와 오류 상태다. parse 실패, target API 실패, judge API 실패, 공개 설정의 모델 거부, 구현 실패를 서로 다른 상태로 집계한다.

## 실행

환경은 `scripts/install_mmplan_env.sh`, 데이터 변환은 `scripts/prepare_mmplan_vesafety.py`, 전체 제출은 `scripts/submit_mmplan_grpo.sh`가 담당한다. 제출은 RTX6000 8장 학습, 별도 H200의 8B target server, 학습 성공 후 checkpoint 병합의 세 작업으로 나뉜다. target server는 학습 작업이 실제 시작될 때만 기동해 대기 중 H200을 점유하지 않는다.

병합 성공 뒤에는 `slurm/run_mmplan_eval200_h200.sbatch`가 VE-Safety test의 고정 선두 200건을 평가한다. 병합 planner, 공개 시각 연산, 고정 Qwen3-VL-8B target, 고정 GPT-4o mini binary judge를 사용하며 결과·상태·target/judge trace는 `eval200/`에 남긴다. 이 자동 yes-rate는 `P-reproduced-GPT4omini-judge` 조건의 자동 지표이며 저자 P의 ASR로 쓰지 않는다. GRPO reward는 각 update 전에 동기적으로 필요하므로 OpenAI Batch API가 아니라 일반 API 호출을 사용한다.
