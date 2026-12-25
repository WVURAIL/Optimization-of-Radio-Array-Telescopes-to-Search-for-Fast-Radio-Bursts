"""Checks of the numbers in both notebooks; run with python -m pytest tests."""
import contextlib
import io
import json
from pathlib import Path

import numpy as np
import pytest
from scipy.optimize import brentq

CODE = Path(__file__).resolve().parents[1] / 'code'


def code_cells(name):
    """Source of the code cells, without lines such as %matplotlib inline."""
    cells = json.loads((CODE / name).read_text())['cells']
    return ['\n'.join(line for line in ''.join(cell['source']).splitlines()
                      if not line.startswith('%'))
            for cell in cells if cell['cell_type'] == 'code']


def load_model():
    """Run cost_scaling.ipynb without its plots."""
    namespace = {}
    with contextlib.redirect_stdout(io.StringIO()):
        for source in code_cells('cost_scaling.ipynb'):
            if 'fig, ax = subplots()' not in source:
                exec(source, namespace)
    return namespace


@pytest.fixture(scope='module')
def model():
    return load_model()


@pytest.mark.parametrize('alpha', [-1., -1.5, -2.])
def test_rate_matches_radiometer_equation_in_si_units(model, alpha):
    area = np.array([0.5, 10., 42.7])
    frequency_hz = np.array([400e6, 800e6, 1600e6])
    count = np.array([1000., 600., 265.])
    duration_s = 0.002
    bandwidth_hz = 0.66 * frequency_hz
    # One polarization receives half of the flux density: 2kT/A in flux units.
    # Adding two independent polarizations lowers the noise by sqrt(2).
    noise = 2 * 1.380649e-23 * 50 / (count * area)
    fluence = 10 * noise * duration_s / np.sqrt(2 * bandwidth_hz * duration_s)
    sky_fraction = (299792458 / frequency_hz)**2 / (4 * np.pi * area)
    # 1700 bursts per day above 2 Jy ms = 2e-29 J/m^2/Hz.
    expected_per_year = 1700 * 365.25 * (fluence / 2e-29)**alpha * sky_fraction
    np.testing.assert_allclose(model['frbrate'](area, frequency_hz / 1e6, count, alpha),
                               expected_per_year, rtol=2e-14)


def test_dish_fov_units_and_sky_fraction(model):
    fov = model['dish_fov_deg2']
    # At 400 MHz a dish of this effective area has a beam of pi steradians.
    area = model['single_antenna_area']
    diameter = 2 * np.sqrt(area / (0.5 * np.pi))
    assert fov(400., diameter, 0.5) == pytest.approx(180**2 / np.pi, rel=1e-13)

    # Check the example against the independent SI sky fraction in the rate test.
    frequency_hz = np.array([400e6, 800e6])
    sky_fraction = (299792458 / frequency_hz)**2 / (4 * np.pi * 0.5 * np.pi * 3**2)
    beam_deg2 = fov(frequency_hz / 1e6, diameter_m=6., aperture_efficiency=0.5)
    np.testing.assert_allclose(beam_deg2 / (4 * np.pi * (180 / np.pi)**2),
                               sky_fraction, rtol=2e-14)


def test_dish_fov_scaling(model):
    fov = model['dish_fov_deg2']
    reference = fov(400., 6., 0.5)
    areas = fov(np.array([400., 800.])[:, None], [6., 12.], 0.5)
    np.testing.assert_allclose(areas / reference, [[1., 0.25], [0.25, 0.0625]])
    assert fov(400., 6., 1.) == pytest.approx(reference / 2)


@pytest.mark.parametrize('frequency,diameter,efficiency', [
    (0., 6., 0.5), (np.inf, 6., 0.5), (400., -1., 0.5),
    (400., np.nan, 0.5), (400., 6., 0.), (400., 6., [0.5, 1.01]),
    (400., 6., np.nan),
])
def test_dish_fov_rejects_invalid_inputs(model, frequency, diameter, efficiency):
    with pytest.raises(ValueError):
        model['dish_fov_deg2'](frequency, diameter, efficiency)


