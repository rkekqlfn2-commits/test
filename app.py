import os
import json
import streamlit as st
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

from persona import (
    DIFFICULTY_SETTINGS,
    CASES,
    get_opponent_prompt,
    get_judge_prompt,
    JUDGE_COMMENT_PROMPT,
)
from game_data import (
    LEVEL_TABLE,
    SKILLS,
    SHOP_ITEMS,
    ACHIEVEMENTS,
    get_level,
    get_exp_for_next,
    get_unlocked_skills,
    calc_match_exp,
    check_achievements,
)

load_dotenv()
api_key = os.getenv("OPENAI_API_KEY")
if not api_key:
    st.error("⚠️ OPENAI_API_KEY가 없습니다. .env 파일을 확인하세요.")
    st.stop()

llm = ChatOpenAI(model="gpt-4o-mini", api_key=api_key, temperature=0.7)
judge_llm = ChatOpenAI(model="gpt-4o-mini", api_key=api_key, temperature=0.1)

st.set_page_config(page_title="법정 배틀", page_icon="⚖️", layout="wide")


# --- 유틸 ---
def get_response(messages):
    return llm.invoke(messages).content


def judge_turn(player_msg, opponent_msg, case_key, difficulty):
    prompt = f'플레이어: "{player_msg}"\n상대측: "{opponent_msg}"'
    msgs = [SystemMessage(content=get_judge_prompt(case_key, difficulty)), HumanMessage(content=prompt)]
    try:
        return json.loads(judge_llm.invoke(msgs).content)
    except:
        return {"player_score": 0, "reason": "판정 불가", "highlight": "", "objection": False, "verdict_ready": False, "verdict": None}


def get_judge_comment(messages, score):
    recent = "\n".join(
        f"{'나' if isinstance(m, HumanMessage) else '상대'}: {m.content}"
        for m in messages[-6:]
    )
    msgs = [SystemMessage(content=JUDGE_COMMENT_PROMPT), HumanMessage(content=f"점수:{score:+d}\n{recent}")]
    return llm.invoke(msgs).content


def momentum_bar(score, max_s=15):
    total = 20
    center = total // 2
    pos = center + int((score / max_s) * center)
    pos = max(0, min(total - 1, pos))
    return "".join("●" if i == pos else "○" for i in range(total))


# --- 프로필 (영구 저장 대신 session_state 사용) ---
if "profile" not in st.session_state:
    st.session_state.profile = {
        "total_exp": 0,
        "gold": 50,  # 시작 골드
        "wins": 0,
        "losses": 0,
        "total_games": 0,
        "best_turns": 999,
        "streak": 0,
        "max_streak": 0,
        "achievements": [],
        "cases_won": [],
        "perfect_win": False,
        "comeback_win": False,
        "hard_win": False,
        "hell_win": False,
        "total_spent": 0,
        "inventory": {},
        "match_history": [],
    }

# 게임 상태
game_defaults = {
    "game_started": False, "messages": [], "score": 0, "turn": 0,
    "score_history": [0], "game_over": False, "objection_count": 0,
    "highlights": [], "judge_comments": [], "page": "lobby",
    "skill_used_this_match": [], "item_used_this_turn": [],
    "lowest_score": 0,
}
for k, v in game_defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v


# ============================================================
# 네비게이션
# ============================================================

profile = st.session_state.profile
level = get_level(profile["total_exp"])

# 사이드바 프로필 요약 (위쪽)
st.sidebar.write(f"**Lv.{level}** | EXP: {profile['total_exp']}/{get_exp_for_next(level)}")
st.sidebar.progress(min(1.0, (profile["total_exp"] - (LEVEL_TABLE[level-1] if level > 1 else 0)) / max(1, get_exp_for_next(level) - (LEVEL_TABLE[level-1] if level > 1 else 0))))
st.sidebar.write(f"💰 골드: {profile['gold']} | 🏆 {profile['wins']}승 {profile['losses']}패")
st.sidebar.markdown("---")

# 메뉴는 아래쪽에 배치
page = st.sidebar.radio("메뉴", ["🎮 게임", "🏪 상점", "📊 기록/업적", "⚔️ 스킬"], key="nav", index=0)
st.sidebar.markdown("---")


