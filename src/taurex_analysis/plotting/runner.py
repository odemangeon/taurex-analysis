"""Generate the standard figure set from saved analysis arrays without model evaluation."""
import json
from pathlib import Path
import numpy as np
from .common import plt
from .spectra import plot_eclipse_sed, plot_surface_seds
from .brightness import plot_brightness
from .atmosphere import plot_contribution_functions_and_tp


def plot(source, output=None, config=None):
    """Generate and save the standard figures from a completed analysis.
    
    Args:
        source: Directory containing analysis.json and posterior_predictions.npz.
        output: Destination directory; defaults to source/figures.
        config: Optional plotting configuration with bandpass color overrides.
    
    Returns:
        The figure output directory. Existing figures may be overwritten; scientific
        input products are only read. No retrieval or forward model is run."""
    from .config import validate, resolve_colors
    config = validate({} if config is None else config)
    source=Path(source)
    output=Path(output) if output else source/'figures'
    output.mkdir(parents=True,exist_ok=True)
    meta=json.loads((source/'analysis.json').read_text())
    with np.load(source/'posterior_predictions.npz',allow_pickle=False) as saved:
        data={k:saved[k] for k in saved.files}
    note='SOFTWARE SMOKE TEST — not scientific results' if meta['smoke'] else ''
    bands=data['bands'].tolist()
    colors=resolve_colors(bands,meta['rows'],config)
    responses={b:(data[f'response_wave_{i}'],data[f'response_value_{i}']) for i,b in enumerate(bands)}
    # Optional arrays preserve compatibility with analyses saved before parent curves.
    band_parents = {b: p for b, p in zip(bands, data.get('response_parents', [])) if p}
    parent_names = data['parent_response_names'].tolist() if 'parent_response_names' in data else []
    parent_responses = {p: (data[f'parent_response_wave_{i}'], data[f'parent_response_value_{i}'])
                        for i, p in enumerate(parent_names)}
    backgrounds = dict(band_parents=band_parents, parent_responses=parent_responses,
                       parent_colors=resolve_colors(parent_names, config=config))
    plot_eclipse_sed(data['wavelength_um'],data['sed_quantiles'],meta['rows'],bands,
        data['band_quantiles'],output/'eclipse_sed.png',model_responses=responses,note=note,bandpass_colors=colors, **backgrounds)
    plot_surface_seds(data['wavelength_um'],data['flux_quantiles'],data['star_surface_flux'],output/'planet_star_sed.png',note=note)
    plot_brightness(data['wavelength_um'], data['tb_quantiles'], data['measurement_tb'], data['bands_meas_tb'].tolist(),
        data['band_tb_quantiles'], data['bands'],output/'brightness_temperature.png', model_responses=responses, note=note, bandpass_colors=colors, **backgrounds)
    import corner
    fig=corner.corner(data['samples'],weights=data['weights'],labels=data['names'].tolist(),quantiles=[.16,.5,.84],show_titles=True)
    if note: fig.suptitle(note)
    fig.savefig(output/'corner.png',dpi=180,bbox_inches='tight');plt.close(fig)
    if 'tp_quantiles' in data:
        plot_contribution_functions_and_tp(data['pressure_bar'],data['contributions'],bands,
            data['best_temperature'],output/'contribution_functions_and_tp_profile.png',
            tp_quantiles=data['tp_quantiles'],smoke=meta['smoke'])
        fig,ax=plt.subplots(figsize=(5,6),layout='constrained')
        q=data['tp_quantiles'];p=data['pressure_bar']
        ax.fill_betweenx(p,q[0],q[2],alpha=.3);ax.plot(q[1],p)
        ax.set(xlabel='Temperature (K)',ylabel='Pressure (bar)',yscale='log');ax.invert_yaxis()
        if note: fig.suptitle(note)
        fig.savefig(output/'tp_profile.png',dpi=180);plt.close(fig)
    return output
