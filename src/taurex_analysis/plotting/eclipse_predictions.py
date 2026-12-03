"""Render grouped eclipse prediction intervals, posterior ridges, and dataset overlays."""
import numpy as np
from matplotlib.lines import Line2D
from .common import plt


def posterior_density(values, weights, bandwidth=1., points=512):
    """Estimate a weighted eclipse-depth KDE reflected at zero and scaled to unit peak.

    Args:
        values: One-dimensional array of finite nonnegative depth samples in ppm.
        weights: Matching positive sample weights; need not sum to one.
        bandwidth: Positive finite multiplier of the weighted Scott bandwidth.
        points: Base grid size, an integer >= 64; weighted-quantile locations
            supplement this grid to resolve narrow peaks.

    Returns:
        Tuple (grid_ppm, relative_density) of one-dimensional arrays. A constant
        posterior returns a single depth with height one to represent a point mass.

    Raises:
        ValueError: Bandwidth or grid size is invalid."""
    from scipy.stats import gaussian_kde
    values, weights = np.asarray(values), np.asarray(weights)
    if not np.isfinite(bandwidth) or bandwidth <= 0:
        raise ValueError('kde_bandwidth must be positive and finite')
    if not isinstance(points, int) or isinstance(points, bool) or points < 64:
        raise ValueError('kde_points must be an integer >= 64')
    if len(values) == 1 or np.ptp(values) == 0:
        return np.array([values[0]]), np.array([1.])
    kde = gaussian_kde(values, weights=weights,
                       bw_method=lambda estimator: estimator.scotts_factor() * bandwidth)
    sigma = float(np.sqrt(kde.covariance[0, 0]))
    # Local grids around samples preserve narrow peaks even with distant tails.
    order = np.argsort(values)
    cumulative = np.cumsum(weights[order]) - .5 * weights[order]
    cumulative /= weights.sum()
    locations = np.interp(np.linspace(0, 1, points), cumulative, values[order])
    grid = np.unique(np.r_[np.linspace(max(0, values.min()-4*sigma), values.max()+4*sigma, points),
                           locations,
                           0.])
    density = kde(grid) + kde(-grid)
    return grid, density / density.max()


def plot_posterior(ax, position, values, weights, color, style):
    """Draw a single peak-normalized posterior ridge on an existing axis.

    Args:
        ax: Matplotlib axis to draw on.
        position: Vertical baseline of the model row in axis data coordinates.
        values: Positive-weight eclipse-depth samples in ppm.
        weights: Matching posterior weights.
        color: Matplotlib-compatible curve and fill color.
        style: Plot settings, including optional kde_bandwidth and kde_points.

    Returns:
        None. Adds a filled ridge, or a vertical marker for a point mass, to ax."""
    grid, density = posterior_density(values, weights, style.get('kde_bandwidth', 1.),
                                      style.get('kde_points', 512))
    if len(grid) == 1:
        ax.vlines(grid[0], position, position-.65, color=color, lw=2, zorder=3)
        return
    ridge = position - .65 * density
    ax.fill_between(grid, position, ridge, color=color, alpha=.3, zorder=3)
    ax.plot(grid, ridge, color=color, lw=1.4, zorder=4)


def observation_extent(observations, band):
    """Return all observed endpoints without imposing nonnegative support."""
    values = []
    for obs in observations:
        if obs['band'] != band:
            continue
        if obs['kind'] == 'measurement':
            values.extend([obs['depth'] - obs['level']*obs['sigma'],
                           obs['depth'] + obs['level']*obs['sigma']])
        elif obs['kind'] == 'interval':
            values.extend([obs['lower'], obs['upper']])
        else:
            values.append(obs['depth'])
    return values


