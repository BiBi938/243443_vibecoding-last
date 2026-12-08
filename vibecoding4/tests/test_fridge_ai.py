"""fridge_ai의 응답 해석 테스트. API를 부르지 않는다.  실행: python -m unittest discover tests"""
import io
import unittest

from PIL import Image

import fridge_ai


class ExtractJsonTest(unittest.TestCase):
    def test_plain_array(self):
        self.assertEqual(fridge_ai.extract_json('[{"name": "달걀"}]'), [{"name": "달걀"}])

    def test_code_block_with_explanation(self):
        text = '사진을 보니 다음과 같아요.\n```json\n[{"name": "당근", "quantity": "2개"}]\n```\n참고하세요!'
        self.assertEqual(fridge_ai.extract_json(text), [{"name": "당근", "quantity": "2개"}])

    def test_think_block_removed(self):
        text = '<think>[생각 중] 달걀이 보인다</think>[{"name": "달걀"}]'
        self.assertEqual(fridge_ai.extract_json(text), [{"name": "달걀"}])

    def test_not_json(self):
        self.assertIsNone(fridge_ai.extract_json("재료를 찾지 못했어요"))


class NormalizeTest(unittest.TestCase):
    def test_dedupe_and_category(self):
        raw = [{"name": "달걀", "quantity": "6개", "category": "달걀"},
               {"name": "달 걀", "category": "달걀"},
               {"name": "당근", "category": "뿌리채소"},
               "사과", {"quantity": "1개"}]
        result = fridge_ai.normalize_ingredients(raw)
        self.assertEqual([r["name"] for r in result], ["달걀", "당근", "사과"])
        self.assertEqual(result[1]["category"], "기타")  # 목록에 없는 분류는 기타
        self.assertEqual(result[2]["quantity"], "")

    def test_text_fallback(self):
        result = fridge_ai.normalize_ingredients("- 달걀\n- 당근, 마늘\n1. 사과")
        self.assertEqual([r["name"] for r in result], ["달걀", "당근", "마늘", "사과"])


class PrepareImageTest(unittest.TestCase):
    def test_resize_and_jpeg(self):
        buf = io.BytesIO()
        Image.new("RGBA", (3000, 1500), (255, 0, 0, 128)).save(buf, format="PNG")
        out = fridge_ai.prepare_image(buf.getvalue())
        with Image.open(io.BytesIO(out)) as img:
            self.assertEqual(img.format, "JPEG")
            self.assertEqual(max(img.size), fridge_ai.MAX_SIDE_PX)


if __name__ == "__main__":
    unittest.main()
