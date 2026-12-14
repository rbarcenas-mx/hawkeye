from hawkeye.domain.services import SearchProfile

PROFILE = SearchProfile(["calvin klein"], ["pantalon chino", "sueter punto"], 40.0)
BASE = "https://www.liverpool.com.mx/tienda/pdp/"


def test_queries_are_brand_by_garment() -> None:
    assert PROFILE.queries() == ["pantalon chino calvin klein", "sueter punto calvin klein"]


def test_brand_matches_by_prefix() -> None:
    assert PROFILE.matches_brand("CALVIN KLEIN JEANS")
    assert not PROFILE.matches_brand("TOMMY HILFIGER")
    assert not PROFILE.matches_brand(None)


def test_garment_must_be_a_mens_target() -> None:
    assert PROFILE.matches_garment(BASE + "su%c3%a9ter-cuello-v-para-hombre/1")
    assert PROFILE.matches_garment(BASE + "pantal%c3%b3n-chino-slim-para-hombre/2?skuid=3")
    assert not PROFILE.matches_garment(BASE + "su%c3%a9ter-cuello-alto-para-mujer/4")
    assert not PROFILE.matches_garment(BASE + "pantal%c3%b3n-pijama-para-hombre/5")
    assert not PROFILE.matches_garment(BASE + "camisa-casual-para-hombre/6")
