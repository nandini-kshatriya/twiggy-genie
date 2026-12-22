from app.agent.nlu import parse


def test_hinglish_yes_replies():
    for text in ["haan kar do", "haan, order kar do", "order kar do", "kar dijiye"]:
        p = parse(text)
        assert p.affirm and not p.deny, text


def test_hinglish_no_replies():
    for text in ["abhi nahi", "abhi nahin", "nahi chahiye"]:
        p = parse(text)
        assert p.deny and not p.affirm, text


def test_plain_haan_is_yes():
    p = parse("haan")
    assert p.affirm and not p.deny


def test_hinglish_allergy_phrases():
    assert parse("mujhe badam se allergy hai, kuch meetha").allergens == {"tree_nut"}
    assert parse("jhinga mat dalna").allergens == {"shellfish"}
    assert parse("anda nahi khata, dinner chahiye").allergens == {"egg"}
