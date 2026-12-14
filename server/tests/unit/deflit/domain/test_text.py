from deflit.domain.text import Morpheme


def test_morpheme_exposes_pos1_conj_type_and_conj_form() -> None:
    # Given: 「読ん」(五段-マ行の連用形-撥音便)
    morpheme = Morpheme(
        surface="読ん",
        dictionary_form="読む",
        normalized_form="読む",
        pos=("動詞", "一般", "*", "*", "五段-マ行", "連用形-撥音便"),
        is_oov=False,
    )

    # Then
    assert morpheme.pos1 == "動詞"
    assert morpheme.conj_type == "五段-マ行"
    assert morpheme.conj_form == "連用形-撥音便"


def test_uninflected_morpheme_has_asterisk_conj() -> None:
    morpheme = Morpheme("猫", "猫", "猫", ("名詞", "普通名詞", "一般", "*", "*", "*"), is_oov=False)
    assert (morpheme.conj_type, morpheme.conj_form) == ("*", "*")
