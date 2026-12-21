import os
import tempfile
import unittest

import auth


class OwnerResetTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ[auth.DATA_DIR_ENV] = self.tmp.name
        os.environ.pop("DESLAB_OWNER_RESET", None)
        auth.ensure_store()

    def tearDown(self):
        os.environ.pop(auth.DATA_DIR_ENV, None)
        os.environ.pop("DESLAB_OWNER_RESET", None)
        self.tmp.cleanup()

    def test_without_the_secret_the_path_is_closed(self):
        self.assertIsNone(auth.owner_reset_password("someone", "code", "new-password-1"))

    def test_with_the_secret_the_password_is_set_and_the_old_one_stops_working(self):
        os.environ["DESLAB_OWNER_RESET"] = "owner-code-9"
        auth.add_user("newbie", "old-password")
        who = auth.owner_reset_password("NEWBIE", "owner-code-9", "new-password-2")
        self.assertEqual(who, "newbie")
        self.assertTrue(auth.verify("newbie", "new-password-2"))
        self.assertFalse(auth.verify("newbie", "old-password"))

    def test_a_wrong_code_changes_nothing(self):
        os.environ["DESLAB_OWNER_RESET"] = "owner-code-9"
        auth.add_user("newbie2", "old-password")
        self.assertIsNone(auth.owner_reset_password("newbie2", "nope", "new-password-2"))
        self.assertTrue(auth.verify("newbie2", "old-password"))


if __name__ == "__main__":
    unittest.main()