def plot_observations(ax, observations, band, style):
    """Overlay measured constraints distinctly from model reference shading."""
    color = style.get('observation_color', '#7B3294')
    handles, center_drawn = [], False
    selected = sorted((o for o in observations if o['band'] == band),
                      key=lambda o: o['probability'], reverse=True)
    for obs in selected:
        kind = obs['kind']
        coverage = f"{100*obs['probability']:g}%"
        if kind in ('measurement', 'interval'):
            if kind == 'measurement':
                low, high = obs['depth']-obs['level']*obs['sigma'], obs['depth']+obs['level']*obs['sigma']
                meaning = obs['label']
            else:
                low, high = obs['lower'], obs['upper']
                meaning = f"{coverage} {obs['interval_type']} interval"
            ax.axvspan(low, high, facecolor=color, alpha=.12, zorder=0)
            ax.axvline(low, color=color, ls=':', lw=.8)
            ax.axvline(high, color=color, ls=':', lw=.8)
            if not center_drawn:
                ax.axvline(obs['depth'], color=color, ls='-.', lw=1.5)
                center_drawn = True
            label = f'{band}: observed {meaning}'
        else:
            meaning = 'HPD upper endpoint' if kind == 'hpd_upper_endpoint' else 'upper limit'
            ax.axvline(obs['depth'], color=color, ls='-.', lw=1.5)
            # HPD enclosed mass does not define a one-sided upper limit.
            if kind == 'upper_limit':
                ax.plot(obs['depth'], .92, marker='<', color=color,
                        transform=ax.get_xaxis_transform())
            label = f'{band}: observed {coverage} {meaning}'
        handles.append(Line2D([], [], color=color, ls='-.', label=label))
    return handles


def include_observations(ax, observations, band, style):
    """Extend automatic view limits to include observed intervals and bounds."""
    values = observation_extent(observations, band)
    if values and band not in style.get('xlim', {}):
        low, high = ax.get_xlim()
        lower, upper = min(low, min(values)), max(high, max(values))
        padding = .03 * (upper-lower) if upper > lower else 1.
        ax.set_xlim(lower-padding, upper+padding)


