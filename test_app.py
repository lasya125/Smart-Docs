"""Streamlit smoke tests for the main navigation pages."""

import unittest

from streamlit.testing.v1 import AppTest


class AppPageTests(unittest.TestCase):
    def test_all_navigation_pages_render(self):
        for page in ["Overview", "Suppliers", "Invoices & payments", "Procurement", "Distributors & orders", "Expenses & budgets"]:
            with self.subTest(page=page):
                app = AppTest.from_file("app.py").run(timeout=20)
                next(button for button in app.button if button.label == page).click().run(timeout=20)
                self.assertEqual(len(app.exception), 0, "\n".join(item.message for item in app.exception))

    def test_database_clear_requires_confirmation_and_refreshes_overview(self):
        app = AppTest.from_file("app.py").run(timeout=20)
        confirm = next(item for item in app.checkbox if item.label == "I understand this permanently deletes all local records")
        reset = next(item for item in app.button if item.label == "Clear all database records")
        self.assertTrue(reset.disabled)
        confirm.set_value(True).run(timeout=20)
        reset = next(item for item in app.button if item.label == "Clear all database records")
        self.assertFalse(reset.disabled)
        reset.click().run(timeout=20)
        self.assertTrue(any(item.value == "Business overview" for item in app.title))
        self.assertTrue(any("Database cleared. Verified 0 records" in item.value for item in app.success))
        self.assertEqual(len(app.exception), 0, "\n".join(item.message for item in app.exception))


if __name__ == "__main__":
    unittest.main()
