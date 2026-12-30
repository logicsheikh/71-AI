from dataset.processors.language import (
    analyze_script,
    detect_language,
    language_ratio,
    min_ratio_key,
)


def test_analyze_bangla_text():
    stats = analyze_script("বাংলা ভাষা একটি সুন্দর ভাষা।")
    assert stats["bengali_letters"] > 0
    assert stats["latin_letters"] == 0
    assert stats["bengali_ratio"] == 1.0
    assert detect_language(stats) == "bn"


def test_analyze_english_text():
    stats = analyze_script("This is an English sentence about language models.")
    assert stats["latin_letters"] > 0
    assert stats["bengali_letters"] == 0
    assert stats["latin_ratio"] == 1.0
    assert detect_language(stats) == "en"


def test_mixed_text_dominant_script_wins():
    stats = analyze_script("বাংলা ভাষা একটি সুন্দর এবং সমৃদ্ধ ভাষা English words")
    assert stats["bengali_letters"] > stats["latin_letters"]
    assert detect_language(stats) == "bn"
    assert 0 < language_ratio(stats, "en") < 1


def test_no_letters_returns_none():
    stats = analyze_script("12345 !!! ৬৭৮৯")
    assert stats["total_letters"] == 0
    assert detect_language(stats) is None
    assert language_ratio(stats, "bn") == 0.0


def test_min_ratio_keys():
    assert min_ratio_key("bn") == "min_bengali_ratio"
    assert min_ratio_key("en") == "min_latin_ratio"
