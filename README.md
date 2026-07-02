# 로키 말투 챗봇 (Streamlit + OpenAI/LangChain 실습)

- 이 프로젝트는 같은 흐름을 **실제 OpenAI API 응답**으로 챗봇은 「프로젝트 헤일메리」의 '로키' 말투로 대답한다.

## 폴더 구조

```
use_streamlit/
├── app.py                       # 사이드바 메뉴 라우팅을 담당하는 메인 앱
├── chatbot.py                   # 챗봇 페르소나 + LangChain 기반 응답 생성 모듈
├── ui.py                        # 카카오톡 스타일 채팅 말풍선 렌더러
├── menus/
│   ├── menu1_input_button.py    # 1. input + button 챗봇 화면
│   ├── menu2_history_problem.py # 2. 대화 기록이 사라지는 문제 상황
│   └── menu3_session_state.py   # 3. session_state로 기록을 유지하는 화면
└── docs/
    └── vibe-coding-lab.md       # 바이브코딩 실습 지시문
```

## 실행 준비

```bash
pip install -r requirements.txt
```

프로젝트 루트에 `.env` 파일을 만들고 `OPENAI_API_KEY`를 넣는다.

## 실행

```bash
streamlit run app.py
```

