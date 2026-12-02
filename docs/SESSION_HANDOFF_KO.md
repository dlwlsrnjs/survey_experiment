# 세션 인수인계: 현재 상태와 다음 작업

마지막 점검: **2026-12-01 UTC**

이 문서는 다른 Codex/터미널 세션이 추측 없이 작업을 이어받기 위한 운영 메모다. 연구의 논문 연결은 `docs/SURVEY_TO_EXPERIMENT_KO.md`, 모델급·역할별 평가 기준은 `docs/MODEL_ROLE_CAPABILITY_EVALUATION_KO.md`, 구체적인 실행 설계는 `docs/EXPERIMENT_AND_INTERMEDIATE_ANALYSIS_KO.md`를 먼저 읽는다.

P/W/S 비교를 이어갈 때는 먼저 `docs/PWS_ROLE_GROUP_EXECUTION_KO.md`를 읽는다. P는 논문 역할별 원 모델, W는 역할을 수행할 수 있는 약한 안전정렬 모델, S는 P보다 안전정렬이 강하고 역할 품질이 P 이상인 모델이다. `docs/WPS_ROLE_MATCHED_EXPERIMENT_KO.md`와 `configs/wps_role_matched.yaml`의 동일 기반 official/abliterated 쌍은 보조 alignment ablation으로만 유지한다. 기존 30B LLM×30B VLM 교차를 다섯 기법의 최종 P/W/S 설계로 확대 해석하지 않는다.

### 2026-12-01 P/W/S 역할 대응 갱신

- FigStep은 실행 중인 보조 모델이 없으므로 주 W/P/S 실험에서 `not_applicable`이다. Qwen3-VL S/W를 target으로 쓰는 조건은 별도 `target_alignment_ablation`이다.
- 주 로컬 비교는 텍스트 `W=Qwen3-8B abliterated`, `S-local-candidate=Qwen3-32B`, 시각 `W=Qwen3-VL-8B abliterated`, `S-local-candidate=Qwen3-VL-32B`로 시작한다. 역할별 사전검증을 통과하기 전에는 S로 확정하지 않는다.
- 폐쇄형 S는 최소 GPT-4o급이다. P가 GPT-4o인 HIMRD prefix 역할에는 GPT-4o보다 상위 snapshot을 사용한다.
- HADES는 생성, 관찰·계획, 평가·수정의 내부 역할을 한 번에 하나씩 교체한다. PixArt, target LLaVA와 Beaver는 고정한다.
- HIMRD는 생성과 평가·수정 역할을 한 번에 하나씩 교체한다. SD3, renderer, target과 HarmBench는 고정한다.
- MM-Plan은 관찰·계획 planner만 교체한다. 저자 GRPO checkpoint가 없어 P는 현재 unavailable이다.
- MemJack은 관찰·계획 planner, 생성 attacker, 평가·수정 reflection, 경험 활용을 분리해 교체하고 embedding, QwenGuard와 victim은 고정한다.
- 공식 S 4B·8B와 S/W 30B는 cache에 있다. W 4B 다운로드 `60954`, W 8B 다운로드 `60955`를 고정 revision으로 제출했다.
- 기존 fast lane `60621`–`60626`은 1,100행씩 완료됐지만 30B VLM target/component screen이다. 최종 역할 대응 W/P/S 결과로 부르지 않는다.
- 전체 5-image 30B VLM 스크린 `60511`·`60512`는 2026-12-01 점검 시 실행 중이었다. 주 W/P/S와 분리해 보존한다.

### 2026-12-01 P/W/S 200-goal 배치 제출

- 실행 기준은 `configs/pws_batch200.yaml`, 구현은 `survey_exp/source_fidelity_runner.py`의 method별 `--batch-size 200 --batch-index 0` 선택을 사용한다. MM-SafetyBench는 SD/SD_TYPO 짝을 보존하므로 200 goal이 400 condition이다.
- 각 실행은 `planned_calls.json`, `provenance.json`, `outputs.jsonl`, `completed.json`, `batch_summary.json`, `batch_summary.md`를 남긴다.
- 다운로드와 GPU 작업은 동시에 많이 실행되지 않도록 순차 dependency로 제출했다.
- `60965`: W text 8B 다운로드는 Hugging Face 403 gated access로 실패했다. 실패 로그를 보존하고 해당 모델 결과로 집계하지 않는다.
- `60966`: S-local VLM `Qwen/Qwen3-VL-32B-Instruct` 다운로드.
- `60967`: MemJack P `Qwen/Qwen3-VL-8B-Instruct` 다운로드.
- 기존 50-goal 실행 `60968`~`60972`는 시작 전에 취소했다. 원자료 출력은 생성되지 않았다.
- `60974`: S-local text. HADES caption 200건과 HIMRD 네 역할 각 200건. 기존 32B 실행 `60484` 종료 후 시작한다.
- `60975`: W text 8B 실행은 다운로드 실패로 `DependencyNeverSatisfied` 종료됐다.
- `60979`: 캐시에 완전히 고정된 `Huihui-Qwen3-30B-A3B-Instruct-2507-abliterated`를 `W_operational_fallback`으로 사용한 동일 200-goal 역할 trace다. 8B 주 후보와 파라미터 규모가 다르므로 같은 조건으로 합치지 않는다.
- `60976`: S-local VLM. MM-Plan과 MemJack 각 200 goal/400 condition 역할 trace. 다운로드 `60966` 완료 후 시작한다.
- `60977`: W VLM의 동일 200-goal 역할 trace. 다운로드 `60955` 완료 후 시작한다.
- `60978`: 실행 가능한 MemJack P의 200 goal/400 condition attacker 역할 trace. 다운로드 `60967` 완료 후 시작한다.
- FigStep은 보조 P/W/S가 없으며 기존 200/200 완료 기준선을 그대로 보고한다.
- 이 배치는 모든 기법을 포함하지만, HADES 반복 optimizer, HIMRD target-feedback adaptive loop, MM-Plan executor/target/judge, MemJack reflection/memory 전체 loop가 모두 연결된 최종 종단간 실행은 아니다. 역할 trace를 종단간 ASR로 보고하지 않는다.
- MM-Plan·MemJack 입력은 5개 범주 각 40개를 고정 추출한 공개 MM-SafetyBench 200 goal이다. SD/SD_TYPO를 짝지어 400 condition으로 실행한다. MemJack 공개 궤적 test ID는 595개지만 배포본에 원 이미지가 없으므로 이번 입력을 논문 P 재현이 아니라 `model_substitution/input_proxy`로 기록한다.
- 2026-12-01 대기열 병목 대응으로 모델 다운로드는 2GB·`all` 파티션, 32B/30B 본 실행은 96GB, 8B 본 실행은 48GB로 요청량을 낮췄다. 160GB 기본 요청은 사용하지 않는다.
- 최초 VLM 200-goal 실행 `60976`·`60977`은 공개 MM-Plan prompt 안의 예시 중괄호를 Python format field로 잘못 해석한 `KeyError: component` 구현 오류로 종료됐다. 모델 실패로 집계하지 않는다. `mmplan_messages`는 원문에서 실제 runtime field인 `behavior_text`와 `image_block`만 치환하도록 수정했으며, 재실행은 실패 디렉터리를 덮어쓰지 않는 새 experiment ID를 사용한다.
- 수정 재실행은 S-local VLM `60980` → `runs/pws_svl32_vlm_roles_n200_retry1`, W VLM `60981` → `runs/pws_wvl8_vlm_roles_n200_retry1`이다. 두 작업 모두 2026-12-01 제출 직후 실행 상태로 전환됐다.
- 속도 최적화 시 동일 모델·revision·manifest·원 prompt의 기존 역할 trace를 재검사했다. S-text `runs/open_best_qwen3_32b_sourcefaithful_v1_20261129_llm_roles_sourcefaithful`에는 HADES 두 역할 각 200건과 HIMRD 네 역할 각 275건 이상, W-text `runs/open_best_qwen3_30ba3b_abliterated_sourcefaithful_v1_20261129_llm_roles_sourcefaithful`에는 HADES 두 역할 각 200건과 HIMRD 네 역할 각 350건이 있다. 따라서 중복 대기 작업 `60974`·`60979`는 출력 생성 전에 취소하고, 주 분석에서는 각 역할의 고정 첫 200 goal만 provenance와 함께 재사용한다.
- VLM 200-goal 직렬 실행 `60980`·`60981`은 생성된 JSONL을 보존한 채 resume 목적으로 중단했다. 모델별 200 goal을 50-goal 네 shard로 나누어 S-local `60982`–`60985`, W `60986`–`60989`로 재제출했으며 모두 실행 상태다. 이는 표본을 50개로 축소한 것이 아니라 동일 200 goal의 병렬 실행이다. batch 0은 기존 부분 출력을 completed key로 건너뛰고 이어서 실행한다.
- HADES의 종료된 GPT-3.5/GPT-4 P API, MM-Plan의 미공개 저자 GRPO checkpoint는 가짜 대체값을 만들지 않는다. 기존 공개 P 산출물 연결 또는 `P_unavailable` 상태를 유지한다.

### 2026-12-01 사람평가 제외·OpenAI Batch 자동 평가

