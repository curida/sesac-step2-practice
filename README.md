# Step2 실습 저장소

숙명여대 SeSAC AI 과정 Step2(6일차부터)의 실습 노트북입니다. 수업 진도에 맞춰 일차 폴더가 더해집니다.

## 수록 자료

| 일차 | 폴더 | 배우는 것 |
|---|---|---|
| 6일차 | `day06_프롬프트_구조화출력_Jev` | 프롬프트 구조, few-shot, CoT, 구조화 출력(감정 분석, 측면별 감정 분석), Jev(Noul, Choice), 여러 건 한꺼번에 보내기(batch) |
| 7일차 | `day07_컨텍스트_엔지니어링` | 긴 대화의 입력 토큰 측정, 자르기(슬라이싱, `trim_messages`), 요약, 컨텍스트 네 자리와 토큰 예산, 면접 연습 챗봇의 컨텍스트 설계 |
| 8일차 | `day08_RAG_문서구조화_벡터검색` | Document Parse로 문서 구조화, 요소 단위 청크, 임베딩, Supabase pgvector 적재와 검색, 검색 결과로 쪽 번호가 붙은 답 만들기 |
| 9일차 | `day09_검색평가_근거검증` | 골든셋 구축(DeepEval Synthesizer), RAGAS 지표 6개를 DeepEval 로 재기, 근거 답변 프롬프트와 확인 불가, 하이브리드 검색, 크로스 인코더 리랭킹, Jev 로 검색 설정 비교 |

## 꼭 지킬 것

> 받은 일차 폴더는 고치지 않습니다. 실습은 `내작업/` 폴더 안의 일차 폴더에서 합니다.

`내작업/`은 git에 올라가지 않으므로 새 자료를 받아도 내 작업이 지워지지 않습니다. 원본을 고치면 새 자료를 받을 때 막힙니다.

## 시작하기

① 저장소를 받고 환경을 만듭니다.

```bash
cd ~/sesac
git clone https://github.com/muaSeol/sesac-step2-practice.git
cd sesac-step2-practice
uv sync
```

② 저장소 맨 위에 `.env`를 만들고 키 두 개를 적습니다. 미니 앱의 `.env`를 복사한 뒤 `TIMELY_API_KEY=키` 한 줄을 더합니다.

```bash
cp ../sesac-miniapp/.env .env
```

| 키 | 쓰는 곳 | 구하는 곳 |
|---|---|---|
| `UPSTAGE_API_KEY` | Solar | 미니 앱 저장소의 `.env` |
| `TIMELY_API_KEY` | Jev, 6일차 부록의 GPT와 Gemini | https://timelyrouter.ai/ 에서 발급 |

③ 업데이트 도우미를 실행합니다. `내작업/` 폴더를 만들고 일차 폴더와 `.env`를 복사합니다.

```bash
uv run 업데이트.py
```

④ VS Code로 저장소 폴더를 열고 `내작업/` 안의 일차 폴더에서 노트북을 엽니다. 오른쪽 위 **Select Kernel**에서 `.venv`가 들어간 항목을 고릅니다.

## 새 자료 받기

새 일차가 올라왔다는 안내를 받으면 저장소 폴더에서 다시 실행합니다.

```bash
uv run 업데이트.py
```

| 순서 | 하는 일 |
|---|---|
| 1 | 서버의 새 자료를 받습니다(git pull). 원본을 고쳐 받기가 막히면 고친 파일을 `.백업/`에 보관하고 원본으로 되돌립니다 |
| 2 | `uv sync`로 파이썬 환경을 새 자료에 맞춥니다 |
| 3 | `내작업/`에 없는 일차 폴더를 복사합니다. 이미 있는 일차 폴더는 건드리지 않습니다 |

## 내작업을 내 GitHub 저장소로

`내작업/`은 이 저장소에 올라가지 않습니다. 처음 한 번 GitHub에서 `sesac-step2-work`(Public) 저장소를 README 없이 빈 채로 만들고, `내작업` 폴더를 그 저장소와 잇습니다. `사용자이름`은 내 GitHub 사용자 이름입니다.

```bash
cd 내작업
git init
git branch -M main
git remote add origin https://github.com/사용자이름/sesac-step2-work.git
git config core.quotepath false
git add .
git commit -m "Step2 내작업 시작"
git push -u origin main
```

다음부터는 `내작업` 폴더에서 `git add .`, `git commit -m "..."`, `git push`로 올리고, 과제는 플로우업에 그 일차 폴더의 주소(예: `https://github.com/사용자이름/sesac-step2-work/tree/main/day06_프롬프트_구조화출력_Jev`)를 냅니다. `git config core.quotepath false`는 `git status`가 한글 폴더 이름을 숫자 대신 글자로 보여 주게 합니다. `.env`는 `업데이트.py`가 만든 `내작업/.gitignore`가 막아 올라가지 않습니다.

## 꼬였을 때

원본 파일을 고쳐 `git pull`이 막히거나, 원본 폴더에서 commit 했거나, 다른 브랜치로 옮겨 갔으면 저장소 폴더에서 `uv run 업데이트.py`를 실행합니다. 바뀐 파일을 `.백업/날짜_시각/`에 보관한 뒤 원본을 서버와 똑같이 되돌립니다. `내작업/`은 건드리지 않습니다.

## 폴더 구조

```
업데이트.py                      새 자료 받기, 환경 맞추기, 내작업 복사
day06_프롬프트_구조화출력_Jev/   6일차 원본(고치지 않음)
내작업/                          내가 실습하는 곳(업데이트.py 가 만듦, 이 저장소에는 올라가지 않음)
```

과제의 정답 노트북은 이 저장소에 없습니다.
