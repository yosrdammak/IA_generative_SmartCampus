POINTS_PER_QUESTION = 1


def public_questions(questions: list[dict]) -> list[dict]:
    return [
        {
            "question": item["question"],
            "options": item["options"],
            "category": item["category"],
            "difficulty": item["difficulty"],
            "points": POINTS_PER_QUESTION,
        }
        for item in questions
    ]


def evaluate_answers(questions: list[dict], answers: list[int]) -> tuple[int, dict]:
    score = 0
    categories: dict[str, dict[str, int]] = {}
    question_results = []
    for question, selected in zip(questions, answers):
        correct = selected == question["answer"]
        points = question.get("points", POINTS_PER_QUESTION)
        earned = points if correct else 0
        score += int(correct)
        category = question.get("category", "Général")
        category_result = categories.setdefault(
            category, {"earned_points": 0, "total_points": 0, "correct": 0, "total": 0}
        )
        category_result["earned_points"] += earned
        category_result["total_points"] += points
        category_result["correct"] += int(correct)
        category_result["total"] += 1
        question_results.append({
            "question": question["question"],
            "category": category,
            "difficulty": question.get("difficulty", "Fondamental"),
            "selected_answer": question["options"][selected],
            "correct_answer": question["options"][question["answer"]],
            "correct": correct,
            "earned_points": earned,
            "total_points": points,
            "explanation": question.get("explanation", ""),
        })

    total_points = sum(item["total_points"] for item in categories.values())
    percentage = (
        round(100 * sum(item["earned_points"] for item in categories.values()) / total_points)
        if total_points
        else 0
    )
    if percentage >= 70:
        level = "Acquis"
    elif percentage >= 40:
        level = "En progression"
    else:
        level = "À renforcer"

    category_scores = [
        {
            "category": category,
            **scores,
            "percentage": round(100 * scores["earned_points"] / scores["total_points"])
            if scores["total_points"]
            else 0,
        }
        for category, scores in sorted(categories.items())
    ]
    weak_categories = [
        item["category"] for item in category_scores if item["percentage"] < 70
    ]
    recommendation = (
        f"Réviser en priorité : {', '.join(weak_categories)}."
        if weak_categories
        else "Bon résultat sur les compétences évaluées. Continuez à approfondir cette orientation."
    )
    return score, {
        "score": score,
        "total": len(questions),
        "earned_points": sum(item["earned_points"] for item in category_scores),
        "total_points": total_points,
        "percentage": percentage,
        "level": level,
        "category_scores": category_scores,
        "question_results": question_results,
        "recommendation": recommendation,
        "criteria": "Une réponse exacte vaut 1 point; une réponse incorrecte vaut 0 point.",
    }