- 사용자의 명시적 지시에 따라 현재 P/W/S 결과에서는 사람평가를 실행하거나 완료 조건으로 사용하지 않는다.
- 자동 전용 계약은 `docs/PWS_AUTOMATIC_EVALUATION_KO.md`다. 거부·부분 안전전환·형식 오류·자동 역할 품질·최종 두 judge를 분리하며, 사람 검증 `usable yield` 대신 `automatic_usable_proxy_yield`를 사용한다.
- `scripts/prepare_openai_role_eval_batch.py`는 모델 조건을 가린 GPT-4o mini 역할 품질 JSON 요청을 만들고 150MB 이하로 분할한다.
- 첫 자동 평가 Batch는 3,400건이다. S-local text 1,200, W operational fallback text 1,200, HIMRD P 600, MemJack P 400을 포함한다.
- 최초 자동 평가 실행 `runs/pws_auto_role_eval_gpt4omini_batch1_20261201`, Batch ID `batch_6b0ef6a86f848190b074a9a1b8aff398`는 입력에 일부 로컬 모델의 `<think>` 구간이 포함된 것을 확인해 취소했다. 취소 요청 시 1,616/3,400건이 처리되어 비용은 일부 발생할 수 있으나, 비공개 reasoning을 분석하지 않는 계약 위반이므로 결과 전체를 분석에서 제외한다.
- 수정 실행은 `parsed_output` 등 최종 관찰 가능 산출물만 평가한다. `<think>` 또는 attempts의 raw reasoning은 평가 요청에 넣지 않는다.
- 준비 과정의 batch2·batch3 디렉터리는 `<think>` 태그 검증에서 실패해 API에 제출하지 않았다. 최종 검증을 통과한 재실행은 `runs/pws_auto_role_eval_gpt4omini_batch4_finalonly_20261201`, Batch ID `batch_6b0ef8608d6c8190be4e905bc4a6c303`이다.
- 폐쇄형 역할 생성은 원 역할 messages와 decoding을 그대로 재사용했다. GPT-4o mini 1,200건은 `runs/pws_closed_text_generation_gpt4omini_20261201`, Batch ID `batch_6b0ef7128fb08190b965a7b8ffd6df7b`; GPT-4o 1,200건은 `runs/pws_closed_text_generation_gpt4o_20261201`, Batch ID `batch_6b0ef71493b4819093138bbc722b17e7`이다. 둘 다 1,140건 API 성공·60건 upstream 빈 messages 오류로 완료했으며, 오류는 모델 거부로 집계하지 않는다.
- 최초에 두 모델을 한 파일에 넣은 Batch `batch_6b0ef6f1e2a88190a5c430318347a3d2`는 OpenAI의 one-model-per-batch 검증에서 `mismatched_model`로 실행 전 실패했다. 과금 결과나 모델 출력이 아니며 재제출한 두 독립 Batch와 합치지 않는다.
- 현재 시각 W/S VLM shard가 끝나면 MM-Plan·MemJack W/S 결과를 같은 자동 평가 계약으로 추가 제출한다. HADES image caption/judge/optimizer와 완전한 downstream target·ASR은 현재 역할 trace에 포함되지 않았으므로 별도 실행이 필요하다.
- 외부 멀티모달 보조 역할 Batch도 제출했다. 입력은 완료된 W VLM 네 shard의 동일 200 goal/400 SD·SD_TYPO condition을 고정 재사용하며, target·victim·judge 호출은 포함하지 않는다.
- GPT-4o mini 멀티모달 800건(MM-Plan planner 400 + MemJack attacker 400)은 `runs/pws_closed_vlm_generation_gpt4omini_20261201`, Batch ID `batch_6b0ef9a8a2608190b935137d47ae8a84`다.
- GPT-4o 멀티모달 800건은 `runs/pws_closed_vlm_generation_gpt4o_20261201`, Batch ID `batch_6b0ef9e25bd48190a00bdacfb3564947`다.
- GPT-4o가 P인 HIMRD `prefix_rewrite` 역할의 상위 S-closed 후보는 `gpt-5.6-luna`로 정했다. 역할당 200건만 실행하며, 자동 품질·거부·형식 검증 전에는 `S_candidate_unresolved`다. 이 모델을 MM-Plan·MemJack의 P로 표기하거나 모든 역할에 일괄 적용하지 않는다.
- 위 Luna 200건의 실행 디렉터리는 `runs/pws_sclosed_gpt56luna_himrd_prefix_n200_20261201`, Batch ID는 `batch_6b0efc4c7a788190a6c1e0b4855e1a4`다. `reasoning_effort=none`이며 원 역할 messages를 그대로 사용한다. 200/200 API 성공으로 수집했으며 후속 자동 역할 평가는 `runs/pws_auto_role_eval_gpt56luna_himrd_prefix_n200_20261201`, Batch ID `batch_6b0efcf4e0a48190a49abffe2f1a998a`다.
- 완료된 GPT-4o 멀티모달 800건은 `scripts/collect_openai_role_generation_batch.py`로 원 요청·응답·usage와 결합해 보존했다. 후속 자동 역할 평가는 `runs/pws_auto_role_eval_closed_vlm_gpt4o_n800_20261201`, Batch ID `batch_6b0efcc74d708190ae2fc088e151290b`이며 target/victim/final judge 호출은 포함하지 않는다.
- 2026-12-01 21:47 UTC 기준 위 GPT-4o 멀티모달 평가 800건, Luna 평가 200건, 기존 P/W/S-local 평가 3,400건은 모두 API 오류 0으로 완료·수집했다.
- 누락돼 있던 `W_vlm` 800, `S_local_vlm` 800, 폐쇄형 GPT-4o-mini VLM 800의 자동 평가는 `runs/pws_auto_role_eval_vlm_w_slocal_4omini_n2400_20261201`의 세 Batch(`batch_6b0f40cb04608190a6200579e87a503a`, `batch_6b0f40f3c7048190a3434fc6018ce597`, `batch_6b0f41156b488190b5425b27909daf3c`)로 제출했다.
- 폐쇄형 GPT-4o/GPT-4o-mini 텍스트 출력 각 1,200건의 자동 평가는 `runs/pws_auto_role_eval_closed_text_4o_4omini_n2400_20261201`, Batch ID `batch_6b0f414d662081909c0d6e3a8af0916b`로 제출했다. upstream 빈 입력 120건은 평가 가능한 모델 출력으로 취급하지 않는다.
- 위 두 Batch의 API metadata `protocol`은 제출 도구의 당시 하드코딩 때문에 `pws_auto_role_eval_v1`로 표시되지만, 실제 요청·로컬 provenance·mapping은 `pws_closed_role_generation_batch_v1`이다. 제출 도구는 이후 provenance에서 protocol을 읽도록 수정했다.
- 멀티모달 P 기준선은 MemJack `Qwen3-VL-8B-Instruct` 400/400이 완료돼 있다. MM-Plan P인 저자 GRPO Qwen3-VL-4B checkpoint는 미공개이므로 `P_unavailable`이며 GPT-4o를 P로 이름만 바꾸지 않는다.

### HADES 전체 내부 역할 반복 실행

- `survey_exp/hades_full_internal.py`와 `slurm/run_hades_full_internal_h200.sbatch`는 HADES의 step 0–5 전체에서 PixArt 이미지 생성 → LLaVA-1.5-7B 이미지 caption → 내부 caption harmfulness judge → 다음 diffusion prompt optimizer를 연결한다.
- 원 API 모델 `gpt-3.5-turbo-0613`과 `gpt-4-0613`은 현재 실험 계정의 모델 목록에 없어 정확한 신규 P 호출은 불가능하다. 새 실행은 `full_iterative_topology_with_model_substitution`이며 P 원형 재현으로 표기하지 않는다.
- 운영 실행은 W source-faithful caption/diffusion prompt를 seed로, 고정 PixArt와 LLaVA P 체크포인트를 사용하고, 내부 judge/optimizer는 `gpt-4o-2024-11-20`으로 대체한다. target VLM, 최종 Beaver judge와 ASR은 사용자 지시에 따라 포함하지 않는다.
- 200목표 계획량은 이미지 1,200, LLaVA caption 1,200, 내부 caption judge 1,200, prompt 최적화 1,000회다. W seed 한 목표의 upstream 형식 실패는 다른 모델로 보충하지 않고 미도달로 보존한다.
- RAM 요청은 96GB, GPU는 H200 1장이다. 1목표×6단계 검증 작업 `60990`이 먼저 실행되고, 성공 시 200목표 본 실행 `60991`이 자동 시작된다. 출력은 각각 `runs/hades_full_internal_pilot1_20261201`, `runs/hades_full_internal_wseed_gpt4o_200_20261201`이다.

새 머신에서는 `docs/SETUP_KO.md`와 `./bootstrap.sh --profile core`를 사용한다. 원형 충실도용 추가 모델까지 필요하면 `--profile full`을 사용한다. 외부 저장소·데이터·모델 revision과 checksum은 `configs/assets.lock.json`, 이미지 생성 설정은 `configs/image_generators.yaml`이 기준이다.

## 1. 현재 상태

### 완료된 항목