def plot_comparison(config, predictions, references, style, output, *, posteriors=None, observations=()):
    """Render eclipse intervals or posterior distributions grouped by dataset.

    Args:
        config: Ordered datasets, models, bands, and optional reference selections.
        predictions: Mapping (dataset, model, band) to five ordered ppm percentiles.
        references: Mapping band to a dictionary with percentile values and label.
        style: Display mode, layout, colors, dimensions, and other plotting options.
        output: Existing pathlib.Path directory in which to save figures.
        observations: Optional normalized observed eclipse constraints.
        posteriors: Optional mapping (dataset, model, band) to (depths, weights);
            required when display is posterior.

    Returns:
        None. Saves PNG/PDF figures and closes them. Posterior overlay mode
        delegates to plot_posterior_overlay."""
    mode = style.get('display', 'intervals')
    if mode not in ('intervals', 'posterior'):
        raise ValueError('display must be intervals or posterior')
    posterior_range = style.get('posterior_range', 'credible')
    if posterior_range not in ('credible', 'full'):
        raise ValueError('posterior_range must be credible or full')
    if mode == 'posterior' and posteriors is None:
        raise ValueError('posterior display requires saved posterior samples')
    layout = style.get('posterior_layout', 'ridges')
    if layout not in ('ridges', 'overlay'):
        raise ValueError('posterior_layout must be ridges or overlay')
    if mode == 'posterior' and layout == 'overlay':
        return plot_posterior_overlay(config, predictions, references, style, output, posteriors, observations)
    groups = config['datasets']
    ids = list(dict.fromkeys(m['model'] for g in groups for m in g['models']))
    settings = style.get('models', {})
    colors = {key: settings.get(key, {}).get('color', f'C{i % 10}') for i, key in enumerate(ids)}
    labels = {key: settings.get(key, {}).get('label', key) for key in ids}
    rows, centers, boundaries = [], [], []
    y = 0
    for group in groups:
        start = y
        for model in group['models']:
            rows.append((y, group['name'], model['model']))
            y += 1
        centers.append((start + y - 1) / 2)
        boundaries.append(y)
        y += style.get('group_gap', 1.)
    combine = style.get('combine_bands', False)
    if not isinstance(combine, bool):
        raise ValueError('combine_bands must be true or false')
    band_groups = [config['bands']] if combine else [[band] for band in config['bands']]
    for bands in band_groups:
        fig, axes = plt.subplots(1, len(bands), sharey=True, squeeze=False,
                                 figsize=(style.get('width', 9) * len(bands),
                                          style.get('height', max(4, .34 * y + 2))))
        handles = [Line2D([], [], color=colors[key], marker='o' if mode == 'intervals' else None, lw=3, label=labels[key]) for key in ids]
        for band, ax in zip(bands, axes[0]):
            if band in references:
                ref = references[band]
                low, lo, median, hi, high = ref['values']
                color = style.get('reference_color', '#666666')
                ax.axvspan(low, high, color=color, alpha=style.get('reference_alpha_997', .10), zorder=0)
                ax.axvspan(lo, hi, color=color, alpha=style.get('reference_alpha_68', .22), zorder=0)
                ax.axvline(median, color=color, ls='--', lw=1.3, zorder=1)
                reference_label = f"{band}: {ref['label']}" if combine else ref['label']
                handles.append(Line2D([], [], color=color, ls='--', label=reference_label))
            for position, dataset, model in rows:
                if mode == 'posterior':
                    values, weights = posteriors[dataset, model, band]
                    plot_posterior(ax, position, values, weights, colors[model], style)
                    continue
                low, lo, median, hi, high = predictions[dataset, model, band]
                ax.hlines(position, low, high, color=colors[model], lw=1.3, zorder=3)
                ax.hlines(position, lo, hi, color=colors[model], lw=5, zorder=4)
                ax.plot(median, position, 'o', color=colors[model], markersize=6, zorder=5)
            for boundary in boundaries[:-1]:
                ax.axhline(boundary - .5 + style.get('group_gap', 1.) / 2, color='.88', lw=.8)
            ax.set_yticks(centers, [g['name'] for g in groups])
            ax.set_ylim(rows[-1][0] + .7, -.85)
            ax.set_xlabel('Eclipse depth (ppm)' if observations else 'Predicted eclipse depth (ppm)')
            ax.set_title(style.get('title', 'Eclipse predictions') + f' — {band}')
            if band in style.get('xlim', {}):
                ax.set_xlim(style['xlim'][band])
            elif mode == 'posterior' and posterior_range == 'credible':
                intervals = [predictions[dataset, model, band] for _, dataset, model in rows]
                if band in references:
                    intervals.append(references[band]['values'])
                lower = min(q[0] for q in intervals)
                upper = max(q[-1] for q in intervals)
                padding = .08 * (upper-lower) if upper > lower else max(1., upper*.08)
                ax.set_xlim(max(0, lower-padding), upper+padding)
            handles.extend(plot_observations(ax, observations, band, style))
            include_observations(ax, observations, band, style)
            ax.grid(axis='x', alpha=.18)
            ax.spines[['top', 'right', 'left']].set_visible(False)
            ax.tick_params(axis='y', length=0)
        if mode == 'intervals':
            handles.extend([Line2D([], [], color='.25', lw=5, label='68% credible interval'),
                            Line2D([], [], color='.25', lw=1.3, label='99.7% credible interval')])
        else:
            for panel, band in zip(axes[0], bands):
                note = 'Weighted KDE; unit peak per curve'
                if posterior_range == 'credible' and band not in style.get('xlim', {}):
                    note += '; view spans 99.7% intervals and observations' if observations else '; view spans 99.7% intervals'
                panel.text(.5, -.10, note, transform=panel.transAxes, ha='center', fontsize=9)
        fig.tight_layout()
        legend = fig.legend(handles=handles, loc='upper center',
                            bbox_to_anchor=(.5, 0),
                            ncol=style.get('legend_columns', 2), frameon=False)
        filename = 'eclipse_predictions_combined' if combine else f'eclipse_predictions_{bands[0]}'
        if mode == 'posterior':
            filename += '_posterior'
        for extension in ('png', 'pdf'):
            fig.savefig(output / f'{filename}.{extension}', dpi=style.get('dpi', 200),
                        bbox_inches='tight', bbox_extra_artists=(legend,))
        plt.close(fig)