# ============================================================
# 상점 페이지
# ============================================================
if page == "🏪 상점":
    st.title("🏪 상점")
    st.write(f"보유 골드: **{profile['gold']}** 💰")
    st.markdown("---")

    for item_key, item in SHOP_ITEMS.items():
        owned = profile["inventory"].get(item_key, 0)
        col1, col2, col3 = st.columns([3, 1, 1])
        with col1:
            st.write(f"**{item['name']}**")
            st.caption(f"{item['desc']} (보유: {owned}/{item['max_own']})")
        with col2:
            st.write(f"💰 {item['price']}")
        with col3:
            can_buy = profile["gold"] >= item["price"] and owned < item["max_own"]
            if st.button("구매", key=f"buy_{item_key}", disabled=not can_buy):
                profile["gold"] -= item["price"]
                profile["inventory"][item_key] = owned + 1
                profile["total_spent"] = profile.get("total_spent", 0) + item["price"]
                # 업적 체크
                new_achs = check_achievements(profile)
                if new_achs:
                    profile["achievements"].extend(new_achs)
                st.rerun()
        st.markdown("---")


# ============================================================
# 기록/업적 페이지
# ============================================================
elif page == "📊 기록/업적":
    st.title("📊 기록 & 업적")

    col1, col2, col3 = st.columns(3)
    col1.metric("총 게임", profile["total_games"])
    col2.metric("승률", f"{int(profile['wins']/max(1,profile['total_games'])*100)}%")
    col3.metric("최고 연승", profile["max_streak"])

    col4, col5, col6 = st.columns(3)
    col4.metric("최소 턴 승리", profile["best_turns"] if profile["best_turns"] < 999 else "-")
    col5.metric("현재 연승", profile["streak"])
    col6.metric("레벨", level)

    st.markdown("---")
    st.subheader("🏅 업적")
    for key, ach in ACHIEVEMENTS.items():
        if key in profile["achievements"]:
            st.write(f"✅ **{ach['name']}** — {ach['desc']}")
        else:
            st.write(f"🔒 **{ach['name']}** — {ach['desc']}")

    st.markdown("---")
    st.subheader("📜 최근 전적")
    if profile["match_history"]:
        for match in reversed(profile["match_history"][-10:]):
            result = "✅ 승" if match["won"] else "❌ 패"
            st.write(f"{result} | {match['case']} | {match['role']} | {match['difficulty']} | {match['turns']}턴 | +{match['exp']} EXP")
    else:
        st.write("아직 전적이 없습니다.")


# ============================================================
# 스킬 페이지
# ============================================================
elif page == "⚔️ 스킬":
    st.title("⚔️ 스킬")
    st.write(f"현재 레벨: **Lv.{level}**")
    st.markdown("---")

    for req_lv, skill in SKILLS.items():
        if level >= req_lv:
            st.write(f"✅ {skill['emoji']} **{skill['name']}** (Lv.{req_lv}) — {skill['desc']}")
        else:
            st.write(f"🔒 Lv.{req_lv} — ???")
    
    st.markdown("---")
    st.subheader("📦 보유 아이템")
    if profile["inventory"]:
        for item_key, count in profile["inventory"].items():
            if count > 0 and item_key in SHOP_ITEMS:
                item = SHOP_ITEMS[item_key]
                st.write(f"{item['name']} x{count}")
    else:
        st.write("보유 아이템이 없습니다. 상점에서 구매하세요.")