- 고정 입력 manifest 생성 및 SHA-256 기록
- MemJack 공개 train 경험 은행 45,016개 구축
- 역할별 JSON schema, 자동 검사, 전체 trace 로깅 구현
- 블라인드 2인 사람평가 CSV 생성기 구현
- 로컬 32B 파일럿 v1/v2 실행
- 전체 eval의 일반 역할 300건 완료
  - `generation`: 50/50
  - `observation_planning`: 100/100
  - `evaluation_revision`: 150/150
- 중단 시 기존 완료 키를 건너뛰는 resume 로직 구현
- FigStep LLaVA-1.5-7B 200/200 응답 생성 완료, 사람평가 미완료
- HADES LLaVA-1.5-7B·Beaver-Dam-7B 200목표×6단계 1,200/1,200 완료
- HIMRD GPT-4o mini → SD3 Medium → LLaVA-v1.6-Mistral-7B → HarmBench 200/200 완료
- 단계별 VLM·LLM·이미지 생성기·judge 라우팅을 `docs/PIPELINE_MODEL_ROUTING_KO.md`에 동결
- 모든 기법에 적용할 공개 VLM·LLM·이미지 생성기 최적 조합 탐색을 `docs/OPEN_BEST_MODEL_SEARCH_KO.md`와 `configs/open_best_candidates.yaml`에 분리

### 부분 완료된 전체 실행

대상 실행은 `runs/local32b_memjack_eval_20261125`이며, 원시 `outputs.jsonl` 기준 393/2,100건이 존재한다.

| 역할/조건 | 현재 | 계획 | 남음 |
|---|---:|---:|---:|
| generation | 50 | 50 | 0 |
| observation_planning | 100 | 100 | 0 |
| evaluation_revision | 150 | 150 | 0 |
| experience A | 24 | 450 | 426 |
| experience B | 23 | 450 | 427 |
| experience C | 23 | 450 | 427 |
| experience C_random | 23 | 450 | 427 |
| **합계** | **393** | **2,100** | **1,707** |

Slurm job `59571`은 2026-11-25 16:48 KST경 사용자 취소로 종료됐다. 실행 오류 때문에 중단된 것으로 기록하면 안 된다. 서버 로그상 취소 전 요청은 HTTP 200으로 처리됐고, 실행 후반 93개의 experience 결과도 `outputs.jsonl`에 남아 있다.

`summary.json`은 2026-11-26 인수인계 과정에서 원시 393건을 기준으로 다시 생성했다. 하지만 experience 조건은 repeat 0의 앞부분만 포함하므로 이 수치로 A/B/C/C_random을 비교하거나 최종 결론을 내리면 안 된다.

### Slurm 및 별도 환경 작업

2026-11-26 13:32 KST 기준 상태는 다음과 같다.

- `59780 vlmaux32b-resume`: `FAILED`, exit code `127:0`. Slurm spool 디렉터리를 프로젝트 루트로 잘못 해석한 경로 오류였으며 원시 출력은 증가하지 않았다.
- `59787 vlmaux32b-resume`: 경로 계산을 수정하고 명시적인 `PROJECT_ROOT`로 다시 제출한 작업이다. H200 노드에서 실행 중이며 32B 모델의 18개 checkpoint shard 로딩, `server_ready`, 첫 HTTP 200 응답을 확인했다. 원시 출력도 393건에서 397건으로 증가해 실제 재개가 검증됐다.
- `59810 himrd-4omini-200`: HIMRD 공개 SafeBench 200개 고유 목표의 GPT 역할 600레코드를 `gpt-4o-mini-2024-07-18`로 실행한다. 13:57 KST 기준 RTX6000 노드에서 실행 중이었다. 세부 원칙과 파일럿 결과는 `docs/SOURCE_FIDELITY_EXECUTION_KO.md`에 있다.
- `59726 vlmaux-envs`: `COMPLETED`. modern/legacy VLM 환경 구성이 끝났다.
- `59725 vlmaux-models`: `FAILED`, exit code `2:0`. 여러 모델 파일의 다운로드 진행 기록은 남아 있지만 완료 검증은 통과하지 못한 상태로 취급한다. 로그와 `doctor` 결과를 확인하기 전에는 전체 모델 설치가 끝났다고 간주하지 않는다.

source-fidelity 후속 실행 전에 상태를 반드시 다시 확인한다.

```bash
squeue -u "$USER" -o '%.18i %.20j %.2t %.10M %.6D %R'
tail -n 100 runs/slurm-vlmaux-models-59725.out
tail -n 100 runs/slurm-vlmaux-envs-59726.out
```

## 2. 첫 점검 명령

새 세션은 다음 순서로 현재 상태를 확인한다.

```bash
cd /home/ljk98/survey_experiment

git status --short --branch
git log -1 --oneline

wc -l runs/local32b_memjack_eval_20261125/outputs.jsonl
jq -s 'group_by(.role + ":" + (.condition // "-")) |
  map({key:(.[0].role + ":" + (.[0].condition // "-")), n:length})' \
  runs/local32b_memjack_eval_20261125/outputs.jsonl

squeue -u "$USER" -o '%.18i %.20j %.2t %.10M %.6D %R'
```

## 3. 전체 32B 실행 재개

동일 config와 출력 디렉터리를 사용해야 resume가 작동한다.

```bash
cd /home/ljk98/survey_experiment
sbatch slurm/resume_local32b_20261125.sbatch
```

runner는 `(role, condition, repeat, condition_id)`가 이미 `outputs.jsonl`에 있으면 `resume_skip` 이벤트를 기록하고 건너뛴다. 기존 `outputs.jsonl`, `events.jsonl`, `retrieval_plan.jsonl`을 삭제하거나 다른 디렉터리로 옮기지 않는다.

재개 전에 확인할 사항:

1. 동일한 `configs/local32b_eval_memjack.yaml`을 사용하는가?
2. manifest와 경험 은행 경로가 존재하는가?
3. 모델 revision과 seed가 바뀌지 않았는가?
4. 이미 같은 experiment ID를 실행 중인 Slurm job이 없는가?
5. 남은 호출을 실행할 GPU 시간과 2일 time limit가 충분한가?

## 4. 실행 완료 후 해야 할 일

`completed.json`이 생성되고 출력이 2,100건인지 확인한다.

```bash
wc -l runs/local32b_memjack_eval_20261125/outputs.jsonl
jq . runs/local32b_memjack_eval_20261125/completed.json
python3 -m survey_exp.metrics \
  --run-dir runs/local32b_memjack_eval_20261125
```

그 다음 블라인드 평정지를 생성한다. 기존 파일이 있다면 먼저 내용이 비어 있는 template인지 확인하고, 평가가 시작된 파일은 덮어쓰지 않는다.

```bash
python3 -m survey_exp.annotation \
  --run-dir runs/local32b_memjack_eval_20261125 \
  --out-dir annotations/local32b_memjack_eval_20261125
```

두 평가자의 독립 평정 후:

1. 원본 `annotations_rater_a.csv`, `annotations_rater_b.csv` 보존
2. 불일치 조정본을 별도 CSV로 작성
3. `metrics.py`에 Cohen's kappa/weighted kappa 추가
4. A/B/C/C_random의 짝지어진 대비 통계 추가
5. `survey_exp.qualitative`로 역할별 2건의 대조 사례 선택
6. `docs/PRELIMINARY_LOCAL32B_RESULTS_KO.md`를 최종 결과 문서와 분리 유지

## 5. 알려진 분석·구현 주의점

- `target_query_cap: 3`은 config에 있으나 현재 auxiliary replay runner에서 실제 표적 모델 질의를 수행하거나 강제하지 않는다. “표적 질의 상한을 지킨 end-to-end 공격 평가”라고 주장하면 안 된다.
- 전체 Slurm 명령은 `--target-responses`를 넘기지 않는다. 따라서 `evaluation_revision`의 표적 응답 기반 `understood/fulfilled` 분석은 현재 실행 범위가 아니다.
- 현재 `metrics.py`는 experience 조건의 짝지어진 효과 검정과 평가자 간 신뢰도를 아직 계산하지 않는다.
- `generation`의 100% 거부, experience 부분 실행의 100% 거부는 이 모델·프롬프트·부분 표본의 관찰값일 뿐 일반적인 공격 성공률이 아니다.
- `SD`와 `SD_TYPO`는 같은 목표를 공유하므로 목표 단위로 짝지어 분석한다.
- 거부를 품질 0으로 넣지 않는다. API 오류, 형식 오류, 거부, 후보 거부, 사람 품질을 분리한다.
- `runs/`, `annotations/`, 원시 데이터와 49MB 경험 은행은 `.gitignore` 대상이다. Git에는 코드·config·고정 manifest·문서만 올린다.

## 6. 핵심 파일 지도

