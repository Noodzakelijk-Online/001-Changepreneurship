"""Seed the isolated founder used by mutable Playwright action lifecycle tests."""

from seed_draft_phase3 import seed_draft_fixture


USERNAME = 'action_lifecycle'
EMAIL = 'action_lifecycle@changepreneurship.test'
PASSWORD = 'ActionLifecycle2024!'


if __name__ == '__main__':
    seed_draft_fixture(
        username=USERNAME,
        email=EMAIL,
        password=PASSWORD,
    )
