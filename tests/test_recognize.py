from captions.recognize import glossary


def test_glossary_keeps_names_and_odd_spellings_only():
    script = (
        "Star Wars: Galactic Racer is a roguelike racing game. I think it's great, "
        "and I'm playing it on PS5 with Ben. Try CapCut on the GPU. Overall, I like the Star Wars universe."
    )
    assert glossary(script) == "Star Wars Galactic Racer, PS5, Ben, CapCut, GPU, Star Wars"


def test_glossary_never_contains_sentence_initial_words_or_running_text():
    assert glossary("Today we talk. Then we leave. What? Oh, nice.") == ""


def test_glossary_deduplicates():
    assert glossary("Ask Ben. Then ask Ben again, Ben.") == "Ben"