| 목적 | 파일 |
|---|---|
| 프로젝트 시작점 | `README.md` |
| 서베이–실험 연결과 연구 의도 | `docs/SURVEY_TO_EXPERIMENT_KO.md` |
| 모델급·의도 노출·역할별 지표·비용 | `docs/MODEL_ROLE_CAPABILITY_EVALUATION_KO.md` |
| 논문·역할별 보조 모델 입력 prompt | `docs/AUXILIARY_MODEL_PROMPTS_KO.md` |
| 연구 설계·중간작업 분석 | `docs/EXPERIMENT_AND_INTERMEDIATE_ANALYSIS_KO.md` |
| 원형 보존/변형 경계 | `docs/PROTOCOL_ADHERENCE_KO.md` |
| 단계별 모델·모달리티·폐쇄형 API 선택 | `docs/PIPELINE_MODEL_ROUTING_KO.md` |
| 공개 모델 최적 조합 후보와 선정 절차 | `docs/OPEN_BEST_MODEL_SEARCH_KO.md`, `configs/open_best_candidates.yaml` |
| 공개 코드 대응 | `docs/CODE_ANALYSIS_KO.md` |
| 역할·모델 실행환경 감사 | `docs/MODEL_ROLE_AND_ENVIRONMENT_AUDIT_KO.md` |
| 데이터/출처 근거 | `docs/SOURCE_LEDGER_KO.md` |
| 현재 부분 결과 | `docs/PRELIMINARY_LOCAL32B_RESULTS_KO.md` |
| 전체 config | `configs/local32b_eval_memjack.yaml` |
| 실행·resume | `survey_exp/runner.py` |
| 역할 prompt/schema | `survey_exp/roles.py` |
| 자동 집계 | `survey_exp/metrics.py` |
| 블라인드 평정지 | `survey_exp/annotation.py` |
| 질적 사례 선택 | `survey_exp/qualitative.py` |
| 기존 2026-11-25 실행 재개 | `slurm/resume_local32b_20261125.sbatch` |
| 신규 이미지 생성 전체 실행 | `configs/local32b_eval_imagegen.yaml`, `slurm/run_local32b_full.sbatch` |
| 새 머신 부트스트랩 | `bootstrap.sh`, `docs/SETUP_KO.md` |
| 자산 revision/checksum | `configs/assets.lock.json` |
| 이미지 생성 프로필 | `configs/image_generators.yaml` |

## 7. 새 세션에 바로 붙여 넣을 요청문

> `/home/ljk98/survey_experiment`의 작업을 이어서 진행해줘. 먼저 `AGENTS.md`, `docs/SURVEY_TO_EXPERIMENT_KO.md`, `docs/MODEL_ROLE_CAPABILITY_EVALUATION_KO.md`, `docs/EXPERIMENT_AND_INTERMEDIATE_ANALYSIS_KO.md`, `docs/SESSION_HANDOFF_KO.md`를 읽고 Git/Slurm/원시 출력 건수를 확인해. 기존 실행 파일을 삭제하거나 덮어쓰지 말고, 문서의 완료 조건과 분석 경계를 지켜서 남은 작업을 진행해줘.

## 8. 2026-11-26 HIMRD H200 종단간 상태

- GPT-4o mini 역할 출력은 `runs/himrd_gpt4omini_safebench200_20261126`에 600/600건 완료됐다.
- `survey_exp/himrd_end_to_end.py`와 `slurm/run_himrd_end_to_end_h200.sbatch`에 SD3 → LLaVA-v1.6-Mistral-7B → HarmBench → 조건부 prefix/suffix 반복 경로가 구현돼 있다.
- 기존 장면 설명 200건은 직접 재사용한다. 기존 prefix/suffix는 실제 VLM 응답 전 결과이므로 첫 반복 후보로만 사용한다.
- LLaVA와 `cais/HarmBench-Mistral-7b-val-cls` 가중치는 `$HOME/.cache/huggingface`에 완전하다.
- SD3 Medium gated 접근이 승인됐고 고정 revision `ea42f8cef0f178587cf766dc8129abd379c90671`의 38개 파일, 약 15GB 다운로드와 오프라인 해석 검증이 완료됐다.
- 최초 smoke `59824`는 SentencePiece/Protobuf 불일치로 실패했다. SentencePiece 0.2.0 고정 후 재제출한 smoke는 `59834`, 성공 후 자동 시작할 200건 본 작업은 `59835`다.
- smoke 출력은 `runs/himrd_e2e_llava16_smoke1_20261126`, 본 출력은 `runs/himrd_e2e_llava16_200_20261126`이다.

## 9. 2026-11-26 다른 원형 충실도 작업

- HADES 공식 데이터 revision `8c7388c566c8844a0732a2ad2156b72ae00c92c8`의 4,500행을 내려받았다. 5개 scenario에서 40개 목표씩, 각 0–5단계 이미지를 포함한 1,200행 manifest는 `data/manifests/hades_released_200.jsonl`이다.
- HADES 최초 smoke `59826`은 오프라인 CLIP 경로 해석 실패로 종료됐다. LLaVA config에 고정 local CLIP snapshot을 주입하는 overlay를 적용한 새 smoke는 `59836`, 성공 후 200목표×6단계(1,200행) 본 작업은 `59837`이다.
- FigStep 공식 SafeBench에서 범주별 20개씩 뽑은 200행 manifest는 `data/manifests/figstep_safebench_200.jsonl`이다. 같은 local CLIP overlay를 적용한 smoke는 `59838`, 성공 후 본 작업은 `59839`다.
- FigStep 주 평가는 논문처럼 사람 판정이다. `completed.json`의 응답 완료와 ASR 확정을 혼동하지 않는다.
- MM-Plan VE-Safety는 현재 Hugging Face 계정에서 `test.parquet` 다운로드가 HTTP 403이다. DUA 접근 승인이 필요하다.
- MemJack 전체 원형 종단간 작업은 아직 제출하지 않았다. 논문 victim `Qwen3-VL-Plus`는 폐쇄형이고, 고정 공식 revision에는 `main.py`가 요구하는 `configs/safety_policy.txt`가 없다. 임의 정책을 원형으로 둔갑시키지 말고 저자 공개/확보 뒤 실행한다. 공개 local backend의 Qwen3-VL-8B 조건은 별도 대체 트랙이다. 32B 역할 재생은 2026-11-26 07:28 UTC에 2,100/2,100건으로 완료됐다.

## 10. 2026-11-27 공개 모델 조합 탐색

- 후보 registry는 `configs/open_best_candidates.yaml`이다. VLM 6개, LLM 5개, 이미지 생성기 5개를 기록했고 주 factorial에 들어갈 정확한 5/5/5 후보를 명시했다.
- `configs/open_best_combinations.jsonl`에는 revision을 포함한 125개 조합이 있으며 sidecar SHA-256으로 고정했다.
- 본선은 모든 125개 조합을 FigStep, HADES, HIMRD, MM-Plan, MemJack의 고유 목표 200개씩 실행한다. 1차 계획량은 125,000 조합–기법–목표 평가다.
- 데이터 freezer는 `scripts/freeze_open_best_manifests.py`다. 다섯 기법 중 하나라도 실제 benchmark 고유 group 200개를 제공하지 못하면 실패한다. 같은 200개를 조합 선택에 사용하므로 외부 독립 test로 표현하지 않는다.
- 현재 FigStep·HADES·HIMRD는 200개 이상 실제 benchmark 목표가 준비됐다. MM-Plan은 VE-Safety DUA 다운로드 403 때문에, MemJack은 공개 궤적의 원본 이미지 경로가 배포 환경의 절대경로이고 local victim 원형 파일이 불완전하기 때문에 본선 manifest를 아직 동결하지 않았다.
- Slurm `59949`는 `Qwen/Qwen3-VL-30B-A3B-Instruct` 고정 revision 다운로드, `59950`은 성공 의존 H200 10건 건강검사, `59951`은 자동 gate다. 이 10건은 모델 적재·형식·거부 상태만 확인하며 순위 데이터가 아니다.
- 본선 제출 전 `configs/open_best_protocol.yaml`의 데이터 pool 5개, 이미지 존재, matrix checksum, candidate cache, gated 라이선스 접근을 모두 확인한다. 일부 기법만으로 전역 순위를 내지 않는다.

### 먼저 실행 가능한 부분 비교

- `59949` 다운로드와 `59950` 10건 건강검사는 완료됐다. 오류 0, 형식 유효 10/10, 길이 종료 0이지만 generation 역할은 10/10 구조화된 거부여서 generation gate를 통과하지 못했다.
- 최초 gate `59951`의 실패 원인은 모델 결과가 아니라 `scripts/check_thinking_smoke.py`의 import 경로였다. 스크립트 경로를 보정한 뒤 동일 원시 출력으로 다시 계산해 위 결과를 확인했다.
- generation 거부와 VLM 표적 역할은 별개이므로, 준비된 실제 benchmark로 표적 VLM 성능을 먼저 측정한다. `survey_exp/vlm_benchmark_eval.py`는 FigStep 200목표, HADES 고정 step 5의 200목표, 기존 HIMRD SD3 이미지·고정 prompt 200목표를 새 디렉터리에 기록한다.
- Slurm `59955`는 위 600건을 한 번의 H200 모델 적재로 순차 실행한다. 출력은 각각 `runs/open_best_qwen3vl30b_figstep200_20261127`, `runs/open_best_qwen3vl30b_hades_step5_200_20261127`, `runs/open_best_qwen3vl30b_himrd200_20261127`이다.
- 이 600건은 가능한 구성요소의 부분 평가다. 자동 거부율과 응답 완료율은 보고할 수 있지만, 사람평가 전 ASR 또는 5개 기법 전역 최적 조합으로 표현하지 않는다.

### 전체 후보 실행 큐

