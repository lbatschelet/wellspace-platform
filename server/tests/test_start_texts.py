"""The texts that Wellspace brings along for the survey app."""

import re

from wellspace.wording.start import START


def test_the_start_texts_are_complete_and_keep_their_gaps() -> None:
    for key, texts in START.items():
        assert list(texts) == ["de", "en", "fr", "it"], key
        assert all(text.strip() for text in texts.values()), key
        assert len({tuple(sorted(re.findall(r"\{\w+\}", text))) for text in texts.values()}) == 1, key
    assert "ß" not in "".join(texts["de"] for texts in START.values())
