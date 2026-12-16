"""Source-level UI contracts (no browser runner in this repo): logo home link, Website button removed, journey honesty."""
import re
import unittest
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "admiro-web" / "src"


def read(rel: str) -> str:
    return (WEB / rel).read_text(encoding="utf-8")


class Navigation(unittest.TestCase):
    def test_website_button_removed_from_app_shell(self):
        shell = read("components/app/Shell.tsx")
        self.assertNotRegex(shell, r">\s*Website\s*<")
        self.assertNotIn('to="/" className="rounded-pill px-3 py-1.5', shell)

    def test_single_home_route_definition(self):
        routes = read("lib/routes.ts")
        self.assertIn("APP_HOME = '/app'", routes)
        self.assertIn("homeRoute", routes)

    def test_logo_is_accessible_router_link_to_home(self):
        logo = read("components/brand/Logo.tsx")
        self.assertIn("homeRoute", logo)
        self.assertIn("<Link", logo)               # client-side navigation, no full reload
        self.assertNotIn("<a href", logo)
        self.assertIn('aria-label="Admiro home"', logo)
        self.assertIn("focus-visible", logo)

    def test_app_header_uses_default_logo_target(self):
        shell = read("components/app/Shell.tsx")
        self.assertRegex(shell, r"<Logo\s*/>")      # no per-page hardcoded destination

    def test_app_routes_exist_for_all_sections(self):
        app = read("App.tsx")
        for path in ("path=\"chat\"", "path=\"colleges\"", "path=\"compare\"", "path=\"journey\"", "path=\"profile\""):
            self.assertIn(path, app)


class JourneyUI(unittest.TestCase):
    def test_no_hardcoded_live_stage_status(self):
        j = read("pages/app/Journey.tsx")
        self.assertNotIn("CAP_STAGES", j)
        self.assertNotRegex(j, r"state:\s*'(done|current|upcoming)'")
        self.assertIn("api.journeyEvents", j)
        # Honest-UX copy is localised: the page uses the keys, the dictionary carries the wording.
        strings = read("lib/strings.ts")
        self.assertIn("t('journey.noDate')", j)
        self.assertIn("t('journey.verified'", j)
        self.assertIn("Date not published", strings)
        self.assertIn("Last verified", strings)
        self.assertIn("not dated", j)

    def test_checklist_is_server_backed_and_separate_from_events(self):
        j = read("pages/app/Journey.tsx")
        self.assertIn("setJourneyChecklist", j)


class CollegeUI(unittest.TestCase):
    def test_prediction_label_and_unavailable_state(self):
        card = read("components/app/CollegeCard.tsx")
        self.assertIn("AI-CON Model Prediction — Not an Official CAP Cutoff", card)
        self.assertIn("Prediction unavailable", card)
        self.assertIn("Historical (official)", card)

    def test_no_client_side_tier_fallback_from_history(self):
        api = read("lib/api.ts")
        fn = api[api.index("export function mapRawTier"): api.index("export function normalizeCollegeItem")]
        self.assertNotRegex(fn, r"userPct\s*-\s*cutoff")
        self.assertIn("'unavailable'", fn)


if __name__ == "__main__":
    unittest.main()
