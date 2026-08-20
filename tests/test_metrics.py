from fetcher import metrics

SIMPLE = "The cat sat. The dog ran. I like tea."
COMPLEX = ("Notwithstanding unprecedented macroeconomic volatility, "
           "the proliferation of sophisticated computational methodologies "
           "has fundamentally transformed contemporary epistemological paradigms.")


def test_avg_sentence_len():
    assert metrics.avg_sentence_len(SIMPLE) == 3.0


def test_fk_grade_orders_texts_by_complexity():
    assert metrics.fk_grade(COMPLEX) > metrics.fk_grade(SIMPLE)


def test_rare_word_ratio_bounds_and_ordering():
    simple_r = metrics.rare_word_ratio(SIMPLE)
    complex_r = metrics.rare_word_ratio(COMPLEX)
    assert 0.0 <= simple_r <= 1.0
    assert complex_r > simple_r


def test_compute_metrics_keys():
    m = metrics.compute_metrics(SIMPLE)
    assert set(m) == {"avg_sentence_len", "rare_word_ratio", "fk_grade"}