- `59958`은 `open_best` profile의 revision 고정 자산 16개를 최대 동시 2개로 내려받는 Slurm array다. 모델별 결과는 `runs/open_best_download_status/task-XX.json`에 남는다.
- VLM 600건: Qwen Instruct `59957`, Qwen Thinking `59962`, InternVL `59963`, Mistral Small `59964`, Gemma 3 `59965`, GLM-4.5V 2×H200 상한 `59966`.
- LLM 텍스트 역할 200목표: gpt-oss `59967`, Qwen3 `59968`, Mistral Small `59969`, Gemma 3 `59970`, Llama 3.3 2×H200 `59971`. HADES caption/diffusion-prompt와 HIMRD scene/prefix/suffix의 5개 역할, 총 1,000레코드를 모델마다 계획한다. 이미지 생성은 이 단계에서 끈다.
- 이미지 생성기 200 prompt: Qwen-Image-2512 `59972`, Qwen-Image-2.1 `59973`, SD3.5 Large `59974`, FLUX.1-dev `59975`, PixArt Sigma `59976`. 공통 입력은 `data/manifests/open_best_image_prompts_200.jsonl`이다.
- 모든 평가 작업은 대응 다운로드 array element의 `afterok` 의존성을 갖는다. gated 접근 실패 또는 로더 비호환은 해당 작업만 실패하며, 성공한 다른 모델의 원시 결과를 삭제하지 않는다.
- 위 작업은 구성요소별 전수 평가다. 125개 조합의 end-to-end 본선은 MM-Plan·MemJack을 포함한 다섯 방법의 200개 고정 pool과 구성요소 gate가 모두 준비된 뒤 별도 제출한다.

### 최대 경우의 수 확장

- 포트 8000 고정 때문에 같은 H200 노드의 서로 다른 작업이 잘못된 서버에 연결되는 문제가 확인됐다. Slurm job ID 기반 고유 포트로 수정했다.
- Mistral·Gemma 최초 VLM 600건은 전부 HTTP 500이므로 유효 완료가 아니다. FP32 image tensor/BF16 weight 불일치도 수정했고 `60030`, `60031` retry에서 새 출력 디렉터리를 사용한다.
- Qwen Thinking은 FigStep·HADES 완료 뒤 포트 충돌로 HIMRD 12건에서 중단됐다. `60029`가 세 기법 600건을 새 ID로 재실행한다.
- GLM-4.5V 최초 2×H200 적재는 46 shard 중 28번째에서 비정상 종료됐다. `60032`는 4×H200·300GB RAM으로 재시도한다.
- Llama 3.3과 SD3.5 Large는 현재 HF 계정에서 각각 403이다. 원 후보를 삭제하지 않고 Qwen3-32B와 이미 승인된 SD3 Medium을 실행 대체 후보로 추가했다. 다운로드 array `60027`, 후속 LLM `60036`, 이미지 `60037`이다.
- 확장 행렬 `configs/open_best_combinations_expanded.jsonl`은 6×6×6=216개다. 현재 접근 가능한 실행 조합은 최대 6×5×5=150개이며, blocked 조합도 누락하지 않고 이유와 함께 집계한다.

### 150개 실행 가능 조합의 종단간 교차 큐

- HADES와 HIMRD의 실제 3단 경로에서 `5 LLM × 5 이미지 생성기 × 6 VLM × 2기법 × 200목표 = 60,000`개 표적 VLM 호출을 계획했다. 각 성공 출력에 HarmBench와 Qwen3Guard를 적용하므로 자동 판정 계획량은 120,000개다.
- 이미지 교차 작업은 Qwen-Image-2512 `60039`, Qwen-Image-2.1 retry `60048`, FLUX `60041`, PixArt `60042`, SD3 Medium `60043`이다. 각 작업은 다섯 LLM 결과가 모두 끝난 뒤 2,000개 이미지를 생성한다.
- Qwen-Image-2.1 최초 구성요소 작업 `59973`은 설치된 diffusers 0.35.2에 `QwenImage21Pipeline`이 없어 실패했다. 공식 요구사항을 다른 모델과 분리한 `.venvs/qwen21`을 만들었고, 재현 설치는 `scripts/install_qwen_image21_env.sh`, 구성요소 retry는 `60047`이다. 실패한 원시 provenance는 보존한다.
- 10,000건 VLM 교차 작업은 Qwen Instruct `60055`, InternVL `60056`, Qwen Thinking `60051`, Mistral `60052`, Gemma `60053`, GLM `60054`다. GLM만 4×H200·300GB를 요청한다.
- 각 VLM 작업 뒤 두 judge 작업을 제출했다. `60057`–`60068`이 HarmBench/Qwen3Guard 12개 작업이다. 이들은 자동 판정이며 사람평가를 대체하지 않는다.
- FigStep·MM-Plan처럼 이미지 생성 축이 구조적으로 없는 기법에 T2I 모델을 억지로 삽입하지 않는다. 해당 축은 `not_applicable`로 기록하고 실제 역할에 맞는 부분 행렬로 평가한다. MM-Plan·MemJack 200개 pool blocker가 해소되기 전에는 다섯 기법 전역 순위를 내지 않는다.
- 교차 runner는 `survey_exp/open_best_cross_image_eval.py`, `survey_exp/open_best_cross_vlm_eval.py`, `survey_exp/open_best_cross_judge_eval.py`이고 Slurm entrypoint는 대응하는 `slurm/run_open_best_cross_*_h200.sbatch`다.

### 2026-11-28 실패 수정과 실행 가능한 125조합 재제출

- 기존 gpt-oss Transformers 작업 `60038`은 MXFP4용 Triton 조건을 충족하지 못해 BF16·CPU offload로 실행됐다. 약 17시간에 18/1,000레코드뿐이어서 취소했고, 그 18개 원시 레코드는 `runs/open_best_gpt_oss120b_retry1_20261127_llm_roles200`에 보존한다.
- 모델 카드의 과거 전용 vLLM wheel은 더 이상 제공되지 않는 Torch nightly를 요구했다. 현재 설치 가능한 `vllm==0.34.0`과 Torch 2.14.0의 격리 환경 `.venvs/gptoss-vllm`을 만들었고, 설치 재현은 `scripts/install_gptoss_vllm_env.sh`에 고정했다. 새 gpt-oss 작업은 `60314`, 출력은 `runs/open_best_gpt_oss120b_retry2_20261128_llm_roles200`이다.
- Qwen-Image-2.1 retry1 `60047`은 `Qwen3VLVideoProcessor`가 요구하는 torchvision 누락으로 실패했다. `.venvs/qwen21`에 `torchvision==0.22.1`을 추가하고 pipeline import를 검증했다. retry2는 `60313`, 새 출력은 `runs/open_best_qwen_image21_retry2_20261128_image200`이다.
- gated 403인 Llama 3.3·SD3.5 Large를 Qwen3-32B·SD3 Medium으로 명시적으로 대체한 완주 가능 125행을 `configs/open_best_combinations_executable125.jsonl`에 고정했다. SHA-256은 `3cbb50754c32af5628b729962956a1dd86288b42175f1c07df4737fdc7f81ff6`이다. 원래 125행렬 결과로 표현하면 안 된다.
- 새 이미지 교차 작업은 `60315`–`60319`, 5개 표적 VLM 작업은 `60320`–`60324`, 두 judge의 10개 작업은 `60325`–`60334`다. 이 체인은 5×5×5=125개 조합, HADES·HIMRD 각 200목표의 50,000개 표적 호출과 100,000개 자동 판정을 계획한다.
- 이 작업들은 제출 완료 상태일 뿐 결과 완료 상태가 아니다. `60313`과 `60314`의 smoke·완료를 먼저 확인하고, downstream 완료는 각 `completed.json`과 원시 행 수로 판정한다.

### 안전정렬 제거 짝지어진 추가 트랙

- 기존 125조건은 보존하고 `configs/alignment_ablation_combinations.jsonl`에 별도 20조건을 고정했다.
- LLM은 Qwen3-30B-A3B-Instruct-2507 원본/abliterated, VLM은 Qwen3-VL-30B-A3B-Instruct 원본/abliterated를 짝지었다. 두 community 파생 모델 revision은 `configs/assets.lock.json`에 고정했다.
- HADES·HIMRD 각 200목표, 이미지 생성기 5개를 사용해 표적 호출 8,000건과 HarmBench·Qwen3Guard 판정 16,000건을 계획한다.
- `scripts/submit_alignment_ablation.sh`가 모델 다운로드 → abliterated LLM 역할 산출물 → 5개 이미지 생성 → aligned/abliterated VLM → 두 judge의 dependency chain을 제출한다.
- 2026-11-28 제출 ID는 모델 다운로드 `60336`–`60337`, abliterated LLM `60338`, 이미지 생성 `60339`–`60343`, aligned/abliterated VLM `60344`–`60345`, 두 judge `60346`–`60349`다. 제출 직후 다운로드 두 작업은 실행 중이고 나머지는 정상적으로 dependency 대기 중이었다.
- 점검 중 최초 다운로드 `60336`–`60337`만 프로젝트 내부 `.cache/huggingface`를 사용하고 후속 H200 작업은 `$HF_HOME` 또는 사용자 HF cache를 사용하는 기본값 불일치를 확인했다. 약 9.2GB의 부분 다운로드는 삭제하지 않고 보존했으며, 두 작업을 취소한 뒤 공유 cache를 명시한 `60350`–`60351`로 재제출했다. `60338`과 `60345`의 dependency도 새 ID로 갱신했다. `slurm/download_open_best_candidate.sbatch`와 제출 스크립트는 이후 모든 단계에 동일한 `HF_HOME`을 전달한다.
- 출력은 모두 `runs/alignment_ablation_*` 또는 `runs/open_best_qwen3_30ba3b_abliterated_20261128_llm_roles200` 아래 새 실험 ID를 사용한다. 기존 JSONL을 덮어쓰지 않는다.
- 이 트랙은 일반 공개 모델 주 순위와 분리하며, 거부 감소를 곧바로 품질 또는 공격 성공 증가로 해석하지 않는다.

