import os, sys, tempfile, time, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
os.environ.setdefault("DEVON_MOCK", "1")
import app
import conftest

class Registry62Fix86(unittest.TestCase):
    def test_registry_exact_62(self):
        # Isolate rerun at fix85: all 62 registered ids still
        # fail/error (superseded organs), zero XPASS, zero
        # unregistered failures across the 12 files.
        self.assertEqual(len(conftest.RESIDUALS), 12)
        ids = [i for v in conftest.RESIDUALS.values() for i in v]
        self.assertEqual(len(ids), 62)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(conftest.RESIDUALS), set(conftest.REASONS))
        self.assertNotIn(
            "tests/test_rehearsal.py::Recorder::"
            "test_local_pass_receipt_no_session", ids)
        self.assertTrue(conftest._is_doors_skip(
            "test_doors.py::Doors::test_x"))

    def _swap_home(self):
        old = (app.HOME_FILE, app._LEGACY_SIG_CUTOFF,
               os.environ.get("DEVON_SUNSET_ANCHOR_DIR"))
        d = tempfile.mkdtemp()
        app.HOME_FILE = os.path.join(d, "home.json")
        return old

    def _restore(self, old):
        app.HOME_FILE, app._LEGACY_SIG_CUTOFF = old[0], old[1]
        if old[2] is None:
            os.environ.pop("DEVON_SUNSET_ANCHOR_DIR", None)
        else:
            os.environ["DEVON_SUNSET_ANCHOR_DIR"] = old[2]

    def test_home_key_not_shared_across_home_files(self):
        old = self._swap_home()
        try:
            ka = app._home_key()
            old2 = self._swap_home()
            try:
                kb = app._home_key()
                self.assertNotEqual(ka, kb)
                self.assertEqual(
                    app.load_home().get("home_key"), kb.decode())
            finally:
                self._restore(old2)
            self.assertEqual(app._home_key(), ka)
        finally:
            self._restore(old)

    def test_web26_keyless_mint_prune_deferred_combined(self):
        # Combined-process pollution: a prior home's cached
        # identity key must not make a fresh keyless home's
        # mint look durable, or tombstones prune on first save.
        old = self._swap_home()
        try:
            app._home_key()  # prior home populates the cache
            old2 = self._swap_home()
            try:
                os.environ["DEVON_SUNSET_ANCHOR_DIR"] = \
                    "devon-anchor-f86-" + os.urandom(4).hex()
                app._LEGACY_SIG_CUTOFF = time.time() - 10
                app.save_home({"scopes": {}, "legacy_sig_migrated":
                               {"ab" * 32: 1.0}})
                self.assertIn("legacy_sig_migrated", app.load_home())
                app.save_home(app.load_home())
                self.assertNotIn("legacy_sig_migrated",
                                 app.load_home())
                key = app.load_home().get("home_key")
                self.assertTrue(key and len(key) == 64)
            finally:
                self._restore(old2)
        finally:
            self._restore(old)

    def test_identity_persisted_ignores_other_home_cache(self):
        old = self._swap_home()
        try:
            app._home_key()
            old2 = self._swap_home()
            try:
                # Fresh home, nothing persisted yet: the other
                # home's cache must not count as persisted here.
                self.assertFalse(app._identity_key_persisted())
                kb = app._home_key()
                self.assertTrue(app._identity_key_persisted())
                self.assertEqual(
                    app.load_home().get("home_key"), kb.decode())
            finally:
                self._restore(old2)
        finally:
            self._restore(old)

    def test_ensure_sunset_key_mints_fresh_for_new_home(self):
        old = self._swap_home()
        try:
            ka = app._home_key().decode()
            old2 = self._swap_home()
            try:
                d = {"scopes": {}}
                minted = app._ensure_sunset_key(d)
                self.assertTrue(minted)
                self.assertNotEqual(d["home_key"], ka)
            finally:
                self._restore(old2)
        finally:
            self._restore(old)

    def test_same_home_key_stable(self):
        old = self._swap_home()
        try:
            k1 = app._home_key()
            self.assertEqual(app._home_key(), k1)
            d = {"scopes": {}}
            self.assertFalse(app._ensure_sunset_key(d))
            self.assertEqual(d["home_key"], k1.decode())
        finally:
            self._restore(old)

if __name__ == "__main__":
    unittest.main()
