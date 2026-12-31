import pytest

from app.stores.sizes import package_grams


@pytest.mark.parametrize(
    ("text", "grams"),
    [
        ("16 oz", 453),
        ("14.5oz", 411),
        ("17.0 oz", 481),
        ("32 onz", 907),
        ("16 ounces", 453),
        ("3 oz.", 85),
        ("5 lb", 2267),
        ("2 lbs", 907),
        ("1.25 lb", 566),
        ("1/2 lb", 226),
        ("1 1/2 lb", 680),
        ("500 g", 500),
        ("1 kg", 1000),
        ("net wt 16 oz (1 lb)", 453),
        ("NET WT 16.3 OZ", 462),
    ],
)
def test_weights(text: str, grams: int) -> None:
    assert package_grams(text) == grams


@pytest.mark.parametrize(
    ("text", "grams"),
    [
        ("10 ct / 16 oz", 453),
        ("12 ct / 24 oz", 680),
        ("4 sticks / 16 oz", 453),
        ("4 ct / 15 oz", 425),
        ("4 pk / 5 oz", 566),
        ("3 pk / 0.25 oz", 21),
    ],
)
def test_only_packs_multiply(text: str, grams: int) -> None:
    assert package_grams(text) == grams


@pytest.mark.parametrize(
    ("text", "grams"),
    [("1 ea", 50), ("1 each", 50), ("12 ct", 600), ("6 count", 300)],
)
def test_counts_use_the_weight_of_one(text: str, grams: int) -> None:
    assert package_grams(text, grams_each=50) == grams


@pytest.mark.parametrize(
    ("text", "grams"),
    [("1/2 gal", 1892), ("1 gal", 3785), ("59 fl oz", 1744), ("13.5 fl oz", 399), ("1 l", 1000)],
)
def test_volumes_use_density(text: str, grams: int) -> None:
    assert package_grams(text, grams_per_ml=1.0) == grams


def test_density_changes_the_weight() -> None:
    assert package_grams("1 l", grams_per_ml=0.92) == 920


@pytest.mark.parametrize(
    "text",
    [
        "",
        "bunch",
        "0 oz",
        "1/0 lb",
        "12 ct",
        "1 gal",
        "2 - 15 oz",
        "4 sticks / 16 oz / 2 pk",
        "16 oz bonus 4 oz",
    ],
)
def test_unclear_sizes_are_skipped(text: str) -> None:
    assert package_grams(text) is None