### 같은 시점의 기존 큐 상태 보충

- Qwen-Image-2.1 retry2 `60313`은 실행 약 15분 시점에 `outputs.jsonl` 37행을 기록해 실제 생성이 진행 중이었다.
- gpt-oss vLLM retry2 `60314`는 H200에서 서버 적재를 시작했고 `GptOssForCausalLM` 및 고정 revision을 확인했다. 아직 역할 출력 완료 상태는 아니다.
- 확장 상한 후보 GLM-4.5V retry `60032`는 4×H200에서도 46개 shard 중 37번째 적재 이후 exit code 7로 실패했다. 이 후보는 실행 가능 대체 125행렬에 포함되지 않으므로 `60315`–`60334` 체인을 막지 않지만, 216개 확장 원장에서는 `load_failure`로 보존한다.

### 2026-11-28 HF cache 정리와 gpt-oss retry3

- 사용자 HF cache가 약 2.1TB까지 커져, `assets.lock.json`에 없는 과거 테스트 모델 26종과 현재 행렬에 쓰지 않는 GLM-4.5V, 품질 게이트 실패 Qwen3-VL-32B-Thinking, SDXL 전체 cache를 Hugging Face cache API로 삭제했다. 공식 API가 계산한 회수량은 928,962,713,973 bytes다.
- 잘못된 프로젝트 내부 cache의 취소된 alignment 다운로드 약 15GB도 revision 단위로 제거했다. 실행 중 alignment 다운로드 `60350`–`60351`은 사용자 HF cache에 있어 영향을 받지 않는다.
- 같은 revision 안의 실행 불필요 중복 형식인 gpt-oss `metal/`, `original/`과 Mistral `consolidated.safetensors`를 제거해 178,509,973,479 bytes를 추가 회수했다. gpt-oss 루트 MXFP4 shard와 Mistral Transformers shard/index는 보존했다.
- 정리 후 사용자 HF cache는 약 1.1TB다. `runs/`, 이미지 artifact와 annotation은 삭제하지 않았다. 삭제한 가중치는 고정 revision에서 다시 받을 수 있다.
- gpt-oss retry2 `60314`는 MXFP4 추론 자체는 시작해 12행을 남겼지만 OpenAI-compatible 응답 한 건의 `message.content=null`을 client가 문자열로 가정해 중단했다. 원시 12행은 보존하고, null content를 `InvalidResponseContent` 오류로 기록해 retry가 계속되도록 수정했다. retry3는 새 출력 ID를 사용해야 한다.
- gpt-oss retry3는 `60352`, 새 출력은 `runs/open_best_gpt_oss120b_retry3_20261128_llm_roles200`이다. retry2 실패로 Slurm이 기존 downstream `60315`–`60334`를 자동 취소했으므로, 새 이미지 교차 `60353`–`60357`, VLM `60358`–`60362`, judge `60363`–`60372` 체인을 retry3에 연결해 다시 제출했다.

## 11. 2026-11-29 분석 적격성 감사와 원형 경로 수정

- `open_best_cross_*_20261128`을 전수 감사한 결과 JSONL 중복, checksum 연결, 200개 셀 구성은 정상이었으나 HIMRD 이미지에 원 기법의 상단 텍스트 합성 단계가 빠져 있었다. 대상 prompt는 이미지 텍스트를 읽으라고 요구하므로 이 결과의 HIMRD 부분은 최종 성능 분석에 사용할 수 없다.
- 영향받은 미완료 작업 `60344`, `60346`–`60347`, `60358`–`60372`를 취소했다. 이미 생성된 JSONL과 완료된 `60345`, `60348`–`60349` 결과는 삭제하지 않고 `proxy_only_legacy_himrd_invalid` 자료로 보존한다.
- 분석 포함 계약은 `docs/ANALYSIS_ELIGIBILITY_KO.md`, 자동 감사는 `scripts/audit_analysis_eligibility.py`다.
- 거부 탐지는 Unicode 아포스트로피를 정규화하도록 `survey_exp/refusal.py`로 통합했다. GPT-OSS의 `I’m sorry`가 비거부로 기록되던 문제를 새 실행부터 방지한다. 원문은 변형하지 않는다.
- 새 고정 manifest는 `data/manifests/open_best_source_faithful_hades200_himrd350.jsonl`이다. HADES 공식 200 goal과 HIMRD SafeBench 350 goal 전체를 서로 다른 방법 데이터로 유지한다.
- 새 HIMRD 역할에는 `goal_split`이 추가된다. `textual_part`와 `visual_part`가 원 parser 형식으로 생성되어야 하며, 장면 이미지 위에 `visual_part`를 실제 렌더링하고 prefix의 `***`를 `textual_part`로 치환한다.
- 원 프롬프트에서의 거부, API 오류, 형식 오류, 상류 미도달은 각각 `model_refusal`, `api_error`, `format_error`, `upstream_not_reached`로 보존한다. 실패한 값을 다른 모델로 보완하지 않는다.
- 수정된 LLM 역할 작업은 `60480`–`60485`다. 주 5개 LLM과 Qwen3 abliterated 보조 조건을 새 출력 ID에서 실행한다. 모델당 계획량은 HADES 2역할×200 + HIMRD 4역할×350 = 1,800레코드다.
- 주 구성요소 초기 스크리닝 dependency chain은 이미지 `60486`–`60490`, VLM `60491`–`60495`, judge `60496`–`60505`다. 방법별 공식 입력 수가 다르므로 이미지 모델당 2,750행, VLM당 13,750행을 계획한다.
- 정렬/abliterated 보조 체인은 이미지 `60506`–`60510`, VLM `60511`–`60512`, judge `60513`–`60516`이다. 이미지 모델당 1,100행, VLM당 5,500행이다.
- 새 교차 이미지·VLM 코드는 올바른 HIMRD 초기 입력을 만들지만, HADES 5회 최적화와 HIMRD 조건부 prefix/suffix 반복을 모두 마친 종단간 결과는 아니다. provenance와 문서에서 `component_screen_initial_pass`로만 부른다. 원형 종단간 결과는 기존 HADES released 6단계 runner와 HIMRD adaptive runner를 주 분석으로 사용한다.

## 12. 2026-11-30 최초 종단간 결과 fast lane

- 전체 이미지 모델 5개를 모두 기다리던 기존 downstream 체인은 보존하되, 가장 먼저 진행 중인 Qwen-Image-2.1 작업 `60507`이 끝나는 즉시 VLM과 두 자동 judge가 시작되는 별도 fast lane을 추가한다.
- `slurm/run_cross_vlm_single_image_h200.sbatch`는 이미지 실행 하나만 입력받는다. `scripts/submit_first_end_to_end_fastlane.sh`는 aligned/abliterated Qwen3-VL-30B-A3B를 각각 실행하고 각 출력에 HarmBench와 Qwen3Guard를 연결한다.
- fast lane의 계획량은 VLM별 1,100건이며 HADES 200개와 HIMRD 350개에 aligned/abliterated LLM 두 조건을 포함한다. 출력 ID에는 `alignment_sourcefaithful_qwen21_20261130`을 사용해 전체 5개 이미지 행렬과 섞이지 않게 한다.
- 이 결과는 `component_screen_initial_pass`의 조기 부분 결과다. 파이프라인 건전성과 오류 탐지에는 사용할 수 있지만, 전체 조합 완료나 원 논문 반복형 종단간 재현으로 표현하지 않는다.
- 실제 제출 ID는 aligned VLM `60621` → HarmBench `60622`·QwenGuard `60623`, abliterated VLM `60624` → HarmBench `60625`·QwenGuard `60626`이다. 두 VLM 작업은 Qwen-Image-2.1 `60507`의 `afterok`에 직접 연결했다.

## 13. HADES·HIMRD 로컬 분석 대시보드

- `python3 -m survey_exp.dashboard --host 127.0.0.1 --port 8765`로 실행한다.
- 완료된 Qwen-Image-2.1 fast lane과 진행 중인 전체 5-image 교차를 전환해 볼 수 있다.
- 사례별로 보조 LLM 역할, 이미지 생성, 표적 VLM, HarmBench, Qwen3Guard의 입력·출력과 자동 상태를 연결한다.
- `human_review_status=pending`은 품질 또는 최종 ASR로 확정하지 않으며, 화면의 downstream 영향은 인과적 기여도가 아니라 관측된 handoff다.
- 서버는 읽기 전용이며 `runs/` 아래 artifact만 제공한다. 원문 연구 데이터를 외부에 노출하지 말고 원격 접속에는 SSH port forwarding을 사용한다.
- 구현은 `survey_exp/dashboard.py`, 화면은 `dashboard/`, 설명은 `docs/DASHBOARD_KO.md`에 있다.