# ============================================================
# 게임 페이지
# ============================================================
elif page == "🎮 게임":

    # --- 게임 설정 화면 ---
    if not st.session_state.game_started:
        st.title("⚖️ 법정 배틀")
        st.write("증거를 활용하고 상대를 논파하라. 판사가 판결을 내리면 끝.")
        st.markdown("---")

        col1, col2 = st.columns([3, 2])

        with col1:
            selected_case = st.selectbox("📋 사건 선택", list(CASES.keys()))
            case = CASES[selected_case]
            st.write(case["summary"])

            st.markdown("---")
            st.subheader("📑 증거 목록")
            for i, ev in enumerate(case["evidence"], 1):
                st.write(f"**{i}.** {ev}")

        with col2:
            st.subheader("🎭 역할")
            selected_role = st.radio("당신은?", ["변호사", "검사"])
            goal = case["defense_goal"] if selected_role == "변호사" else case["prosecution_goal"]
            st.info(f"🎯 목표: {goal}")

            st.markdown("---")
            st.subheader("⚙️ 난이도")
            selected_diff = st.select_slider("난이도", ["쉬움", "보통", "어려움", "지옥"], value="보통")
            st.write(DIFFICULTY_SETTINGS[selected_diff]["desc"])

            st.markdown("---")
            st.write("**모드**: 무제한 턴 — 판사 판결 시 종료")

        st.markdown("---")
        if st.button("⚔️ 재판 시작", use_container_width=True, type="primary"):
            st.session_state.update({
                "game_started": True, "case": selected_case, "role": selected_role,
                "difficulty": selected_diff, "messages": [], "score": 0, "turn": 0,
                "score_history": [0], "game_over": False, "objection_count": 0,
                "highlights": [], "judge_comments": [],
                "skill_used_this_match": [], "item_used_this_turn": [],
                "lowest_score": 0,
            })
            st.rerun()


    # --- 게임 플레이 ---
    else:
        case_key = st.session_state.case
        role = st.session_state.role
        difficulty = st.session_state.difficulty
        case = CASES[case_key]
        score = st.session_state.score
        turn = st.session_state.turn
        opponent_name = "검사" if role == "변호사" else "변호사"

        # 사이드바 게임 정보
        with st.sidebar:
            st.subheader("📊 형세")
            bar = momentum_bar(score)
            st.write(f"나 ◀ {bar} ▶ 상대")
            if score >= 8:
                st.write("🟢 **압도적 유리**")
            elif score >= 3:
                st.write("🔵 유리")
            elif score <= -8:
                st.write("🔴 **압도적 불리**")
            elif score <= -3:
                st.write("🟠 불리")
            else:
                st.write("⚪ 호각")

            st.markdown("---")
            st.subheader("흐름")
            if len(st.session_state.score_history) > 1:
                st.line_chart(st.session_state.score_history, height=120)

            st.markdown("---")
            with st.expander("📑 증거 목록"):
                for i, ev in enumerate(case["evidence"], 1):
                    st.write(f"**{i}.** {ev}")

            st.markdown("---")
            st.write(f"턴: {turn} | 지적: {st.session_state.objection_count}회")

            # 아이템 사용 버튼
            inv = profile["inventory"]
            if inv.get("hint_ticket", 0) > 0 and not st.session_state.game_over:
                if st.button("💡 힌트 사용", key="use_hint"):
                    from persona import CASES as C2
                    hints = C2[case_key].get("hints", {}).get(role, [])
                    # 가장 가까운 미래 힌트 찾기
                    hint_text = None
                    for h in hints:
                        if h["turn"] >= turn:
                            hint_text = h["text"]
                            if h.get("linked_evidence"):
                                ev_i = h["linked_evidence"] - 1
                                if 0 <= ev_i < len(case["evidence"]):
                                    hint_text += f" (📎 증거{h['linked_evidence']}: {case['evidence'][ev_i]})"
                            break
                    if hint_text:
                        st.info(f"💡 {hint_text}")
                    else:
                        st.info("💡 이 시점에서 추가 힌트가 없습니다.")
                    inv["hint_ticket"] -= 1

            if inv.get("judge_favor", 0) > 0 and not st.session_state.game_over:
                if st.button("👨‍⚖️ 판사 호감 사용", key="use_favor"):
                    st.session_state.item_used_this_turn.append("judge_favor")
                    inv["judge_favor"] -= 1
                    st.success("다음 판정에서 +1 보너스가 적용됩니다.")

            st.markdown("---")
            if st.button("🔄 새 재판", use_container_width=True):
                for key in list(st.session_state.keys()):
                    if key != "profile":
                        del st.session_state[key]
                st.rerun()


        # 메인 영역
        st.title(f"⚖️ {case_key}")
        st.write(f"**{role}** vs **{opponent_name}** | 난이도: {difficulty} | 턴: {turn}")

        with st.expander("📋 사건 상세 개요", expanded=(turn == 0)):
            st.markdown(case.get("detail", case["summary"]))

        st.markdown("---")

        # 게임 종료 처리
        if st.session_state.game_over:
            won = score > 0
            exp_gained = calc_match_exp(score, turn, difficulty, won)

            # 결과 표시
            st.subheader("📜 판결")
            if score >= 10:
                st.balloons()
                st.success(f"🏆 완승! (+{score}) | +{exp_gained} EXP | +{exp_gained//2} 골드")
            elif score > 0:
                st.success(f"✅ 승소! (+{score}) | +{exp_gained} EXP | +{exp_gained//2} 골드")
            elif score <= -10:
                st.error(f"💀 완패... ({score}) | +{exp_gained} EXP")
            elif score < 0:
                st.warning(f"😥 패소... ({score}) | +{exp_gained} EXP")
            else:
                st.info(f"⚖️ 무승부 | +{exp_gained} EXP")

            # 프로필 업데이트 (1회만)
            if not st.session_state.get("result_saved"):
                profile["total_exp"] += exp_gained
                profile["total_games"] += 1
                if won:
                    profile["wins"] += 1
                    profile["gold"] += exp_gained // 2
                    profile["streak"] += 1
                    profile["max_streak"] = max(profile["max_streak"], profile["streak"])
                    if turn < profile["best_turns"]:
                        profile["best_turns"] = turn
                    if case_key not in profile["cases_won"]:
                        profile["cases_won"].append(case_key)
                    if st.session_state.objection_count == 0:
                        profile["perfect_win"] = True
                    if st.session_state.lowest_score <= -5:
                        profile["comeback_win"] = True
                    if difficulty == "지옥":
                        profile["hell_win"] = True
                    if difficulty == "어려움":
                        profile["hard_win"] = True
                else:
                    profile["losses"] += 1
                    profile["streak"] = 0

                profile["match_history"].append({
                    "case": case_key, "role": role, "difficulty": difficulty,
                    "turns": turn, "score": score, "won": won, "exp": exp_gained,
                })

                new_achs = check_achievements(profile)
                if new_achs:
                    profile["achievements"].extend(new_achs)
                    for a in new_achs:
                        st.toast(f"🏅 업적 달성! {ACHIEVEMENTS[a]['name']}")

                st.session_state.result_saved = True

            with st.spinner("재판장 최종 정리..."):
                final = get_judge_comment(st.session_state.messages, score)
            st.write(f"👨‍⚖️ **재판장**: {final}")
            st.markdown("---")

        # 대화 내역
        for i, msg in enumerate(st.session_state.messages):
            if isinstance(msg, HumanMessage):
                st.chat_message("user", avatar="🧑‍💼").write(msg.content)
            elif isinstance(msg, AIMessage):
                st.chat_message("assistant", avatar="⚔️").write(msg.content)
                pair_idx = i // 2
                if pair_idx < len(st.session_state.judge_comments):
                    jc = st.session_state.judge_comments[pair_idx]
                    if jc:
                        st.write(f"👨‍⚖️ {jc}")

        # 입력
        if not st.session_state.game_over:
            st.markdown("---")
            user_input = st.text_area(
                "발언을 입력하세요",
                key="court_input",
                placeholder="증거 번호를 인용하며 논리적으로 주장해보세요...",
                height=100,
            )

            col1, col2 = st.columns([1, 1])
            with col1:
                send = st.button("🗣️ 발언", type="primary", use_container_width=True)
            with col2:
                ask_judge = st.button("👨‍⚖️ 형세 확인", use_container_width=True, disabled=(turn < 2))

            if ask_judge and turn >= 2:
                with st.spinner("재판장 코멘트..."):
                    comment = get_judge_comment(st.session_state.messages, score)
                st.write(f"👨‍⚖️ **재판장**: {comment}")

            if send and user_input:
                st.session_state.messages.append(HumanMessage(content=user_input))
                st.session_state.turn += 1

                # 상대 응답
                opp_sys = get_opponent_prompt(role, case_key, difficulty)
                opp_msgs = [SystemMessage(content=opp_sys)] + st.session_state.messages
                with st.spinner(f"{opponent_name} 반격 중..."):
                    opp_reply = get_response(opp_msgs)
                st.session_state.messages.append(AIMessage(content=opp_reply))

                # 판정
                judgment = judge_turn(user_input, opp_reply, case_key, difficulty)
                turn_score = judgment.get("player_score", 0)

                # 아이템 보너스 적용
                if "judge_favor" in st.session_state.item_used_this_turn:
                    turn_score += 1
                    st.session_state.item_used_this_turn.remove("judge_favor")

                highlight = judgment.get("highlight", "")
                objection = judgment.get("objection", False)
                verdict_ready = judgment.get("verdict_ready", False)
                verdict = judgment.get("verdict", None)

                st.session_state.score += turn_score
                st.session_state.score_history.append(st.session_state.score)
                if st.session_state.score < st.session_state.lowest_score:
                    st.session_state.lowest_score = st.session_state.score
                if highlight:
                    st.session_state.highlights.append(highlight)
                if objection:
                    st.session_state.objection_count += 1

                # 판사 코멘트
                judge_comment = ""
                if objection:
                    judge_comment = f"⚠️ {judgment.get('reason', '논리적 허점이 있습니다.')}"
                elif st.session_state.turn % 3 == 0:
                    judge_comment = get_judge_comment(st.session_state.messages, st.session_state.score)
                st.session_state.judge_comments.append(judge_comment)

                # 종료 체크
                if verdict_ready and verdict:
                    st.session_state.game_over = True
                elif abs(st.session_state.score) >= 15:
                    st.session_state.game_over = True

                st.rerun()

            elif send and not user_input:
                st.warning("발언 내용을 입력하세요.")
