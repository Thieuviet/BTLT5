import unittest

from sentiment.preprocessing import preprocess


class PreprocessingTests(unittest.TestCase):
    def test_normalizes_and_segments_vietnamese_compounds(self):
        self.assertEqual(preprocess("Sản phẩm đẹp!"), "sản_phẩm đẹp")

    def test_empty_text_stays_empty(self):
        self.assertEqual(preprocess(" !!! "), "")


if __name__ == "__main__":
    unittest.main()
