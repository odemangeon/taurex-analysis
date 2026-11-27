"""Background grouping preserves parent throughput shapes and bin data."""
import numpy as np
from taurex_analysis.plotting.common import plt
from taurex_analysis.plotting.bandpasses import plot_bandpass_background


def test_parent_curves_are_normalized_once_and_labelled_once():
    wave = np.array([2., 3., 4., 5.])
    throughput = np.array([0., .2, .8, 0.])
    responses = {'bin1': (wave[:2], np.array([0., 1.])),
                 'bin2': (wave[2:], np.array([1., 0.])),
                 'TESS': (wave, throughput / .8)}
    fig, ax = plt.subplots()
    try:
        background = plot_bandpass_background(
            ax, responses, list(responses), ['red', 'green', 'orange'],
            band_parents={'bin1': 'NIRCAM-F322W2', 'bin2': 'NIRCAM-F322W2'},
            parent_responses={'NIRCAM-F322W2': (wave, throughput)},
            parent_colors={'NIRCAM-F322W2': 'blue'})
        assert len(background.lines) == 2
        np.testing.assert_array_equal(background.lines[0].get_xdata(), wave)
        np.testing.assert_allclose(background.lines[0].get_ydata(), [0., .25, 1., 0.])
        assert background.lines[0].get_color() == 'blue'
        assert [t.get_text() for t in background.texts] == ['NIRCam F322W2', 'TESS']
        np.testing.assert_array_equal(throughput, [0., .2, .8, 0.])
        np.testing.assert_array_equal(responses['bin1'][1], [0., 1.])
    finally:
        plt.close(fig)


def test_legacy_responses_and_labels_switch():
    wave = np.array([1., 2., 3.])
    fig, ax = plt.subplots()
    try:
        background = plot_bandpass_background(
            ax, {'long-filter-name': (wave, np.array([0., 1., 0.]))},
            ['long-filter-name'], ['red'], labels=False)
        assert len(background.lines) == 1
        assert not background.texts
    finally:
        plt.close(fig)
