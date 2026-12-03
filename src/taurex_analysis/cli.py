"""Independent retrieval, post-processing and plotting commands."""
import argparse
import json
from pathlib import Path


def main(argv=None):
    import sys
    argv = list(sys.argv[1:] if argv is None else argv)
    dispatch = {'predictive': 'predictive_cli', 'compare-optical': 'optical_cli', 'compare-eclipse-predictions': 'eclipse_predictions_cli', 'compare-eclipse-predictions-stats': 'eclipse_prediction_statistics_cli'}
    if argv and argv[0] in dispatch:
        from importlib import import_module
        return import_module('taurex_analysis.postprocess.'+dispatch[argv[0]]).main(argv[1:])
    parser=argparse.ArgumentParser(prog='taurex-analysis')
    commands=parser.add_subparsers(dest='command',required=True)
    retrieve=commands.add_parser('retrieve',help='Run a configured sampler; no plots')
    retrieve.add_argument('experiment',type=Path)
    retrieve.add_argument('--output',type=Path,required=True)
    mode=retrieve.add_mutually_exclusive_group()
    mode.add_argument('--check',action='store_true')
    mode.add_argument('--smoke',action='store_true')
    run=commands.add_parser('run',help='Run retrieval, post-processing and plotting in sequence')
    run.add_argument('experiment',type=Path)
    run.add_argument('--output',type=Path,required=True)
    run.add_argument('--analysis-config',type=Path)
    run.add_argument('--plot-config',type=Path)
    run.add_argument('--smoke',action='store_true')
    post=commands.add_parser('postprocess',help='Evaluate an existing posterior; no sampling or plots')
    post.add_argument('results',type=Path);post.add_argument('--output',type=Path,required=True)
    post.add_argument('--config',type=Path)
    plot=commands.add_parser('plot',help='Render saved predictions without model dependencies')
    plot.add_argument('analysis',type=Path);plot.add_argument('--output',type=Path)
    plot.add_argument('--config',type=Path,help='Plotting settings JSON')
    stellar=commands.add_parser('prepare-stellar', help='Prepare the supported PHOENIX spectrum only')
    stellar.add_argument('inputs', type=Path)
    stellar.add_argument('--force-download', action='store_true',
                         help='Re-download the PHOENIX catalog and required source FITS files')
    stellar.add_argument('--grid-teff', type=float, metavar='K',
                         help='Pin Teff to an exact grid value; interpolate other unpinned axes')
    stellar.add_argument('--grid-logg', type=float, metavar='DEX',
                         help='Pin logg to an exact grid value')
    stellar.add_argument('--grid-metallicity', type=float, metavar='DEX',
                         help='Pin [M/H] to an exact grid value')
    responses=commands.add_parser('prepare-responses', help='Register responses from a published bundle')
    responses.add_argument('inputs', type=Path)
    responses.add_argument('--library', type=Path, required=True)
    responses.add_argument('--bands', nargs='+', required=True, help='Exact response names, not groups')
    publish=commands.add_parser('publish-responses',help='Publish an immutable shared response bundle')
    publish.add_argument('inputs',type=Path)
    publish.add_argument('--library',type=Path,required=True)
    for command in dispatch:
        commands.add_parser(command,help='Run '+command+' analysis')
    args=parser.parse_args(argv)
    if args.command in ('retrieve', 'run'):
        from .config import load
        from .retrieval.runner import retrieve
        config=load(args.experiment)
        if args.command == 'run':
            # Validate presentation settings before starting expensive sampling.
            from .plotting.config import validate
            analysis_options=json.loads(args.analysis_config.read_text()) if args.analysis_config else {}
            plot_options=validate(json.loads(args.plot_config.read_text()) if args.plot_config else {})
            count=analysis_options.get('posterior_draws',0)
            if not isinstance(count,int) or count < 0:
                parser.error('posterior_draws must be a nonnegative integer')
        if args.smoke:
            config['smoke']=True
            config['sampler']['settings'].update(nlive=20,tol=2.)
            if config['model']['family']=='atmosphere':
                config['model']['settings']['atmosphere']['nlayers']=12
                config['opacity_stride']=300
        output=retrieve(config,args.output,check=getattr(args,'check',False))
        if args.command == 'run':
            from .postprocess.predictions import process
            from .plotting.runner import plot
            analysis=process(output,output/'analysis',analysis_options)
            plot(analysis,config=plot_options)
    elif args.command=='postprocess':
        from .postprocess.predictions import process
        options=json.loads(args.config.read_text()) if args.config else {}
        output=process(args.results,args.output,options)
    elif args.command=='publish-responses':
        from .data.response_library import publish
        output=publish(args.inputs,args.library)
    elif args.command=='prepare-stellar':
        from .data.stellar import prepare_stellar
        prepare_stellar(args.inputs, force_download=args.force_download,
                        grid_teff=args.grid_teff, grid_logg=args.grid_logg,
                        grid_metallicity=args.grid_metallicity)
        output=args.inputs
    elif args.command=='prepare-responses':
        from .data.response_library import prepare_response_manifest
        output=prepare_response_manifest(args.inputs, args.library, args.bands)
    else:
        from .plotting.runner import plot
        output=plot(args.analysis,args.output,config=json.loads(args.config.read_text()) if args.config else None)
    print(f'Saved to {output}')