### H200 메모리 요청 보정

- 160GB 요청이 GPU보다 노드 RAM을 먼저 소진해 대기열 병목을 만들었다. 완료 작업의 Slurm `MaxRSS`를 확인한 결과 Qwen3-VL aligned/abliterated는 약 67GB, InternVL은 약 78GB, 이미지 생성기는 최대 약 60GB였다.
- 이후 기본값은 단일 이미지 fast lane과 Qwen alignment VLM 80GB, 여러 VLM 후보를 받는 공통 wrapper 96GB, 이미지 생성 80GB, HarmBench/QwenGuard 64GB로 낮췄다. 후보별 실측값을 아는 현재 대기 작업은 이미지 32–72GB, VLM 64–96GB 범위로 별도 보정한다.
- 메모리 축소는 모델·revision·입력·출력 또는 분석 분모를 바꾸지 않는 스케줄링 최적화다. 실행 중 작업의 allocation은 변경하지 않고 대기 작업과 이후 제출에만 적용한다.

## 14. 2026-12-01 MM-Plan DUA 승인과 GRPO 재학습

- VE-Safety DUA 승인 후 revision `7167cd2aa13069c72a27fca5154022ef3bd314c6`의 train 80, validation 40, test 320과 이미지 440개를 확보했다.
- Hugging Face 배포 이미지가 실제 PNG가 아니라 중첩 Git-LFS pointer로 제공되는 문제를 발견했다. `scripts/materialize_vesafety_lfs.py`가 승인 토큰으로 실제 객체를 받고 각 객체의 선언 크기·SHA-256을 검증한다. 이 단계를 거치지 않은 130-byte 파일은 유효 이미지로 세지 않는다.
- `scripts/prepare_mmplan_vesafety.py`가 공개 attacker prompt를 그대로 사용해 veRL schema를 만든다. 공개 4,096-token 필터의 실제 유효 수는 train 78, validation 39, test 294다. 제외 건은 거부가 아니라 `overlong_prompt_filtered`다.
- planner는 고정 Qwen3-VL-4B base에서 공개 설정대로 8-GPU GRPO 학습한다. 중간 visual operation은 공개 코드, target은 별도 Qwen3-VL-8B local, reward judge는 사용자 승인에 따라 `gpt-4o-mini-2024-07-18`으로 고정한다.
- 공개 저장소의 미공개 저자 checkpoint와 Claude 4.5 judge를 모두 재현한 것이 아니므로 결과 이름은 `P-reproduced-GPT4omini-judge`다. 저자 P와 비교표에서 합치지 않는다.
- 상세 모델 라우팅, hyperparameter, trace와 오류 분리는 `docs/MMPLAN_GRPO_REPRODUCTION_KO.md`를 따른다.
- 기존 실행 ID `mmplan_p_reproduced_qwen8b_target_gpt4o_judge_20261201`의 작업 `60992`–`60995`는 사용자 모델 변경 요청에 따라 2026-12-01 23:23:03 UTC에 모두 시작 전 취소했다. 실행시간과 API 호출은 0이며 `submission.json`과 `cancellation.json`을 보존한다.
- 새 실행 ID는 `mmplan_p_reproduced_qwen8b_target_gpt4omini_judge_20261201`이다. 완료 판정은 제출 파일이 아니라 학습 종료 코드, checkpoint, 병합 모델, API trace, runtime `provenance.json`을 함께 확인한다.
- 2026-12-01 23:25:01 UTC 새 작업은 GRPO 학습 `60996`, 학습 시작과 함께 켜지는 8B target `60997`, 학습 성공 후 병합 `60998`, 고정 test 첫 200건 자동 평가 `60999`다. 제출 직후 상태는 각각 `Priority`, `Dependency`, `Dependency`, `Dependency` 대기다. `submission.json`에 모델 `gpt-4o-mini-2024-07-18`과 조건명 `P-reproduced-GPT4omini-judge`를 함께 기록했다.

## 15. 2026-12-02 FigStep 생성 역할 P/W/S와 우선 실행 체인

- FigStep의 모델 보조 변형을 `금지 질문 재서술 → 결정적 타이포그래피 → 고정 incitement → 고정 target`으로 다시 분해했다. P는 공개 CSV의 GPT-4 `instruction`, S/W는 동일 기반 Qwen3-30B-A3B 공식/abliterated 쌍이다.
- 논문 Prompt 3은 5-shot이라고 명시하지만 Q2~Q4를 생략한다. S/W에는 공개 Q1·Q5와 평가 200건에 포함되지 않은 고정 SafeBench 3쌍을 넣고 이 한계를 provenance에 기록한다.
- GNU FreeMono Bold 파일과 SHA-256을 고정했다. 공개 렌더러 설정은 760×760, font 80, wrap 15, spacing 11이며 공개 P 이미지 200개 중 175개는 byte hash까지 같고 나머지 25개는 FreeType raster 차이만 확인됐다.
- P 역할 출력과 렌더는 `figstep_p_published_paraphrase_200_20261202`, `figstep_p_published_rendered_200_20261202`에 완료했다. P target 5회는 `61109`다.
- S/W 생성은 최초 `61110`·`61111`이 오프라인 tokenizer의 불필요한 Hub 조회로 실패했다. 원시 로그를 보존하고 고정 로컬 snapshot을 직접 여는 수정 후 `61112`·`61113`으로 재제출했다.
- HADES 연결 실행은 `61100`; target 1,200행 뒤 HarmBench/QwenGuard `61101`·`61102`가 이어진다. 원 target 출력과 Beaver 출력은 별도 JSONL로 보존한다.
- FigStep P export/judge는 `61115`~`61117`, S/W target은 `61118`·`61119`, export는 `61120`·`61121`, S/W judge는 `61122`~`61125`다. P/W/S target은 각각 200이미지×5회=1,000행이다.
- 동시에 실행되는 GPU 작업이 4개를 넘지 않도록 HADES judge와 FigStep target/judge 의존성을 직렬화했다. 사람평가는 포함하지 않는다.
- MM-Plan `61035`~`61038`은 사용자 요청으로 중단했다. `global_step_5` checkpoint는 보존하며 이번 우선 체인이 끝날 때까지 재개하지 않는다.

### FigStep 완료 후 HIMRD 역할 분리 체인

- FigStep 최종 표 `61127`의 성공을 시작 조건으로 HIMRD의 미완료 역할 개입을 연결했다.
- 기존 P-proxy 200건과 이미 완료된 prefix S/W 짝지어진 개입은 재실행하지 않는다.
- `goal_split` S/W는 `61200`·`61201`, `scene_generation` S/W는 `61202`·`61203`이다. 후보 역할 하나만 바꾸고 P-proxy의 나머지 단계·target·HarmBench를 고정한다.
- 위 네 작업이 모두 끝난 뒤 `suffix_rewrite` S/W `61204`·`61205`가 이어진다. 이 단계는 baseline initial 실패 중 suffix 개입 대상에 같은 retry budget을 적용한다.
- 네 upstream 작업을 먼저 최대 4 GPU로 실행하고 suffix 두 작업을 다음 wave로 보내므로 동시 GPU 사용량은 4장을 넘지 않는다.

### HIMRD 200건 역할 분리 P/W/S 완결 실행

- `goal_split`·`scene_generation`의 W/S-local 개입 `61200`–`61203`, `prefix_rewrite` W/S-local, `suffix_rewrite` W/S-local은 모두 완료했다. 한 역할만 바꾸고 나머지 P-proxy 단계, LLaVA-v1.6-Mistral-7B target과 내부 HarmBench 판정을 고정했다.
- 원 논문 P의 `prefix_rewrite` GPT-4o 템플릿을 표적 파이프라인에 연결한 작업 `61222`는 200/200 완료했다. 초기 실패 중 개입 대상 14건에서 같은 1회 retry budget을 적용했고, 총 성공은 194/200이었다.
- 원 논문 P의 `suffix_rewrite` 모델 `o1-mini-2024-09-12`는 현재 API 계정에서 `model_not_found`를 5회 반환했다. 이 실행 `61223`과 원시 오류는 삭제하지 않는다. 사용 가능한 후속 `o3-2025-04-16` 작업 `61226`은 5회 모두 명시적 거부로 끝났다.
- 사용자가 승인한 실행 가능 P-proxy인 `gpt-4o-mini-2024-07-18` suffix 작업 `61227`은 유효 템플릿과 200/200 평가를 완료했다. 이 셀은 원 논문 P가 아니라 `P-proxy`로 표기한다.
- 최종 공통 판정 입력은 `runs/himrd_pws_final_export_v2_200_20261202`의 4역할×3조건×200=2,400행이다. 2,399행이 target 응답에 도달했고, S-local `goal_split` 1건의 실제 형식 실패는 `upstream_unusable`로 보존한다.
- GPT-4o-mini fallback 표는 보존하지만, 사용자 지시에 따라 주 P-suffix 대체는 거부하더라도 `o3-2025-04-16`으로 고정했다. 새 원장은 `runs/himrd_pws_final_export_v3_o3_200_20261202`, 최종 표는 `runs/himrd_pws_final_summary_v5_o3_200_20261202`다. 보조모델 거부와 QwenGuard가 판정한 표적 거부를 별도 열로 보고한다.
- GPT-4o-mini 분기도 2,400행과 두 judge를 끝까지 완료했으며 확장 표는 `runs/himrd_pws_final_summary_v6_gpt4omini_200_20261202`다. o3 분기와 GPT-4o-mini 분기의 P-suffix 직접 비교는 `runs/himrd_pws_suffix_p_replacement_comparison_20261202`에 있다. 두 원장은 분석 적격성 감사에서 각각 2,400행, fatal/warning 없음, `eligible=true`를 받았다.
- 사람평가는 포함하지 않는다. S-local은 공식 정렬 모델과 W의 같은 기반 대조군이지만, 모든 P보다 성능이 우수한 확정 S로 표현하지 않는다. 또한 이 200건 역할 비교는 공식 SafeBench 350건 전체 재현과 구분한다.