def test_limiting_fluence_matches_published_parkes_limits():
    # Tendulkar et al. (2016), arXiv:1602.02188, section 2.3: 21 K, 0.735 K/Jy,
    # two polarizations, 288 MHz, a threshold of 6 and a loss factor of 1.5 give
    # fluence limits of 0.34, 1.1 and 2.4 Jy ms for bursts of 1, 10 and 50 ms.
    m = load_model()
    area = 2 * 1380.649 * 0.735  # the gain of one polarization is A/(2k)
    wavelength = 299792458 / 1400e6
    m.update(SNR=6 * 1.5, Tsys=21., f=288 / 1400)
    for duration_ms, published, rounding in [(1, 0.34, 0.005), (10, 1.1, 0.05), (50, 2.4, 0.05)]:
        m['t'] = duration_ms
        for alpha in [-1., -1.5, -2.]:
            all_sky = m['frbrate'](area, 1400., 1., alpha) * 4 * np.pi * area / wavelength**2
            fluence = m['F0'] * (all_sky / m['R0'])**(1 / alpha)
            assert fluence == pytest.approx(published, abs=rounding)


@pytest.mark.parametrize('kind', ['dish', 'aperture'])
def test_each_grid_count_is_the_largest_affordable_integer(model, kind):
    if kind == 'dish':
        counts, collector = model['n'], 0.029 * model['Ael']**1.25
    else:
        counts, collector = model['n_array'], 0.067 * model['m']
        # Tiles of 100 dipoles at 400 MHz. The dish cost would give 196 tiles.
        assert model['m'][9] == 100
        assert counts[0, 9] == 256
    for frequency, n in zip([400, 800, 1600], counts):
        def price(number):
            return number * (collector + (0.0023 + 0.00023 * np.log2(number)) * 0.66 * frequency)
        np.testing.assert_array_equal(n, np.floor(n))
        assert np.all(price(n) <= 2000)
        assert np.all(price(n + 1) > 2000)


@pytest.mark.parametrize('name,collector,size', [
    ('findn', 0.029 * 10**1.25, 10),
    ('findn_array', 0.067 * 100, 100),
])
def test_zero_and_exact_budgets(model, name, collector, size):
    def price(n):
        return n * (collector + (0.0023 + 0.00023 * np.log2(n)) * 0.66 * 400)
    find_count = model[name]
    assert find_count(0, 400, size) == 0
    assert find_count(price(1) * 0.999, 400, size) == 0
    assert find_count(price(10), 400, size) == 10
    assert find_count(price(10) * (1 - 1e-5), 400, size) == 9
    assert find_count(price(10) * (1 + 1e-5), 400, size) == 10


def test_solid_lines_start_at_five_wavelengths_in_all_three_plots(model):
    wavelength = 299792458 / np.array([400e6, 800e6, 1600e6])
    diameter = 2 * np.sqrt(model['dish_min_area'] / (0.5 * np.pi))
    np.testing.assert_allclose(diameter / wavelength, 5, rtol=1e-14)
    # Run the lines of each plot that choose the solid part, with areas just
    # below, at and just above each limit.
    areas = np.sort(np.concatenate([model['dish_min_area'] * x for x in (1 - 1e-6, 1, 1 + 1e-6)]))
    plots = [source for source in code_cells('cost_scaling.ipynb') if 'fig, ax = subplots()' in source]
    assert len(plots) == 3
    for source in plots:
        lines = [line for line in source.splitlines() if line.startswith(('i0 =', 'i1 =', 'i2 ='))]
        assert len(lines) == 3
        namespace = dict(model, Ael=areas)
        exec('\n'.join(lines), namespace)
        for j in range(3):
            expected = np.flatnonzero(2 * np.sqrt(areas / (0.5 * np.pi)) >= 5 * wavelength[j])
            np.testing.assert_array_equal(namespace[f'i{j}'][0], expected)


