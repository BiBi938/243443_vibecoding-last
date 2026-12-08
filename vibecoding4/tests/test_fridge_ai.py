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


class RecipeTest(unittest.TestCase):
    def test_normalize_fills_defaults(self):
        raw = [{"name": "달걀말이", "time_min": "15분", "difficulty": "아주 쉬움", "cuisine": "한식",
                "ingredients": "달걀 3개\n당근 약간", "steps": ["1. 달걀을 푼다", "2) 부친다"]},
               {"name": "빈 레시피", "steps": []},
               {"steps": ["이름 없음"]}]
        result = fridge_ai.normalize_recipes(raw)
        self.assertEqual(len(result), 1)
        r = result[0]
        self.assertEqual(r["time_min"], 15)
        self.assertEqual(r["difficulty"], "보통")  # 목록에 없는 값
        self.assertEqual(r["ingredients"], ["달걀 3개", "당근 약간"])
        self.assertEqual(r["steps"], ["달걀을 푼다", "부친다"])
        self.assertEqual(r["missing"], [])
        self.assertIsNone(r["calories_kcal"])

    def test_wrapped_object(self):
        raw = {"recipes": [{"name": "당근볶음", "steps": ["썬다", "볶는다"]}]}
        self.assertEqual(fridge_ai.normalize_recipes(raw)[0]["cuisine"], "기타")

    def test_retry_on_broken_format(self):
        from unittest import mock
        replies = iter([("죄송해요, 형식을 못 맞췄어요", {}),
                        ('[{"name": "오렌지 샐러드", "steps": ["자른다", "섞는다"]}]', {})])
        with mock.patch.object(fridge_ai, "chat", lambda *a, **k: next(replies)), \
             mock.patch.object(fridge_ai, "get_model", lambda name: "fake"):
            result = fridge_ai.generate_recipes(["오렌지", {"name": "사과"}])
        self.assertEqual([r["name"] for r in result["recipes"]], ["오렌지 샐러드"])

    def test_empty_ingredients(self):
        with self.assertRaises(ValueError):
            fridge_ai.generate_recipes([" ", ""])


if __name__ == "__main__":
    unittest.main()
