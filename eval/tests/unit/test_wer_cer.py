"""Unit tests for WER/CER scoring."""

from __future__ import annotations

import pytest

from eval.scoring.wer_cer import score_wer_cer, score_wer_cer_detailed


pytestmark = pytest.mark.unit


class TestWERCER:
    """Tests for WER/CER calculations."""

    def test_perfect_match(self):
        """Identical texts should give WER=0, CER=0."""
        ref = "ek kilo chocolate cake kal shaam paanch baje"
        hyp = "ek kilo chocolate cake kal shaam paanch baje"
        wer, cer = score_wer_cer(ref, hyp)
        assert wer == 0.0
        assert cer == 0.0

    def test_single_substitution(self):
        """One word substitution should give WER=1/n."""
        ref = "ek kilo chocolate cake"
        hyp = "do kilo chocolate cake"  # ek -> do
        wer, cer = score_wer_cer(ref, hyp)
        assert wer == pytest.approx(0.25, rel=0.1)  # 1/4 words
        assert cer > 0.0

    def test_deletion(self):
        """Missing word should count as deletion."""
        ref = "ek kilo chocolate cake kal"
        hyp = "ek kilo chocolate cake"  # missing "kal"
        wer, cer = score_wer_cer(ref, hyp)
        assert wer == pytest.approx(0.2, rel=0.1)  # 1/5 words

    def test_insertion(self):
        """Extra word should count as insertion."""
        ref = "ek kilo chocolate cake"
        hyp = "ek kilo chocolate cake kal"  # extra "kal"
        wer, cer = score_wer_cer(ref, hyp)
        assert wer == pytest.approx(0.25, rel=0.1)  # 1/4 words in ref

    def test_case_insensitive(self):
        """WER should be case insensitive."""
        ref = "EK KILO CHOCOLATE CAKE"
        hyp = "ek kilo chocolate cake"
        wer, cer = score_wer_cer(ref, hyp)
        assert wer == 0.0

    def test_punctuation_ignored(self):
        """Punctuation should be ignored."""
        ref = "ek kilo chocolate cake, kal shaam paanch baje."
        hyp = "ek kilo chocolate cake kal shaam paanch baje"
        wer, cer = score_wer_cer(ref, hyp)
        assert wer == 0.0

    def test_hindi_text(self):
        """WER should work with Devanagari."""
        ref = "डेढ़ किलो वनीला केक परसों सुबह ग्यारह बजे"
        hyp = "डेढ़ किलो वनीला केक परसों सुबह ग्यारह बजे"
        wer, cer = score_wer_cer(ref, hyp)
        assert wer == 0.0

    def test_bengali_text(self):
        """WER should work with Bengali script."""
        ref = "আমার আড়াই কেজি চকলেট কেক লাগবে"
        hyp = "আমার আড়াই কেজি চকলেট কেক লাগবে"
        wer, cer = score_wer_cer(ref, hyp)
        assert wer == 0.0

    def test_detailed_output(self):
        """Detailed output should include all measures."""
        ref = "ek kilo cake"
        hyp = "do kilo cake"
        detailed = score_wer_cer_detailed(ref, hyp)
        assert "wer" in detailed
        assert "cer" in detailed
        assert "hits" in detailed
        assert "substitutions" in detailed
        assert "deletions" in detailed
        assert "insertions" in detailed
        assert detailed["substitutions"] == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])