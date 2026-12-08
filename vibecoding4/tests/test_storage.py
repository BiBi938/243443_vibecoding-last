"""storage(로그인·레시피 저장) 테스트. 임시 폴더를 data/ 대신 쓴다."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import storage

RECIPE = {"name": "당근 달걀볶음", "cuisine": "한식", "ingredients": ["당근 1개", "달걀 3개"], "steps": ["볶는다"]}


class StorageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        patcher = mock.patch.object(storage, "DATA_DIR", Path(self.tmp.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.tmp.cleanup)

    def test_demo_and_login(self):
        storage.ensure_demo_user()
        storage.ensure_demo_user()  # 두 번 불러도 그대로
        user = storage.authenticate("demo", "demo1234")
        self.assertEqual(user["nickname"], storage.DEMO_NICKNAME)
        with self.assertRaises(storage.AuthError):
            storage.authenticate("demo", "wrong")
        raw = (Path(self.tmp.name) / "users.json").read_text(encoding="utf-8")
        self.assertNotIn("demo1234", raw)  # 비밀번호 원문은 저장하지 않음

    def test_signup_rules(self):
        with self.assertRaises(storage.AuthError):
            storage.create_user("a!", "123456", "x")
        with self.assertRaises(storage.AuthError):
            storage.create_user("yurim", "123", "x")
        with self.assertRaises(storage.AuthError):
            storage.create_user("yurim", "123456", "x", password_confirm="654321")
        storage.create_user("yurim", "123456", "유림")
        with self.assertRaises(storage.AuthError):
            storage.create_user("YURIM", "123456", "다른 사람")

    def test_recipes_per_user_and_stats(self):
        self.assertTrue(storage.save_recipe("a", RECIPE, ["당근", "달걀"]))
        self.assertFalse(storage.save_recipe("a", RECIPE, ["당근"]))  # 같은 요리명
        storage.save_recipe("a", {**RECIPE, "name": "사과 샐러드", "cuisine": "양식"}, ["사과", "달걀"])
        self.assertEqual(storage.list_recipes("b"), [])  # 다른 사용자에게는 안 보임
        items = storage.list_recipes("a")
        self.assertEqual([r["name"] for r in items], ["사과 샐러드", "당근 달걀볶음"])
        self.assertEqual([r["name"] for r in storage.list_recipes("a", "샐러")], ["사과 샐러드"])

        storage.mark_cooked("a", items[1]["id"])
        storage.mark_cooked("a", items[1]["id"])
        stats = storage.dashboard_stats("a")
        self.assertEqual(stats["saved"], 2)
        self.assertEqual(stats["cooked"], 2)
        self.assertEqual(stats["top_ingredients"][0], ("달걀", 2))
        self.assertEqual(stats["cuisines"], {"한식": 1, "양식": 1})

        self.assertTrue(storage.delete_recipe("a", items[0]["id"]))
        self.assertFalse(storage.delete_recipe("a", "없는id"))
        self.assertEqual(storage.dashboard_stats("a")["saved"], 1)

    def test_ingredient_name(self):
        self.assertEqual(storage.ingredient_name("달걀 3개"), "달걀")
        self.assertEqual(storage.ingredient_name("당근(중) 1/2개"), "당근")
        self.assertEqual(storage.ingredient_name("오렌지 주스 100ml"), "오렌지 주스")
        self.assertEqual(storage.ingredient_name("소금 약간"), "소금")

    def test_broken_file_kept(self):
        Path(self.tmp.name, "recipes.json").write_text("{깨짐", encoding="utf-8")
        self.assertEqual(storage.list_recipes("a"), [])
        self.assertTrue(list(Path(self.tmp.name).glob("recipes.broken-*.json")))


if __name__ == "__main__":
    unittest.main()
