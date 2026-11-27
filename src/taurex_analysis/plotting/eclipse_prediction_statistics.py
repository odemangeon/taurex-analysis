"""Annotated dataset-by-model heatmaps for eclipse comparison metrics."""
from textwrap import fill

import numpy as np
from matplotlib.colors import Normalize
from .common import plt

METRICS = {
    'delta_median_ppm': ('Median offset (model − reference)', 'ppm', True),
    'standardized_offset': ('Standardized median offset', 'Posterior-width units (not significance)', True),
    'wasserstein_ppm': ('Wasserstein-1 distance', 'ppm', False),
    'r_obs': ('Wasserstein / observational scale', 'Dimensionless ratio (not significance)', False),
}


def plot_heatmaps(config, rows, style, output):
    """Save annotated dataset-by-model heatmaps of eclipse comparison metrics.

    Args:
        config: Ordered dataset/model/band selections and reference identities.
        rows: Metric dictionaries returned by the statistics compare function.
        style: Model display labels, dpi, and optional heatmaps dimensions and maps.
        output: Existing pathlib.Path directory in which to save PNG/PDF heatmaps.

    Returns:
        None. Writes one heatmap per metric and band, marking missing combinations,
        undefined metrics, and reference cells; closes every figure."""
    datasets = [g['name'] for g in config['datasets']]
    models = list(dict.fromkeys(m['model'] for g in config['datasets'] for m in g['models']))
    labels = [fill(style.get('models', {}).get(m, {}).get('label', m), 22) for m in models]
    lookup = {(r['dataset'], r['model'], r['band']): r for r in rows}
    options = style.get('heatmaps', {})
    for band in config['bands']:
        ref = config['references'][band]
        for metric, (title, unit, signed) in METRICS.items():
            matrix = np.full((len(datasets), len(models)), np.nan)
            for i, dataset in enumerate(datasets):
                for j, model in enumerate(models):
                    row = lookup.get((dataset, model, band))
                    if row is not None and row[metric] is not None:
                        matrix[i, j] = row[metric]
            finite = matrix[np.isfinite(matrix)]
            maximum = float(np.max(np.abs(finite))) if finite.size else 1.
            maximum = maximum if maximum > 0 else 1.
            norm = Normalize(-maximum if signed else 0, maximum)
            cmap = plt.get_cmap(options.get('signed_cmap' if signed else 'distance_cmap',
                                           'RdBu_r' if signed else 'viridis')).with_extremes(bad='#eeeeee')
            fig, ax = plt.subplots(figsize=(options.get('width', max(10, 3*len(models))),
                                            options.get('height', max(5, .65*len(datasets)+3))))
            im = ax.imshow(np.ma.masked_invalid(matrix), cmap=cmap, norm=norm, aspect='auto')
            ax.set_xticks(range(len(models)), labels, fontsize=9)
            ax.set_yticks(range(len(datasets)), [fill(d, 25) for d in datasets])
            ax.set_title(f'{band}: {title}')
            for i, dataset in enumerate(datasets):
                for j, model in enumerate(models):
                    value = matrix[i, j]
                    row = lookup.get((dataset, model, band))
                    text = '—' if row is None else 'N/A' if not np.isfinite(value) else f'{value:.3g}'
                    if dataset == ref['dataset'] and model == ref['model']:
                        text += '\n(ref)'
                    rgba = cmap(norm(value)) if np.isfinite(value) else (1, 1, 1, 1)
                    luminance = .2126*rgba[0]+.7152*rgba[1]+.0722*rgba[2]
                    ax.text(j, i, text, ha='center', va='center', color='white' if luminance < .5 else 'black')
            fig.colorbar(im, ax=ax, label=unit)
            note = f"Reference: {ref['dataset']} / {style.get('models', {}).get(ref['model'], {}).get('label', ref['model'])}"
            if metric == 'r_obs':
                row = next(r for r in rows if r['band'] == band)
                scale = row['observational_scale_ppm']
                kind = {'hpd_68_half_width': '68% HPD half-width',
                        'hpd_997_upper_endpoint': '99.7% HPD upper endpoint'}.get(
                            row['observational_scale_kind'], row['observational_scale_kind'])
                note += f"\nScale: {scale:.6g} ppm ({kind}); not σ" if scale is not None else '\nObservational scale unavailable'
            note += '\n—: model not configured; N/A: metric undefined. Color range is specific to this panel.'
            fig.text(.5, .01, fill(note.split('\n')[0], 100)+'\n'+'\n'.join(note.split('\n')[1:]),
                     ha='center', va='bottom', fontsize=8)
            fig.tight_layout(rect=(0, .15, 1, 1))
            for ext in ('png', 'pdf'):
                fig.savefig(output/f'heatmap_{band}_{metric}.{ext}', dpi=style.get('dpi', 200), bbox_inches='tight')
            plt.close(fig)