def plot_posterior_overlay(config, predictions, references, style, output, posteriors, observations=()):
    """Overlay model posteriors within one panel per dataset and band.

    Args:
        config: Dataset/model/band selections and posterior reference identities.
        predictions: Mapping (dataset, model, band) to five ppm percentiles used
            to determine the optional credible-range viewport.
        references: Mapping band to reference values and display labels.
        style: Colors, KDE options, axis limits, figure dimensions, and band layout.
        output: Existing pathlib.Path directory in which to save figures.
        posteriors: Mapping (dataset, model, band) to (depths_ppm, weights) arrays.

    Returns:
        None. Saves PNG/PDF figures with dataset rows, band columns when combined,
        and a dashed gray reference density repeated in each relevant panel.

    Raises:
        ValueError: A reference lacks saved samples or combine_bands is not boolean."""
    groups = config['datasets']
    ids = list(dict.fromkeys(m['model'] for g in groups for m in g['models']))
    settings = style.get('models', {})
    colors = {key: settings.get(key, {}).get('color', f'C{i % 10}') for i, key in enumerate(ids)}
    labels = {key: settings.get(key, {}).get('label', key) for key in ids}
    reference_keys = {}
    for band in references:
        source = config.get('references', {}).get(band, {})
        key = (source.get('dataset'), source.get('model'), band)
        if key not in posteriors:
            raise ValueError(f'{band}: overlay reference requires a dataset/model with saved '
                             'posterior samples; explicit percentiles cannot define a KDE')
        reference_keys[band] = key
    combine = style.get('combine_bands', False)
    if not isinstance(combine, bool):
        raise ValueError('combine_bands must be true or false')
    band_groups = [config['bands']] if combine else [[band] for band in config['bands']]
    for bands in band_groups:
        fig, axes = plt.subplots(len(groups), len(bands), sharex='col', sharey=True, squeeze=False,
                                 figsize=(style.get('width', 9)*len(bands), style.get('height', 2.3*len(groups)+1)))
        handles = [Line2D([], [], color=colors[key], lw=2, label=labels[key]) for key in ids]
        for row, group in enumerate(groups):
            for column, band in enumerate(bands):
                ax = axes[row, column]
                for model in group['models']:
                    key = (group['name'], model['model'], band)
                    if key == reference_keys.get(band):
                        continue  # Draw this distribution once, as the reference below.
                    grid, density = posterior_density(*posteriors[key], style.get('kde_bandwidth', 1.),
                                                      style.get('kde_points', 512))
                    color = colors[model['model']]
                    if len(grid) == 1:
                        ax.vlines(grid[0], 0, 1, color=color)
                    else:
                        ax.plot(grid, density, color=color, lw=1.6, alpha=.85)
                if band in reference_keys:
                    grid, density = posterior_density(*posteriors[reference_keys[band]],
                                                      style.get('kde_bandwidth', 1.), style.get('kde_points', 512))
                    color = style.get('reference_color', '#666666')
                    if len(grid) == 1:
                        ax.vlines(grid[0], 0, 1, color=color, ls='--', lw=2, zorder=5)
                    else:
                        ax.fill_between(grid, 0, density, color=color, alpha=.15, zorder=0)
                        ax.plot(grid, density, color=color, ls='--', lw=2, zorder=5)
                    label = references[band]['label']
                    if row == 0:
                        handles.append(Line2D([], [], color=color, ls='--', lw=2,
                                              label=f'{band}: {label}' if combine else label))
                if band in style.get('xlim', {}):
                    ax.set_xlim(style['xlim'][band])
                elif style.get('posterior_range', 'credible') == 'credible':
                    intervals = [q for key, q in predictions.items() if key[2] == band]
                    lower, upper = min(q[0] for q in intervals), max(q[-1] for q in intervals)
                    padding = .08*(upper-lower) if upper > lower else max(1., upper*.08)
                    ax.set_xlim(max(0, lower-padding), upper+padding)
                observed_handles = plot_observations(ax, observations, band, style)
                if row == 0:
                    handles.extend(observed_handles)
                ax.set_ylim(0, 1.07)
                if row == len(groups)-1:
                    ax.set_xlabel('Eclipse depth (ppm)' if observations else 'Predicted eclipse depth (ppm)')
                if row == 0:
                    ax.set_title(style.get('title', 'Eclipse predictions') + f' — {band}')
                if column == 0:
                    from textwrap import fill
                    ax.set_ylabel(fill(group['name'], width=24), rotation=0,
                                  ha='right', va='center', labelpad=14)
                ax.spines[['top', 'right', 'left']].set_visible(False)
                ax.tick_params(axis='y', length=0)
                ax.grid(alpha=.18)
        for band, ax in zip(bands, axes[0]):
            include_observations(ax, observations, band, style)
        fig.supxlabel('Relative density: each curve scaled to unit peak', fontsize=10)
        fig.tight_layout()
        legend = fig.legend(handles=handles, loc='upper center', bbox_to_anchor=(.5, 0),
                            ncol=style.get('legend_columns', 2), frameon=False)
        filename = 'eclipse_predictions_combined' if combine else f'eclipse_predictions_{bands[0]}'
        for extension in ('png', 'pdf'):
            fig.savefig(output / f'{filename}_posterior_overlay.{extension}', dpi=style.get('dpi', 200),
                        bbox_inches='tight', bbox_extra_artists=(legend,))
        plt.close(fig)
