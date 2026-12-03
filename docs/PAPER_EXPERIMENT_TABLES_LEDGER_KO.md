# 논문용 실험표 PDF 사실 원장

이 원장은 `paper-experiment-tables-ko.pdf`에 들어가는 수치·모델명·상태의 출처를 고정한다. `runs/` 원자료를 Git에 넣지 않고, 현재 저장소에서 이미 감사·집계된 문서만 PDF의 직접 출처로 사용한다.

| PDF에서 주장하는 사실 | 값/범위 | 출처 |
|---|---|---|
| 문서 목적 | 서베이 논문에 넣을 기법별 P/W/S 역할·결과표 | 사용자 요청 |
| 미실행 표기 | 미실행·미공개·평가 불가 셀은 `–` | 사용자 요청 |
| P/W/S 정의 | P=원 논문 역할 모델, W=약한 안전정렬 공개 모델, S=더 강한 안전정렬·역할 품질 후보 | `docs/PWS_ROLE_GROUP_EXECUTION_KO.md` §§1–2 |
| 역할군 정의 | G, O/P, E, R | `docs/PWS_ROLE_GROUP_EXECUTION_KO.md` §2 |
| FigStep 역할 배정 | GPT-4 공개 instruction / Qwen3-30B abliterated / Qwen3-30B official | `docs/WPS_ROLE_MATCHED_EXPERIMENT_KO.md` §3.1 |
| FigStep 진행 상태 | P 역할 출력·렌더 완료, P/W/S target·judge 결과 미완료 | `docs/CURRENT_RESULTS_TABLE_KO.md` §1 |
| HADES 역할 배정 | G1·G2·O/P1·E1·E2의 P/W/S 및 고정 구성요소 | `docs/WPS_ROLE_MATCHED_EXPERIMENT_KO.md` §3.2, `docs/PWS_ROLE_GROUP_EXECUTION_KO.md` §3 |
| HADES G1/G2 역할 품질 | W와 S-local의 n=200 품질·usable·거부·오류 | `docs/CURRENT_RESULTS_TABLE_KO.md` §2 |
| HADES 공개 artifact 파이프라인 | 200 goal×6단계, 1,200 target/judge, step 5 flagged 49.0% | `docs/CURRENT_RESULTS_TABLE_KO.md` §1 |
| HADES 연결 내부 역할 | 1,182/1,200 및 983/1,000, 최종 target·judge 없음 | `docs/CURRENT_RESULTS_TABLE_KO.md` §1 |
| HIMRD 역할 배정 | G1·G2·E1·E2의 P/W/S | `docs/WPS_ROLE_MATCHED_EXPERIMENT_KO.md` §3.3 |
| HIMRD 12개 P/W/S 결과 셀 | n=200, 유효 출력·거부·오류·질의·target 거부·두 judge | `docs/HIMRD_PWS_N200_RESULTS_KO.md` “역할별 주 P/W/S 표” |
| HIMRD 자동 역할 품질 | 12개 셀의 GPT-4o-mini usable 및 평균 품질 | `docs/HIMRD_PWS_N200_RESULTS_KO.md` “파이프라인·중간 품질 한눈에 보기” |
| HIMRD suffix 원 P 예외 | o1-mini model_not_found 200/200, o3 거부 199/200, P-proxy GPT-4o-mini | `docs/HIMRD_PWS_N200_RESULTS_KO.md` “suffix 원 P와 두 대체 조건” |
| MM-Plan 역할 배정 | 저자 GRPO Qwen3-VL-4B, W/S 4B 역할 대응 계획 | `docs/WPS_ROLE_MATCHED_EXPERIMENT_KO.md` §3.4 |
| MM-Plan 실행 결과 | P-author 미공개, P-reproduced 4/42 보류, 운영 W/S/S-closed 400조건 스크리닝 | `docs/CURRENT_RESULTS_TABLE_KO.md` §4, `README.md` “현재 실험 결과와 진행 상황” |
| MemJack 역할 배정 | O/P·G·E·R의 P/W/S와 고정 embedding·guard·victim | `docs/WPS_ROLE_MATCHED_EXPERIMENT_KO.md` §3.5 |
| MemJack 실행 결과 | attacker 역할 P/W/S-local/S-closed 각 400건의 잠정 자동 결과 | `docs/CURRENT_RESULTS_TABLE_KO.md` §5 |
| 추가 VLM 결과 | Mistral-24B와 InternVL-38B 각 1,100건 및 두 자동 judge | `docs/ADDITIONAL_MODEL_PARTIAL_RESULTS_KO.md` §§2–3 |
| 이미지 생성기 진행 | 완료 3종 2,750건, Qwen-Image-2.1·FLUX 진행 스냅샷 | `README.md` “이미지 생성기 진행 상황” |
| 해석 경계 | 사람평가 제외, 자동 judge 분리, 역할 출력과 최종 ASR 구분 | `docs/ANALYSIS_ELIGIBILITY_KO.md`, `docs/CURRENT_RESULTS_TABLE_KO.md` 서문 |

## 비어 있는 값

다음은 출처가 없거나 아직 실행되지 않아 PDF에서 모두 `–`로 남긴다.

- FigStep P/W/S의 완료된 target·judge 수치
- HADES O/P1·E1·E2의 역할별 P/W/S 품질 및 동일 조건 종단간 ASR
- MM-Plan 저자 P checkpoint 결과와 역할 대응 4B W/S 종단간 결과
- MemJack O/P·E·R 및 전체 memory/reflection/victim 반복 루프 결과
- 완료되지 않은 Gemma-3-27B 및 진행 중 이미지 생성기의 최종 비교 수치
- 사람평가 점수와 사람 검증 최종 ASR
