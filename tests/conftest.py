import pytest

from rpp.universe import build_frame, generate_universe


@pytest.fixture(scope="session")
def universe():
    return generate_universe()


@pytest.fixture(scope="session")
def frame(universe):
    return build_frame(universe)


@pytest.fixture(scope="session")
def small_universe():
    return generate_universe(seed=11, n_stores=4000)
