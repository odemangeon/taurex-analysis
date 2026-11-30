"""Normalize instrument responses and draw labeled instrument-response backgrounds."""
from pathlib import Path
import numpy as np


def plot_response_background(ax, responses, names, colors, *, labels=True,
                             band_parents=None, parent_responses=None, parent_colors=None):
    """Draw response curves, shading and optional names on a secondary y axis.
    
    Args:
        ax: Main Matplotlib axis behind whose data the responses should appear.
        responses: Band names mapped to (wavelength_um, normalized_response) arrays.
        names: Ordered subset of bands to draw on this panel.
        colors: Colors in the same order as names.
        labels: Show names when true and at most ten curves are drawn.
        band_parents: Optional bin-to-parent response mapping.
        parent_responses: Original, unnormalized parent curves.
        parent_colors: Optional parent-to-color mapping; otherwise use the first bin color.
    
    Returns:
        The created secondary axis. Label positions are response-weighted mean
        wavelengths for display only, not band-integration coordinates."""
    response_ax = ax.twinx()
    response_ax.set_zorder(0)
    ax.set_zorder(1)
    ax.patch.set_visible(False)
    response_ax.set_ylim(0, 1.25)
    response_ax.set_yticks([0, .5, 1])
    response_ax.set_ylabel('Normalized instrument response', color='0.5')
    response_ax.tick_params(axis='y', colors='0.5', labelsize=8)
    band_parents = band_parents or {}
    parent_responses = parent_responses or {}
    parent_colors = parent_colors or {}
    curves = {}
    for name, color in zip(names, colors):
        parent = band_parents.get(name)
        if parent in parent_responses:
            wave, response = parent_responses[parent]
            curves.setdefault(parent, (wave, response / np.max(response),
                                       parent_colors.get(parent, color)))
        else:
            curves.setdefault(name, (*responses[name], color))
    for name, (wave, response, color) in curves.items():
        response_ax.fill_between(wave, response, color=color, alpha=.10)
        response_ax.plot(wave, response, color=color, alpha=.30, lw=1)
        # Response-weighted mean wavelength is a plotting coordinate only.
        if labels and len(curves) <= 10:
            center = np.trapezoid(wave*response, wave) / np.trapezoid(response, wave)
            label = name.replace('NIRCAM-', 'NIRCam ')
            response_ax.text(center, 1.04, label, color=color, ha='center', fontsize=8)
    return response_ax


def create_norm_reponse_and_center_wl(band_names, model_responses, inputs):
    # Define the bandpass responses functions for plotting.
    """Return normalized response curves and response-weighted wavelength centers.
    
    Args:
        band_names: Ordered response or spectral-bin names.
        model_responses: Mapping to (wavelength_um, response) arrays, or None.
        inputs: Input directory containing responses/<name>.csv; used only when
            model_responses is None.
    
    Returns:
        Two dictionaries keyed by band name: (wavelength, normalized response)
        pairs and display centers in microns. Input arrays are not modified."""
    responses = {}
    centers = {}
    for name in band_names:
        if model_responses is not None:
            wave, response = model_responses[name]
        else:
            wave, response = np.loadtxt(Path(inputs)/'responses'/f'{name}.csv',
                                        delimiter=',', skiprows=1).T
        responses[name] = wave, response / response.max()
        centers[name] = np.trapezoid(wave*response, wave) / np.trapezoid(response, wave)
    return responses, centers
