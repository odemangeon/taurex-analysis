"""Weighted eclipse posterior comparisons, independent of rendering and KDE."""
import csv
from pathlib import Path

import numpy as np
from scipy.stats import wasserstein_distance

from .bands import band_quantiles


def posterior_summary(values, weights):
    """Compute a weighted median and population standard deviation in ppm.

    Args:
        values: One-dimensional array of finite nonnegative eclipse depths in ppm.
        weights: Matching finite nonnegative posterior weights with positive total.

    Returns:
        Tuple (median_ppm, std_ppm), using the project's weighted-quantile
        convention and variance about the weighted mean, without a sample correction."""
    values, weights = np.asarray(values), np.asarray(weights)
    median = float(band_quantiles(values[:, None], weights)[2, 0])
    weights = weights / weights.sum()
    mean = np.sum(weights * values)
    std = float(np.sqrt(np.sum(weights * (values - mean)**2)))
    return median, std


def observational_scales(path, bands):
    """Select explicitly defined observational scales for distance normalization.

    Args:
        path: Optical constraints CSV path, or None when scales are unavailable.
        bands: Band names for which to select observational constraints.

    Returns:
        Mapping of available bands to value_ppm, kind, probability, reference,
        and source_row. Prefers a 68% HPD half-width; otherwise uses a 99.7% HPD
        upper endpoint directly. Neither scale is asserted to be a standard deviation.

    Raises:
        ValueError: Matching constraints are ambiguous or define an invalid scale."""
    if path is None:
        return {}
    with Path(path).open() as handle:
        rows = list(csv.DictReader(handle))
    scales = {}
    for band in bands:
        selected = [r for r in rows if r.get('band') == band]
        inner = [r for r in selected if r.get('kind') == 'interval'
                 and r.get('interval_type', '').upper() == 'HPD'
                 and np.isclose(float(r['probability']), .68, rtol=0, atol=1e-8)]
        upper = [r for r in selected if r.get('kind') == 'hpd_upper_endpoint'
                 and np.isclose(float(r['probability']), .997, rtol=0, atol=1e-8)]
        candidates = inner or upper
        if not candidates:
            continue
        if len(candidates) != 1:
            raise ValueError(f'{band}: ambiguous observational scale; multiple matching constraints')
        row = candidates[0]
        if inner:
            lo, hi = float(row['delta_lower_ppm']), float(row['delta_upper_ppm'])
            if not np.isfinite([lo, hi]).all() or not lo <= 0 <= hi:
                raise ValueError(f'{band}: invalid 68% HPD offsets')
            value, kind, probability = (hi-lo)/2, 'hpd_68_half_width', .68
        else:
            value, kind, probability = float(row['depth_ppm']), 'hpd_997_upper_endpoint', .997
        if not np.isfinite(value) or value <= 0:
            raise ValueError(f'{band}: observational scale must be positive and finite')
        scales[band] = dict(value_ppm=value, kind=kind, probability=probability,
                            reference=row.get('reference', ''), source_row=row)
    return scales


def compare(config, posteriors, scales):
    """Compare each selected eclipse posterior with its band's reference posterior.

    Args:
        config: Dataset/model/band selections and dataset/model reference mappings.
        posteriors: Mapping (dataset, model, band) to (depths_ppm, weights) arrays.
        scales: Band-to-observational-scale mapping from observational_scales.

    Returns:
        List of row dictionaries with medians, standard deviations, signed offsets,
        standardized offsets, weighted Wasserstein-1 distances, observationally
        scaled distances, reference identities, and status fields. Undefined
        standardized offsets or observational ratios are None.

    Raises:
        ValueError: A selected band has no configured posterior reference."""
    rows = []
    summaries = {key: posterior_summary(*posterior) for key, posterior in posteriors.items()}
    for band in config['bands']:
        ref = config.get('references', {}).get(band, {})
        reference_key = (ref.get('dataset'), ref.get('model'), band)
        if reference_key not in posteriors:
            raise ValueError(f'{band}: statistics require a configured dataset/model reference with posterior samples')
        reference_values, reference_weights = posteriors[reference_key]
        ref_median, ref_std = summaries[reference_key]
        scale = scales.get(band)
        for group in config['datasets']:
            for model in group['models']:
                key = (group['name'], model['model'], band)
                values, weights = posteriors[key]
                median, std = summaries[key]
                delta = median-ref_median
                denominator = float(np.hypot(std, ref_std))
                # Two point masses have no posterior-width scale, even if identical.
                z = delta/denominator if denominator > 0 else None
                distance = float(wasserstein_distance(values, reference_values, weights, reference_weights))
                rows.append(dict(dataset=group['name'], model=model['model'], band=band,
                                 reference_dataset=reference_key[0], reference_model=reference_key[1],
                                 median_ppm=median, reference_median_ppm=ref_median,
                                 std_ppm=std, reference_std_ppm=ref_std,
                                 delta_median_ppm=delta, standardized_offset=z,
                                 standardized_offset_status='ok' if denominator > 0 else 'zero_combined_width',
                                 wasserstein_ppm=distance,
                                 r_obs=distance/scale['value_ppm'] if scale else None,
                                 observational_scale_ppm=scale['value_ppm'] if scale else None,
                                 observational_scale_kind=scale['kind'] if scale else 'unavailable',
                                 observational_scale_probability=scale['probability'] if scale else None,
                                 observational_scale_reference=scale['reference'] if scale else '',
                                 r_obs_status='ok' if scale else 'missing_observational_scale'))
    return rows
