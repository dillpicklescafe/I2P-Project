import copy
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from app import create_app
from exercise_search import ExerciseIndex, edit_distance, library_index, parse_query, terms
from exercises import exercises


def movement(identifier, name, equipment=(), areas=(), goals=(), **kwargs):
    return dict(id=identifier,name=name,equipment=list(equipment),body_area=list(areas),goals=list(goals),
                type="strength",movement_type="push",**kwargs)


class ExerciseSearchTests(TestCase):
    def setUp(self):
        self.records = [movement(2,"Floor Push-up",areas=("chest","triceps")),
                        movement(1,"Wall Push-up",("wall",),("chest",),("accessibility",)),
                        movement(3,"Dumbbell Press",("dumbbells",),("chest",),("upper_body_strength",)),
                        movement(4,"Standing Calf Raise",areas=("calves",)),
                        movement(5,"Crunch",areas=("core",)),
                        movement(6,"Inverted Row",("bar",),("back",))]
        self.index = ExerciseIndex(self.records)

    def ids(self, query):
        return [item["id"] for item in self.index.search(query)]

    def test_literal_results_keep_relative_catalog_order(self):
        self.assertEqual(self.index.search("push-up"),
                         [{"id":2,"reason":"literal"},{"id":1,"reason":"literal"}])

    def test_hyphen_variants_accents_and_colloquial_equivalents(self):
        for query in ("PÚSHUP", "press ups", "ＰＵＳＨＵＰ", "push  up"):
            with self.subTest(query=query):
                self.assertEqual(self.ids(query), [2,1])

    def test_field_terms_can_combine_with_title_words(self):
        self.assertEqual(self.ids("wall for pushup"), [1])
        self.assertEqual(self.ids("upper body press"), [3])
        self.assertEqual(self.ids("low bar back"), [6])
        self.assertEqual(self.ids("hand weights chest"), [3])

    def test_equipment_metadata_matches_without_relabelling_exercises(self):
        self.assertIn(4, self.ids("no equipment calf"))
        self.assertNotIn(3, self.ids("bodyweight"))
        self.assertEqual(self.ids("dumbbells"), [3])
        self.assertEqual(self.ids("lower abs"), [5])

    def test_transposition_and_missing_character_are_bounded(self):
        self.assertEqual(self.index.search("dumbbll press")[0], {"id":3,"reason":"spelling"})
        self.assertEqual(self.ids("inveretd row"), [6])
        self.assertEqual(self.ids("qzvx"), [])
        self.assertEqual(self.ids("inveretd cthes"), [])

    def test_misspelled_equipment_does_not_expand_beyond_matching_title(self):
        extended = ExerciseIndex(self.records + [movement(7,"Chest Press",("dumbbells",),("chest",))])
        self.assertEqual([hit["id"] for hit in extended.search("dumbbll chest")], [3])

    def test_empty_invalid_overlong_and_punctuation_only(self):
        self.assertEqual(self.ids("   "), [])
        self.assertEqual(self.ids("?!"), [])
        for value in ([], None, "a"*97, " ".join(f"x{i}" for i in range(13))):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_query(value)

    def test_normalization_is_deterministic_and_does_not_mutate_records(self):
        saved = copy.deepcopy(self.records)
        self.assertEqual(terms("FLOOR—PRESS-UP"), ("floor","push","up"))
        self.assertEqual(parse_query("pushup pushup")[1], ("push","up"))
        self.assertEqual(self.index.search("press up"), ExerciseIndex(self.records).search("press up"))
        self.assertEqual(self.records, saved)

    def test_duplicate_catalog_ids_are_detected(self):
        with self.assertRaisesRegex(ValueError, "unique"):
            ExerciseIndex(self.records + [self.records[0]])

    def test_bounded_edit_distance_matches_independent_small_matrix(self):
        def reference(left, right):
            rows = [[0]*(len(right)+1) for _ in range(len(left)+1)]
            for i in range(len(left)+1):
                rows[i][0] = i
            for j in range(len(right)+1):
                rows[0][j] = j
            for i, lvalue in enumerate(left,1):
                for j, rvalue in enumerate(right,1):
                    options = [rows[i-1][j]+1, rows[i][j-1]+1, rows[i-1][j-1]+(lvalue!=rvalue)]
                    if i>1 and j>1 and lvalue==right[j-2] and rvalue==left[i-2]:
                        options.append(rows[i-2][j-2]+1)
                    rows[i][j] = min(options)
            return rows[-1][-1]
        words = [""] + ["".join(parts) for n in range(1,5) for parts in product("ab",repeat=n)]
        for left,right in product(words,repeat=2):
            expected = reference(left,right)
            for limit in (0,1,2):
                self.assertEqual(edit_distance(left,right,limit), expected if expected<=limit else None,
                                 (left,right,limit))

    def test_actual_catalog_retains_every_literal_match(self):
        index = library_index()
        for exercise in exercises:
            query = exercise["name"]
            expected = [e["id"] for e in exercises if query.lower() in e["name"].lower()]
            self.assertEqual([hit["id"] for hit in index.search(query) if hit["reason"]=="literal"], expected)
            self.assertEqual(len({hit["id"] for hit in index.search(query)}),len(index.search(query)))


class ExerciseSearchApiTests(TestCase):
    def setUp(self):
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.app=create_app(dict(TESTING=True,DATABASE=str(Path(folder.name)/"library.sqlite")))
        self.client=self.app.test_client()

    def sign_in(self):
        response=self.client.post("/api/auth/register",json=dict(username="search_user",password="local-search-pass",
                                                                 first_name="Search",last_name="Test"))
        self.assertEqual(response.status_code,201)

    def test_search_follows_existing_authentication_gate(self):
        self.assertEqual(self.client.get("/api/library/search?q=pushup").status_code,401)
        self.sign_in()
        response=self.client.get("/api/library/search?q=pushup")
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.headers["Cache-Control"],"private, no-store")
        allowed={exercise["id"] for exercise in self.client.get("/api/library").json["exercises"]}
        results=response.json["matches"]
        self.assertTrue(results)
        self.assertTrue(all(hit["id"] in allowed for hit in results))

    def test_malformed_and_duplicate_queries_are_rejected(self):
        self.sign_in()
        for url in ("/api/library/search?q="+("a"*100),"/api/library/search?q=row&q=hold","/api/library/search"):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code,400)

    def test_search_failure_does_not_change_existing_library_contract(self):
        self.sign_in()
        before=self.client.get("/api/library").json
        with patch("exercise_search.library_index",side_effect=RuntimeError("fixture-only detail")):
            response=self.client.get("/api/library/search?q=pushup")
        self.assertEqual(response.status_code,503)
        self.assertNotIn("fixture-only", response.get_data(as_text=True))
        self.assertEqual(self.client.get("/api/library").json,before)