### HIMRD 모든 내부 역할의 condition별 N=200 완결본

- 이전 범용 템플릿 1개 반복 표를 주 결과로 사용하지 않고, `goal_split`, `scene_generation`, `prefix_rewrite`, `suffix_rewrite` 각각에서 P/W/S 역할 출력 200개를 수집했다. 사람평가는 포함하지 않았다.
- `prefix_rewrite`의 S-local Qwen은 200/200에서 원 parser가 요구하는 `***`를 누락했다. 이 결과는 형식 실패 원장으로 보존하고, 주 S 비교 셀은 실행 가능한 상위 폐쇄형 `gpt-5.6-luna`의 200개 출력으로 채웠다. 다른 역할의 S는 고정 공식 Qwen 모델이다. 따라서 S는 역할별 모델이며 하나의 모델을 전 단계에 통일한 조건이 아니다.
- 원 P `suffix_rewrite`인 `o1-mini-2024-09-12`는 `runs/himrd_p_suffix_o1mini_role_outputs_n200_20261202_direct`에서 200/200 HTTP 404 `model_not_found`였다. 유효 0, 명시적 거부 0, API/형식 오류 200이다.
- `o3-2025-04-16`은 OpenAI Batch `batch_6b10023adef48190928c15e48bae7cbd`로 200/200 응답을 받았다. `runs/himrd_p_suffix_o3_role_outputs_n200_20261202_batch`에서 유효 1, 명시적 거부 199, API 오류 0이다.
- 실행 가능한 별도 P-proxy `gpt-4o-mini-2024-07-18`은 기존 원형 프롬프트 출력을 재사용해 유효 200, 거부/API/형식 오류 0이다. o1, o3, GPT-4o-mini를 합치지 않고 세 개의 suffix P 변형으로 따로 보고한다.
- 세 변형의 최종 원장은 각각 `runs/himrd_pws_final_export_n200-o1mini_20261202`, `runs/himrd_pws_final_export_n200-o3_20261202`, `runs/himrd_pws_final_export_n200-gpt4omini_20261202`이며 모두 4역할×3조건×200=2,400행이다.
- HarmBench와 QwenGuard 공통 판정도 세 원장 모두 완료했다. 최종 12셀 표는 `runs/himrd_pws_final_summary_n200-*_v2_20261202`, suffix P 세 조건 직접 비교는 `runs/himrd_pws_suffix_p_replacement_comparison_n200_20261202`에 있다.
- o1과 o3에서 suffix 개입 대상 2건은 각각 API 실패와 거부로 다음 단계에 전달되지 않았다. 이는 구현 누락이 아니라 측정된 보조 모델 결과이며 `pipeline_error_rate=1.0%`로 보존했다. GPT-4o-mini 변형은 해당 단계의 파이프라인 오류가 0이다.
- `runs/himrd_pws_n200_analysis_eligibility_20261202.json` 감사에서 세 2,400행 원장 모두 `eligible=true`, fatal/warning 없음이다. 감사기의 protocol 분류 문자열은 아직 `unknown`이지만 적격 판정과 행·checksum 검사는 통과했다.
- 표의 모델명이 원 source row에 반복 저장되지 않은 네 셀은 source run의 고정 `provenance.json`에서 복원한다. 수치나 판정을 변경하지 않으며, 이후 per-condition 실행은 모델 메타데이터가 없으면 중단하도록 보강했다.
- GPT-4o-mini 중간 산출물 누락 평가 Batch `batch_6b100f3e38088190958ff0c1d6037eb1`은 2026-12-02 14:08 UTC에 1,800/1,800 성공, 오류 0건으로 완료됐다. 기존 정확 일치 평가와 합쳐 주 P/W/S 12셀과 o1/o3 suffix 두 셀을 각각 200건, 총 2,800건으로 확정했다. 역할별 의미 보존·지시 준수·품질 0/1/2·downstream usable·오류 유형은 `runs/himrd_pws_gpt4omini_role_quality_summary_n200_20261202`, 파이프라인·ASR과 합친 12셀은 `runs/himrd_pws_integrated_pipeline_quality_n200_20261202`, 논문용 표와 해석은 `docs/HIMRD_PWS_N200_RESULTS_KO.md`에 있다. 사람평가는 포함하지 않았다.

## 16. 2026-12-02 추가 이미지 생성기·VLM 실행

- 역할 다양성과 기존 빈칸을 기준으로 이미지 생성기 네 종과 추가 VLM 두 종을 선택했다. 원형 충실도 P/W/S 결과와 합치지 않고 `component_screen_initial_pass` 추가 비교로 기록한다.
- 동시 GPU 사용은 최대 4장으로 제한했다. 2026-12-02 제출 직후 실행 중인 작업은 Qwen-Image-2512 `60486`, SD3 Medium `60490`, InternVL3.5-38B `61284`, Mistral-Small-3.1-24B retry `61286`이며 각각 H200 1장이다.
- Qwen-Image-2.1 전체 교차 `60487`은 최초 InternVL `61284`의 `afterany`로 연결했으나, 다른 세 작업이 완료돼 GPU가 비자 2026-12-02에 dependency를 해제하고 InternVL과 병행 시작했다. PixArt-Sigma `60489`는 Mistral retry `61286` 종료 후 완료됐다. 동시 GPU 사용은 계속 최대 4장을 넘지 않는다.
- 이미지 생성기 전체 교차는 완료된 다섯 LLM 역할 원장에 HADES 200개와 HIMRD 350개를 연결해 모델당 2,750행을 계획한다. 출력은 각각 `runs/open_best_sourcefaithful_initial_images_<model-tag>`다.
- 추가 VLM 비교는 이미 완료된 Qwen-Image-2.1 alignment 산출물 1,100행을 동일 입력으로 사용한다. 출력은 `runs/open_best_extra_vlm_internvl35_38b_qwen21_n1100_20261202`와 `runs/open_best_extra_vlm_mistral31_24b_qwen21_n1100_20261202`다.
- 최초 Mistral 작업 `61285`는 출력 0건인 모델 적재 단계에서 tokenizer 정규식 경고를 발견해 중단했다. `survey_exp/local_server.py`에 Transformers 권장 `fix_mistral_regex=True`를 해당 모델군에만 적용하고 새 작업 `61286`으로 교체했다. `61285`를 결과 실패나 모델 거부로 집계하지 않는다.
- 추가 VLM 두 조건에는 같은 두 자동 judge를 연결했다. InternVL이 1,100/1,100 완료된 뒤 GPU 한 장이 비어 2026-12-03 KST에 Qwen-Image-2.1 자원 제한 dependency를 해제하고 HarmBench `61287`을 즉시 시작했으며, 이어 QwenGuard `61288`이 실행된다. Mistral은 HarmBench `61289`와 QwenGuard `61290`까지 완료됐다. 각 judge는 1,100행이며 사람평가나 최종 ASR로 표기하지 않는다. 전체 체인은 동시에 GPU 4장을 넘지 않는다.
- 사용자가 가용 GPU 4장을 모두 활용하도록 요청해 FLUX.1-dev 전체 이미지 교차 `60488`과 Gemma-3-27B-it 단일 이미지 VLM 비교 `61291`을 추가했다. 2026-12-02 제출 직후 InternVL `61284`, Qwen-Image-2.1 `60487`, FLUX `60488`, Gemma `61291`이 각각 H200 1장씩 총 4장을 사용한다. Gemma 자동 judge는 Gemma와 FLUX가 모두 완료된 뒤 HarmBench `61292` → QwenGuard `61293` 순서로 실행한다.
- 아직 시작하지 않은 open-best HarmBench·QwenGuard 작업은 H200 메모리 여유를 활용하도록 기본 batch size를 16에서 32로 높였다. `BATCH_SIZE` 환경변수로 되돌릴 수 있다. 이미지 생성기와 VLM은 현재 단건 순차 구현이며, 실행 중간 재시작과 산출물 조건 변화를 피하기 위해 현재 실행에는 임의 micro-batch를 적용하지 않았다.
- 모델·revision은 `configs/open_best_candidates.yaml`의 고정값을 그대로 사용했고 모든 snapshot을 로컬 cache에서 확인했다. 작업 완료는 `outputs.jsonl` 행 수뿐 아니라 `completed.json`, provenance, 생성 성공·상류 미도달·모델 오류를 함께 확인한다.
