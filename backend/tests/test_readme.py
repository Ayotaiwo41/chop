from scripts.readme_numbers import README, with_numbers


def test_readme_numbers_match_the_saved_results() -> None:
    readme = README.read_text()
    assert with_numbers(readme) == readme, "Run: uv run python -m scripts.readme_numbers"
