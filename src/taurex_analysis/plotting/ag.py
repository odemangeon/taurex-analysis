"""Render conditional geometric albedos grouped by retrieval dataset."""
from matplotlib.lines import Line2D
from .common import plt


def plot_comparison(config, results, style, output):
    """Render albedo-only intervals and bounds with shared model colors/layout.

    Eclipse-specific display, reference, and xlim settings are ignored. Use
    ag_xlim for albedo limits, which may be negative.
    """
    ids = list(dict.fromkeys(m['model'] for g in config['datasets'] for m in g['models']))
    settings = style.get('models', {})
    colors = {key: settings.get(key, {}).get('color', f'C{i % 10}') for i, key in enumerate(ids)}
    labels = {key: settings.get(key, {}).get('label', key) for key in ids}
    positions, centers, boundaries = [], [], []
    y = 0
    for group in config['datasets']:
        start = y
        for model in group['models']:
            positions.append((y, group['name'], model['model']))
            y += 1
        centers.append((start+y-1)/2)
        boundaries.append(y)
        y += style.get('group_gap', 1.)
    combine = style.get('combine_bands', False)
    if not isinstance(combine, bool):
        raise ValueError('combine_bands must be true or false')
    band_groups = [config['bands']] if combine else [[band] for band in config['bands']]
    for bands in band_groups:
        fig, axes = plt.subplots(1, len(bands), sharey=True, squeeze=False,
                                 figsize=(style.get('width', 9)*len(bands),
                                          style.get('height', max(4, .34*y+2))))
        handles = [Line2D([], [], color=colors[key], marker='o', lw=2, label=labels[key]) for key in ids]
        descriptions = set()
        has_sensitivity = False
        for band, ax in zip(bands, axes[0]):
            for position, dataset, model in positions:
                selected = sorted((r for r in results if (r['dataset'], r['model'], r['band']) ==
                                   (dataset, model, band)), key=lambda r: r['probability'], reverse=True)
                color = colors[model]
                for j, row in enumerate(selected):
                    inner = j == len(selected)-1
                    marker_fill = 'full'
                    if row['kind'] in ('measurement', 'interval'):
                        ax.hlines(position, row['ag_lower'], row['ag_upper'], color=color,
                                  lw=5 if inner else 1.5, alpha=1 if inner else .4)
                        if inner:
                            ax.plot(row['ag_center'], position, 'o', color=color, markersize=5)
                        description = f"{band}: {100*row['probability']:g}% {row['interval_type']}"
                        marker = None
                    else:
                        offset = position + (j-(len(selected)-1)/2)*.18
                        ax.hlines(offset, row['ag_upper_at_thermal_p84'], row['ag_upper_at_thermal_p16'],
                                  color=color, lw=6, alpha=.25)
                        marker = '<'
                        marker_fill = 'none' if row['probability'] <= .683 else 'full'
                        ax.plot(row['ag_upper'], offset, marker=marker, color=color, markersize=9,
                                fillstyle=marker_fill, markeredgewidth=1.5, zorder=3)
                        kind = 'HPD upper endpoint' if row['kind'] == 'hpd_upper_endpoint' else 'upper limit'
                        description = f"{band}: {100*row['probability']:g}% {kind}"
                        has_sensitivity = True
                    if description not in descriptions:
                        descriptions.add(description)
                        handles.append(Line2D([], [], color='.3', lw=(5 if inner else 1.5) if marker is None else 0,
                                              alpha=1 if inner or marker is not None else .4,
                                              marker=marker, fillstyle=marker_fill,
                                              markersize=9, markeredgewidth=1.5, label=description))
            for boundary in boundaries[:-1]:
                ax.axhline(boundary-.5+style.get('group_gap', 1.)/2, color='.88', lw=.8)
            ax.axvline(0, color='.5', lw=.8)
            ax.set_yticks(centers, [g['name'] for g in config['datasets']])
            ax.set_ylim(positions[-1][0]+.7, -.85)
            ax.set_xlabel(r'Geometric albedo $A_g$')
            ax.set_title(style.get('ag_title', 'Conditional geometric albedo') + f' — {band}')
            if band in style.get('ag_xlim', {}):
                ax.set_xlim(style['ag_xlim'][band])
            ax.grid(axis='x', alpha=.18)
            ax.spines[['top', 'right', 'left']].set_visible(False)
            ax.tick_params(axis='y', length=0)
        if has_sensitivity:
            handles.append(Line2D([], [], color='.5', lw=6, alpha=.25, label='Endpoint sensitivity: thermal p16–p84'))
        fig.supxlabel('Conditional on median thermal emission and fixed geometry; uncertainties are not marginalized.', fontsize=9)
        fig.tight_layout()
        legend = fig.legend(handles=handles, loc='upper center', bbox_to_anchor=(.5, 0),
                            ncol=style.get('legend_columns', 2), frameon=False)
        stem = 'ag_comparison_combined' if combine else f'ag_comparison_{bands[0]}'
        for extension in ('png', 'pdf'):
            fig.savefig(output/f'{stem}.{extension}', dpi=style.get('dpi', 200),
                        bbox_inches='tight', bbox_extra_artists=(legend,))
        plt.close(fig)