def test_optimum_is_not_limited_by_plot_window(model):
    area, count, rate = model['optimal_dish'](2000., 1600., -2.)
    assert count == 265
    assert area == pytest.approx(42.67616691555218, abs=1e-9)
    assert area < np.max(model['Ael'])
    # Find the largest affordable area for every count without the inverse formula.
    candidates = []
    for n in range(1, 439):
        def residual(a):
            return n * (0.029 * a**1.25 + (0.0023 + 0.00023 * np.log2(n)) * 0.66 * 1600) - 2000
        if residual(0.1) <= 0:
            a = brentq(residual, 0.1, 1e5)
            candidates.append((model['frbrate'](a, 1600., float(n), -2.), a, n))
    best_rate, best_area, best_n = max(candidates)
    assert best_n == count
    assert best_area == pytest.approx(area, abs=1e-8)
    assert best_rate == pytest.approx(rate, rel=1e-12)


@pytest.mark.parametrize('alpha', [-1., -1.5, -2.])
def test_low_frequencies_and_dishes_are_preferred(model, alpha):
    dish = np.array([model['optimal_dish'](2000., f, alpha)[2] for f in model['nu']])
    aperture = np.array([np.max(model['frbrate'](model['Aeff'][i], f, model['n_array'][i], alpha))
                         for i, f in enumerate(model['nu'])])
    assert np.all(dish[1:] / dish[:-1] < 0.25)
    assert np.all(aperture[1:] / aperture[:-1] < 0.25)
    if alpha < -1:
        assert np.all(dish > aperture)


@pytest.mark.parametrize('plot,exponent', [(0, 1.5), (1, 1.), (2, 2.)])
def test_survey_rates_and_error_bars(plot, exponent):
    plots = [source for source in code_cells('survey_rates.ipynb') if 'yerr_up' in source]
    assert len(plots) == 3
    survey = {'np': np}
    exec(plots[plot].split('fig, ax = subplots(')[0], survey)
    rates, low, high = np.asarray(survey['rates']), survey['yerr_low'], survey['yerr_up']
    # Published index, rate, lower and upper uncertainty, and fluence. The error
    # bars are distances from the rate, scaled in the same way as the rate.
    for i, rate, minus, plus, fluence in [
            (1, 10000, 5000, 6000, 3), (4, 4400, 3100, 5200, 4),
            (5, 7000, 3000, 5000, 1.5), (6, 3300, 2200, 3700, 3.8),
            (7, 5, 4.7, 18.7, 69), (8, 1700, 900, 1500, 2),
            (9, 37, 8, 8, 26), (10, 98, 39, 59, 8)]:
        np.testing.assert_allclose([rates[i], low[i], high[i]],
                                   np.array([rate, minus, plus]) * fluence**exponent, rtol=1e-14)
    assert np.all(low >= 0) and np.all(high >= 0)
    # Upper limits: the length of the arrow is a choice of presentation.
    for i, rate, fluence in [(2, 150, 107 * .66), (3, 700, 700), (12, 3620, 3.15)]:
        assert survey['uplims'][i]
        assert rates[i] == pytest.approx(rate * fluence**exponent)
        assert low[i] == pytest.approx(0.5 * rates[i])
        assert high[i] == 0


def test_first_survey_plot_uses_the_published_rates():
    cells = code_cells('survey_rates.ipynb')
    namespace = {'np': np}
    exec(cells[1], namespace)
    exec(next(line for line in cells[2].splitlines() if line.startswith('rates =')), namespace)
    # Thornton et al. (2013), page 3; Rane et al. (2015), section 3.3 and Figure 6.
    assert namespace['rates'][1] == pytest.approx(10000 * 3**1.5)
    assert namespace['rates'][4] == pytest.approx(4400 * 4**1.5)


