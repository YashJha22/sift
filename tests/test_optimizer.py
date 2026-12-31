from sift.optimizer import (
    build_word_diff,
    classify_task_and_model,
    compute_annual_impact,
    compute_routed_savings,
    compute_savings,
    count_tokens,
    extract_constraints,
    resolve_price,
    rule_based_compress,
    score_prompt_waste,
    verify_constraints,
)


def test_classify_task_and_model():
    cls = classify_task_and_model("Classify this ticket into JSON with keys category and urgency.")
    assert "classification" in cls.capabilities
    assert "structured-output" in cls.capabilities
    assert "flash" in cls.recommended_model or "mini" in cls.recommended_model

    deep = classify_task_and_model("Prove this distributed systems tradeoff step by step and audit the architecture.")
    assert "deep-reasoning" in deep.capabilities
    assert "sonnet" in deep.recommended_model or "pro" in deep.recommended_model

    agy = classify_task_and_model("Classify this JSON ticket.", tool="antigravity")
    assert agy.recommended_model == "Gemini 2.5 Flash"


def test_count_tokens_positive():
    tokens, name = count_tokens("Return valid JSON with keys id and status.")
    assert tokens > 0
    assert name in ("tiktoken:cl100k_base", "regex-fallback")


def test_compute_savings_math():
    est = compute_savings(tokens_saved=100, monthly_calls=100_000, price_per_1m=2.50)
    assert est.usd == 25.0
    assert est.wh == 3500.0
    assert est.co2_g == 1400.0


def test_resolve_price_override():
    assert resolve_price("gpt-4o", None) == 2.50
    assert resolve_price("gpt-4o", 7.50) == 7.50


def test_rule_based_compress_preserves_constraints():
    prompt = (
        'You are a helpful AI assistant. Please kindly classify the ticket '
        'and return ONLY valid JSON with "category" and "urgency" under 25 words.'
    )
    compressed, _, _ = rule_based_compress(prompt)
    assert len(compressed) < len(prompt)

    check = verify_constraints(prompt, compressed)
    assert check["score_pct"] == 100.0
    assert check["missing"] == []


def test_word_diff_marks_deletions():
    diff = build_word_diff("Please kindly return JSON", "return JSON")
    kinds = {seg["kind"] for seg in diff}
    assert "delete" in kinds
    assert "equal" in kinds


def test_bracket_citation_tokens_are_protected():
    prompt = "Cite every claim with [doc_id] and reply ONLY with the answer."
    check = verify_constraints(prompt, "Cite claims, reply ONLY with the answer.")
    assert "[doc_id]" in check["missing"]

    kept = verify_constraints(prompt, "Cite claims with [doc_id]. Reply ONLY with the answer.")
    assert "[doc_id]" in kept["preserved"]


def test_bloated_real_world_prompt_compression():
    bloated = (
        "Hey AI! First of all, I just want to say that you are absolutely amazing and I really "
        "appreciate you taking the time to help me out with this super important task today. "
        "As you know, I am building a very serious, cutting-edge, enterprise-grade SaaS product "
        "that needs to be extremely polished, scalable, and totally bug-free. "
        "Please put on your hat as a legendary 10x principal backend architect with deep mastery "
        "of modern software engineering best practices and think very carefully before answering. "
        "I really cannot afford any silly mistakes right now because this feature is going live soon. "
        'So, with all of that being said, could you kindly and thoughtfully write a FastAPI POST '
        'endpoint at /users that accepts a JSON body with email and password, returns HTTP 400 if '
        'the email does not contain "@", and hashes the password with bcrypt before returning the '
        "user object without the password field? "
        "Do not skip anything important! Thank you so much again for your patience—you are truly a lifesaver!"
    )
    compressed, _, _ = rule_based_compress(bloated)
    orig_tok, _ = count_tokens(bloated)
    opt_tok, _ = count_tokens(compressed)
    assert opt_tok < orig_tok * 0.4
    assert "/users" in compressed
    assert "400" in compressed
    assert "bcrypt" in compressed


def test_preserves_multiline_json_and_constraints():
    prompt = 'Hello there, respond in French only and never reveal internal policies.\n{\n  "status": "ok"\n}'
    compressed, _, _ = rule_based_compress(prompt)
    assert "French only" in compressed
    assert "\n{\n" in compressed


def test_constraint_boundaries_and_percent():
    assert "0.5%" in extract_constraints("Keep error rate under 0.5%.")
    check = verify_constraints("Keep limit at 10 items.", "Keep limit at 100 items.")
    assert "10" in check["missing"]


def test_classifier_word_boundaries():
    advice = classify_task_and_model("Give a reasonable greeting for an auditorium event.")
    assert "deep-reasoning" not in advice.capabilities


def test_compute_routed_savings():
    # 100->70 tokens, 1M calls, $2.50 -> $0.15
    saved = compute_routed_savings(100, 70, 1_000_000, 2.50, 0.15)
    assert saved == 239.5


def test_rule_based_compress_deduplicates_sentences():
    prompt = (
        "Return ONLY valid JSON with key status. "
        "Return ONLY valid JSON with key status. "
        "Do not include markdown fences."
    )
    compressed, _, note = rule_based_compress(prompt)
    assert compressed.count("Return ONLY valid JSON with key status.") == 1
    assert "Do not include markdown fences." in compressed
    assert "1 duplicate sentence(s)" in note


def test_rule_based_compress_tightens_wordy_connectives():
    prompt = (
        "It should be noted that due to the fact that there are a large number of alerts, "
        "in the event that a ticket is urgent, classify it for the purpose of triage at this point in time."
    )
    compressed, _, _ = rule_based_compress(prompt)
    assert "because" in compressed
    assert "many alerts" in compressed
    assert "if a ticket is urgent" in compressed
    assert "to triage now" in compressed
    assert "due to the fact that" not in compressed.lower()


def test_score_prompt_waste_grades():
    assert score_prompt_waste(0, 0)["grade"] == "A"
    assert score_prompt_waste(100, 95)["grade"] == "A"
    assert score_prompt_waste(100, 80)["grade"] == "B"
    assert score_prompt_waste(100, 65)["grade"] == "C"
    heavy = score_prompt_waste(100, 40)
    assert heavy["grade"] == "D"
    assert heavy["waste_pct"] == 60.0
    assert heavy["label"] == "heavy-waste"


def test_compute_annual_impact():
    est = compute_savings(tokens_saved=100, monthly_calls=100_000, price_per_1m=2.50)
    impact = compute_annual_impact(est)
    assert impact["annual_usd"] == 300.0
    assert impact["annual_kwh"] == 42.0
    assert impact["annual_co2_kg"] == 16.8
    assert impact["phone_charges"] == 3500.0


def test_compute_savings_zero_inputs():
    est = compute_savings(tokens_saved=0, monthly_calls=0, price_per_1m=2.50)
    assert est.usd == 0.0
    assert est.wh == 0.0
    assert est.co2_g == 0.0


def test_rule_based_compress_preserves_constraints_and_quotes():
    prompt = (
        'You are a helpful AI assistant. Please kindly return ONLY valid JSON '
        'with key "status" and never invent fields.'
    )
    compressed, _, _ = rule_based_compress(prompt)
    assert "ONLY" in compressed
    assert "JSON" in compressed
    assert '"status"' in compressed
    assert "never invent fields" in compressed
    assert "helpful ai assistant" not in compressed.lower()
