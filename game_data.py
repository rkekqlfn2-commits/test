"""
게임 데이터: 레벨, 경험치, 스킬, 상점, 업적 시스템
"""

# 레벨별 필요 누적 경험치
LEVEL_TABLE = [0, 50, 130, 250, 420, 650, 950, 1350, 1850, 2500, 3300]

# 레벨별 스킬
SKILLS = {
    1: {"name": "초보 변론", "emoji": "📢", "desc": "재판에 참여할 수 있다.", "effect": None},
    2: {"name": "증거 강조", "emoji": "🔍", "desc": "증거 인용 시 설득력 +1 보너스", "effect": "evidence_boost"},
    3: {"name": "이의제기", "emoji": "⚡", "desc": "1회 사용: 상대 발언 무효화 (점수 -2 방어)", "effect": "objection_shield"},
    5: {"name": "논리 연쇄", "emoji": "🔗", "desc": "연속 +3 이상 시 추가 +1 보너스", "effect": "combo_boost"},
    7: {"name": "심리 압박", "emoji": "🧠", "desc": "상대가 한 턴 약해짐 (다음 턴 상대 점수 -1)", "effect": "pressure"},
    10: {"name": "역전의 한수", "emoji": "🌟", "desc": "1회 사용: 불리할 때 점수 +5 역전", "effect": "reversal"},
}

# 상점 아이템
SHOP_ITEMS = {
    "hint_ticket": {
        "name": "💡 힌트 티켓",
        "desc": "사용 시 현재 상황에 맞는 전략 힌트 1개 제공",
        "price": 30,
        "max_own": 5,
    },
    "judge_favor": {
        "name": "👨‍⚖️ 판사의 호감",
        "desc": "다음 1턴 판정에서 +1 보너스",
        "price": 50,
        "max_own": 3,
    },
    "evidence_reveal": {
        "name": "🕵️ 숨겨진 증거",
        "desc": "사용 시 상대에게 불리한 추가 증거 1개 공개",
        "price": 80,
        "max_own": 2,
    },
    "second_chance": {
        "name": "🔄 재발언권",
        "desc": "이번 턴 결과가 마음에 안 들면 다시 발언 가능",
        "price": 100,
        "max_own": 1,
    },
    "immunity": {
        "name": "🛡️ 논리 방패",
        "desc": "다음 1턴 논리 허점 지적 무효화",
        "price": 60,
        "max_own": 3,
    },
}

# 업적 목록
ACHIEVEMENTS = {
    "first_win": {"name": "🏆 첫 승리", "desc": "첫 재판에서 승소", "condition": "wins >= 1"},
    "speed_10": {"name": "⚡ 10턴 승리", "desc": "10턴 이내 승리", "condition": "best_turns <= 10"},
    "speed_15": {"name": "🚀 15턴 승리", "desc": "15턴 이내 승리", "condition": "best_turns <= 15"},
    "speed_20": {"name": "🎯 20턴 승리", "desc": "20턴 이내 승리", "condition": "best_turns <= 20"},
    "win_3": {"name": "📈 3승 달성", "desc": "총 3번 승리", "condition": "wins >= 3"},
    "win_10": {"name": "🔥 10승 달성", "desc": "총 10번 승리", "condition": "wins >= 10"},
    "win_streak_3": {"name": "💪 3연승", "desc": "3번 연속 승리", "condition": "streak >= 3"},
    "win_streak_5": {"name": "💎 5연승", "desc": "5번 연속 승리", "condition": "streak >= 5"},
    "perfect": {"name": "💯 완벽한 논리", "desc": "논리 지적 0회로 승리", "condition": "perfect_win"},
    "comeback": {"name": "🔄 대역전", "desc": "-5 이하에서 역전 승리", "condition": "comeback_win"},
    "hard_clear": {"name": "😈 어려움 클리어", "desc": "어려움 난이도에서 승리", "condition": "hard_win"},
    "hell_clear": {"name": "👹 지옥 클리어", "desc": "지옥 난이도에서 승리", "condition": "hell_win"},
    "all_cases": {"name": "📚 전과목 이수", "desc": "모든 사건에서 1회 이상 승리", "condition": "all_cases_won"},
    "big_spender": {"name": "💰 큰 손", "desc": "상점에서 총 500 이상 사용", "condition": "total_spent >= 500"},
    "level_5": {"name": "⭐ 중급 변호사", "desc": "레벨 5 달성", "condition": "level >= 5"},
    "level_10": {"name": "👑 전설의 변호사", "desc": "레벨 10 달성", "condition": "level >= 10"},
}


def get_level(exp):
    """현재 레벨 계산"""
    for i in range(len(LEVEL_TABLE) - 1, -1, -1):
        if exp >= LEVEL_TABLE[i]:
            return i + 1
    return 1


def get_exp_for_next(level):
    """다음 레벨까지 필요 경험치"""
    if level >= len(LEVEL_TABLE):
        return 99999
    return LEVEL_TABLE[level]


def get_unlocked_skills(level):
    """현재 레벨에서 해금된 스킬 목록"""
    return {lv: skill for lv, skill in SKILLS.items() if lv <= level}


def calc_match_exp(score, turns, difficulty, won):
    """매치 종료 후 경험치 계산"""
    base = 20 if won else 5
    diff_mult = {"쉬움": 1.0, "보통": 1.5, "어려움": 2.0, "지옥": 3.0}
    score_bonus = max(0, score) * 2
    speed_bonus = max(0, (15 - turns)) * 2 if won else 0
    total = int((base + score_bonus + speed_bonus) * diff_mult.get(difficulty, 1.0))
    return total


def check_achievements(profile):
    """업적 달성 체크"""
    newly_unlocked = []
    level = get_level(profile.get("total_exp", 0))

    for key, ach in ACHIEVEMENTS.items():
        if key in profile.get("achievements", []):
            continue

        unlocked = False
        cond = ach["condition"]

        if cond == "wins >= 1" and profile.get("wins", 0) >= 1:
            unlocked = True
        elif cond == "wins >= 3" and profile.get("wins", 0) >= 3:
            unlocked = True
        elif cond == "wins >= 10" and profile.get("wins", 0) >= 10:
            unlocked = True
        elif cond == "best_turns <= 10" and profile.get("best_turns", 999) <= 10:
            unlocked = True
        elif cond == "best_turns <= 15" and profile.get("best_turns", 999) <= 15:
            unlocked = True
        elif cond == "best_turns <= 20" and profile.get("best_turns", 999) <= 20:
            unlocked = True
        elif cond == "streak >= 3" and profile.get("streak", 0) >= 3:
            unlocked = True
        elif cond == "streak >= 5" and profile.get("streak", 0) >= 5:
            unlocked = True
        elif cond == "perfect_win" and profile.get("perfect_win", False):
            unlocked = True
        elif cond == "comeback_win" and profile.get("comeback_win", False):
            unlocked = True
        elif cond == "hard_win" and profile.get("hard_win", False):
            unlocked = True
        elif cond == "hell_win" and profile.get("hell_win", False):
            unlocked = True
        elif cond == "all_cases_won" and len(profile.get("cases_won", [])) >= 3:
            unlocked = True
        elif cond == "total_spent >= 500" and profile.get("total_spent", 0) >= 500:
            unlocked = True
        elif cond == "level >= 5" and level >= 5:
            unlocked = True
        elif cond == "level >= 10" and level >= 10:
            unlocked = True

        if unlocked:
            newly_unlocked.append(key)

    return newly_unlocked