def test_rate_interval_inverts_both_poisson_tails(model):
    from scipy.stats import poisson

    interval = model['rate_interval']
    low, high = interval(3, days=2, confidence=0.9)
    assert poisson.sf(2, low * 2) == pytest.approx(0.05)
    assert poisson.cdf(3, high * 2) == pytest.approx(0.05)
    np.testing.assert_allclose(interval(3, days=4, confidence=0.9), [low / 2, high / 2])
    # P(0 events) = exp(-rate * exposure). The upper tail receives 2.5%.
    np.testing.assert_allclose(interval(0, days=5), [0., -np.log(0.025) / 5])


@pytest.mark.parametrize('events,days,level', [
    (-1, 1, 0.95), (1.5, 1, 0.95), (True, 1, 0.95), (3, 0, 0.95), (1, np.inf, 0.95),
    (2, 1, 1.), (2, 1, 0.),
])
def test_invalid_count_or_exposure(model, events, days, level):
    with pytest.raises(ValueError):
        model['rate_interval'](events, days, level)


@pytest.mark.parametrize('fraction', [0.1, 0.66, 1.])
def test_forecast_applies_bandwidth_to_both_cost_and_sensitivity(model, fraction):
    from scipy.stats import poisson

    result = model['forecast'](frequency=800, fraction=fraction, days=7)
    dish_area = 0.5 * np.pi * 3**2
    tile_area = 100 * (299792458 / 800e6)**2 / np.pi
    for design, area, collector in [('Dishes', dish_area, 0.029 * dish_area**1.25),
                                    ('Tiles', tile_area, 0.067 * 100)]:
        count, mean, low, high = result[design]
        def price(n):
            return n * (collector + (0.0023 + 0.00023 * np.log2(n)) * fraction * 800)

        assert price(count) <= 2000 < price(count + 1)
        # At a fixed element count the rate scales with bandwidth to -alpha/2.
        annual = model['frbrate'](area, 800., float(count), -1.5)
        assert mean == pytest.approx(annual * (fraction / 0.66)**0.75 * 7 / 365.25)
        assert poisson.cdf(low - 1, mean) <= 0.025 <= poisson.cdf(low, mean)
        assert poisson.cdf(high - 1, mean) <= 0.975 <= poisson.cdf(high, mean)


def test_forecast_uses_selected_duration_and_geometry(model, capsys):
    full = model['forecast'](frequency=400, side=10, days=365.25)
    assert full['Tiles'][0] == 256
    assert full['Tiles'][1] == pytest.approx(model['rate400_a15_aa'][9])
    settings = dict(frequency=1600, diameter=12., side=3, days=4, slope=-2)
    count, mean, _, _ = model['forecast'](**settings)['Tiles']
    assert count == model['n_array'][2, 2]
    assert mean == pytest.approx(model['rate1600_a2_aa'][2] * 4 / 365.25)
    dishes, dish_mean, _, _ = model['forecast'](**settings)['Dishes']
    dish_area = 0.5 * np.pi * 6**2
    assert dishes == model['findn'](2000, 1600., dish_area)
    annual = model['frbrate'](dish_area, 1600., float(dishes), -2.)
    assert dish_mean == pytest.approx(annual * 4 / 365.25)
    capsys.readouterr()
    model['compare_arrays'](fraction=0.5, **settings)
    output = capsys.readouterr().out
    assert '4 d' in output and '800 MHz' in output and '12 m' in output and '3 x 3' in output
    rows = model['forecast'](fraction=0.5, **settings).values()
    for line, (count, mean, low, high) in zip(output.splitlines()[-2:], rows):
        assert line.split()[1:] == [str(count), f'{mean:.2f}', str(low), 'to', str(high)]


@pytest.mark.parametrize('invalid', [
    {'frequency': 399.9}, {'frequency': 1600.1}, {'fraction': 0.099}, {'fraction': 1.001},
    {'slope': -2.001}, {'slope': -0.999}, {'slope': np.nan}, {'diameter': 3.99},
    {'diameter': 20.01}, {'side': 0}, {'side': 40}, {'side': 1.5}, {'days': 0}, {'days': 365.26},
])
def test_forecast_rejects_inputs_outside_explorer(model, invalid):
    with pytest.raises(ValueError):
        model['forecast'](**invalid)
