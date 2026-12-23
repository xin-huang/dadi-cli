import dadi
import dadi.Godambe
import dadi.DFE as DFE
import glob, os, pickle, re
import numpy as np
from typing import Optional
from dadi_cli.Models import get_model
from dadi_cli.Pdfs import get_dadi_pdf
from dadi_cli.utilities import get_opts_and_theta, convert_to_None, pts_l_func


def godambe_stat_demograpy(
    fs: str, 
    func: callable, 
    grids: tuple[int], 
    output: str, 
    bootstrap_dir: str, 
    demo_popt: str, 
    fixed_params: list[Optional[float]], 
    logscale: bool, 
    eps_l: list[float],
) -> None:
    """
    Calculates Godambe statistics for demographic inference, estimating parameter uncertainties 
    using bootstrapped frequency spectra.

    Parameters
    ----------
    fs : str
        Path to the file containing the frequency spectrum.
    func : callable
        Demographic model function to be used for simulations.
    grids : tuple[int]
        Grid sizes for numerical integration.
    output : str
        File path for writing the output results.
    bootstrap_dir : str
        Directory containing bootstrapped frequency spectra files.
    demo_popt : str
        Path to the file containing the best-fit demographic parameters.
    fixed_params : list[Optional[float]]
        List of fixed parameters where `None` indicates parameters to be inferred.
    logscale : bool
        If True, statistics are calculated on a logarithmic scale.
    eps_l : list[float]
        List of epsilon values for numerical differentiation when calculating the Godambe matrix.

    Raises
    ------
    ValueError
        If `bootstrap_dir` has no spectra.
        If `fs` and the bootstraps have different sample sizes or masked entries.

    """
    # We want the best fits from the demograpic fit.
    # We set the second argument to true, since we want
    # all the parameters from the file.
    demo_popt, theta, param_names = get_opts_and_theta(demo_popt, post_infer=True)
    fixed_params = convert_to_None(fixed_params, len(demo_popt))
    free_params = _free_params(demo_popt, fixed_params)
    fs_file = fs
    fs = dadi.Spectrum.from_file(fs_file)
    if grids is None:
        grids = pts_l_func(fs.sample_sizes)
    fs_boot_files = glob.glob(bootstrap_dir + "/*.fs")
    if fs_boot_files == []:
        raise ValueError(f"ERROR:\n{bootstrap_dir} is empty\n")
    all_boot = []
    for f in fs_boot_files:
        boot_fs = dadi.Spectrum.from_file(f)
        all_boot.append(boot_fs)
    all_boot = _match_bootstraps(fs, all_boot, fs_file, "the bootstraps")

    if param_names[-2] == 'misid':
        func = dadi.Numerics.make_anc_state_misid_func(func)

    func_ex = dadi.Numerics.make_extrap_func(func)

    def gfunc(free_params, ns, pts):
        params = _convert_free_params(free_params, fixed_params)
        return func_ex(params, ns, pts)

    with open(output, "w") as f:
        for eps in eps_l:
            popt = np.array(free_params)
            uncerts_adj = dadi.Godambe.GIM_uncert(
                gfunc, grids, all_boot, popt, fs, multinom=True, log=logscale, eps=eps
            )
            # Add theta into popt
            popt = np.append(popt, np.array([theta]))
            # param_string = '\t'.join(param_names[1:])
            # f.write(f"Description\t{param_string}\n")

            f.write(
                "Estimated 95% uncerts (theta adj), with step size "
                + str(eps)
                + "): {0}".format(1.96 * uncerts_adj)
                + "\n"
            )
            if logscale:
                f.write(
                    "Lower bounds of 95% confidence interval : {0}".format(
                        np.exp(np.log(popt) - 1.96 * uncerts_adj)
                    )
                    + "\n"
                )
                f.write(
                    "Upper bounds of 95% confidence interval : {0}".format(
                        np.exp(np.log(popt) + 1.96 * uncerts_adj)
                    )
                    + "\n\n"
                )
            else:
                f.write(
                    "Lower bounds of 95% confidence interval : {0}".format(
                         popt - 1.96 * uncerts_adj
                    )
                    + "\n"
                )
                f.write(
                    "Upper bounds of 95% confidence interval : {0}".format(
                        popt + 1.96 * uncerts_adj
                    )
                    + "\n\n"
                )


def godambe_stat_dfe(
    fs: str,
    cache1d: str,
    cache2d: str,
    sele_dist: str,
    sele_dist2: str,
    pdf_file: str,
    output: str,
    bootstrap_syn_dir: str,
    bootstrap_non_dir: str,
    dfe_popt: str,
    fixed_params: list[Optional[float]],
    logscale: bool,
    eps_l: list[float],
    syn_fs: Optional[str] = None,
) -> None:
    """
    Calculates Godambe statistics for DFE inference using cached frequency spectra and bootstrapping.

    Parameters
    ----------
    fs : str
        Path to the file containing the nonsynonymous frequency spectrum the DFE was fit to.
    cache1d : str
        Path to the file containing 1D frequency spectra cache.
    cache2d : str
        Path to the file containing 2D frequency spectra cache.
    sele_dist : str
        Name of the 1D PDF for modeling DFE.
    sele_dist2 : str
        Name of the 2D PDF for modeling DFE.
    pdf_file : str
        Name of file with custom probability density function model(s) in it.
    output : str
        File path for the output results.
    bootstrap_syn_dir : str
        Directory containing bootstrapped frequency spectra for synonymous mutations.
        Each file is paired with the nonsynonymous file with the same bootstrap number.
    bootstrap_non_dir : str
        Directory containing bootstrapped frequency spectra for non-synonymous mutations.
    dfe_popt : str
        Path to the file containing the best-fit DFE parameters.
    fixed_params : list[Optional[float]]
        List of fixed parameters where `None` indicates parameters to be inferred.
    logscale : bool
        If True, calculations are done on a logarithmic scale.
    eps_l : list[float]
        List of epsilon values for numerical differentiation when calculating the Godambe matrix.
    syn_fs : str, optional
        Path to the file containing the synonymous frequency spectrum from the original data, used to
        scale theta for each bootstrap. If None, the mean size of the synonymous bootstraps is used instead.

    Raises
    ------
    ValueError
        If neither `cache1d` nor `cache2d` is provided.
        If the synonymous and nonsynonymous bootstraps cannot be paired by bootstrap number.
        If `fs` and the nonsynonymous bootstraps, or `syn_fs` and the synonymous bootstraps,
        have different sample sizes or masked entries.

    """
    if not cache1d and not cache2d:
        raise ValueError("At least one of cache1d or cache2d must be provided.")

    dfe_popt, theta, param_names = get_opts_and_theta(dfe_popt, post_infer=True)
    fixed_params = convert_to_None(fixed_params, len(dfe_popt))
    free_params = _free_params(dfe_popt, fixed_params)

    fs_file = fs
    fs = dadi.Spectrum.from_file(fs_file)
    all_syn_boot, all_non_boot = _load_paired_bootstraps(bootstrap_syn_dir, bootstrap_non_dir)
    all_non_boot = _match_bootstraps(fs, all_non_boot, fs_file, "the nonsynonymous bootstraps")
    boot_theta_adjusts = _boot_theta_adjusts(all_syn_boot, syn_fs)

    if cache1d is not None:
        s1 = pickle.load(open(cache1d, "rb"))
        sfunc = s1.integrate
    if cache2d is not None:
        s2 = pickle.load(open(cache2d, "rb"))
        sfunc = s2.integrate

    if sele_dist2 is not None:
        sele_dist2, _ = get_dadi_pdf(sele_dist2, pdf_file)
    if sele_dist is not None:
        sele_dist, _ = get_dadi_pdf(sele_dist, pdf_file)
    else:
        sele_dist = sele_dist2

    if (cache1d is not None) and (cache2d is not None):
        mfunc = dadi.DFE.mixture
        if param_names[-2] == 'misid':
            mfunc = dadi.Numerics.make_anc_state_misid_func(mfunc)

        def func(free_params, ns, pts):
            # for mixture model, pin = [mu, sigma, p0, misid]
            # Add in gammapos parameter
            # fix rho=0
            params = _convert_free_params(free_params, fixed_params)
            return mfunc(
                params,
                None,
                s1,
                s2,
                sele_dist,
                sele_dist2,
                theta,
                None,
                exterior_int=True,
            )

    elif (cache1d is not None) or (cache2d is not None):
        if param_names[-2] == 'misid':
            sfunc = dadi.Numerics.make_anc_state_misid_func(sfunc)

        def func(free_params, ns, pts):
            params = _convert_free_params(free_params, fixed_params)
            return sfunc(params, None, sele_dist, theta, None, exterior_int=True)

    with open(output, "w") as f:
        for eps in eps_l:
            free_params = np.array(free_params)
            uncerts_adj = dadi.Godambe.GIM_uncert(
                func,
                [],
                all_non_boot,
                free_params,
                fs,
                multinom=False,
                log=logscale,
                eps=eps,
                boot_theta_adjusts=boot_theta_adjusts,
            )

            f.write(
                "Estimated 95% uncerts (theta adj), with step size "
                + str(eps)
                + "): {0}".format(1.96 * uncerts_adj)
                + "\n"
            )
            if logscale:
                f.write(
                    "Lower bounds of 95% confidence interval : {0}".format(
                        np.exp(np.log(free_params) - 1.96 * uncerts_adj)
                    )
                    + "\n"
                )
                f.write(
                    "Upper bounds of 95% confidence interval : {0}".format(
                        np.exp(np.log(free_params) + 1.96 * uncerts_adj)
                    )
                    + "\n\n"
                )
            else:
                f.write(
                    "Lower bounds of 95% confidence interval : {0}".format(
                        free_params - 1.96 * uncerts_adj
                    )
                    + "\n"
                )
                f.write(
                    "Upper bounds of 95% confidence interval : {0}".format(
                        free_params + 1.96 * uncerts_adj
                    )
                    + "\n\n"
                )


def _bootstrap_files_by_number(bootstrap_dir: str) -> dict[int, str]:
    """
    Finds the bootstrapped frequency spectra in a directory and indexes them by bootstrap number.

    Parameters
    ----------
    bootstrap_dir : str
        Directory containing bootstrapped frequency spectra. File names must end in the
        bootstrap number, e.g. `<prefix>.bootstrapping.0.fs` from `dadi-cli GenerateFs`.

    Returns
    -------
    dict[int, str]
        File paths keyed by bootstrap number.

    Raises
    ------
    ValueError
        If the directory has no spectra, a file name does not end in a number,
        or two files have the same number.

    """
    files = {}
    for path in glob.glob(bootstrap_dir + "/*.fs"):
        match = re.search(r"(\d+)\.fs$", os.path.basename(path))
        if match is None:
            raise ValueError(
                f"ERROR:\nCannot find a bootstrap number at the end of the file name {path}\n"
            )
        number = int(match.group(1))
        if number in files:
            raise ValueError(
                f"ERROR:\n{files[number]} and {path} have the same bootstrap number\n"
            )
        files[number] = path
    if not files:
        raise ValueError(f"ERROR:\n{bootstrap_dir} is empty\n")
    return files


# Each synonymous bootstrap is used to adjust theta for the nonsynonymous
# bootstrap drawn from the same chunks of the genome. glob returns files in
# arbitrary order, so we match the files by their bootstrap number.
def _load_paired_bootstraps(
    bootstrap_syn_dir: str,
    bootstrap_non_dir: str,
) -> tuple[list[dadi.Spectrum], list[dadi.Spectrum]]:
    """
    Loads synonymous and nonsynonymous bootstraps, paired by bootstrap number.

    Parameters
    ----------
    bootstrap_syn_dir : str
        Directory containing bootstrapped frequency spectra for synonymous mutations.
    bootstrap_non_dir : str
        Directory containing bootstrapped frequency spectra for non-synonymous mutations.

    Returns
    -------
    tuple[list[dadi.Spectrum], list[dadi.Spectrum]]
        The synonymous and nonsynonymous bootstraps, both ordered by bootstrap number.

    Raises
    ------
    ValueError
        If the two directories do not contain the same bootstrap numbers.

    """
    syn_files = _bootstrap_files_by_number(bootstrap_syn_dir)
    non_files = _bootstrap_files_by_number(bootstrap_non_dir)
    unpaired = sorted(syn_files.keys() ^ non_files.keys())
    if unpaired:
        raise ValueError(
            f"ERROR:\n{bootstrap_syn_dir} and {bootstrap_non_dir} do not contain the same "
            f"bootstrap numbers. Unpaired bootstrap numbers: {unpaired}\n"
        )
    numbers = sorted(syn_files)
    syn_boots = [dadi.Spectrum.from_file(syn_files[n]) for n in numbers]
    non_boots = [dadi.Spectrum.from_file(non_files[n]) for n in numbers]
    return syn_boots, non_boots


# The bootstraps stand in for the original data, so they must cover the same
# entries. If, for example, singletons are masked in only one of them, the
# uncertainties are wrong but the calculation still runs. The parameters were
# inferred with the mask of the data, so that mask is applied to the bootstraps.
# Entries masked only in the bootstraps cannot be recovered.
def _match_bootstraps(
    data: dadi.Spectrum,
    boots: list[dadi.Spectrum],
    data_file: str,
    boots_name: str,
) -> list[dadi.Spectrum]:
    """
    Applies the mask of the original data to its bootstraps, after checking that they are compatible.

    Parameters
    ----------
    data : dadi.Spectrum
        Frequency spectrum from the original data.
    boots : list[dadi.Spectrum]
        Bootstrapped frequency spectra.
    data_file : str
        Path to the file containing `data`, used in error messages.
    boots_name : str
        Description of `boots`, used in error messages.

    Returns
    -------
    list[dadi.Spectrum]
        Copies of the bootstraps with the same masked entries as `data`.

    Raises
    ------
    ValueError
        If any of the bootstraps has different sample sizes from `data`, is folded when `data`
        is not (or the reverse), or has masked entries that are not masked in `data`.

    """
    if any(not np.array_equal(b.sample_sizes, data.sample_sizes) for b in boots):
        raise ValueError(
            f"ERROR:\n{data_file} and {boots_name} do not have the same sample sizes\n"
        )
    if any(b.folded != data.folded for b in boots):
        raise ValueError(
            f"ERROR:\n{data_file} and {boots_name} must be either all folded or all unfolded\n"
        )
    if any(np.any(b.mask & ~data.mask) for b in boots):
        raise ValueError(
            f"ERROR:\n{boots_name} have masked entries that are not masked in {data_file}\n"
        )
    if any(np.any(data.mask & ~b.mask) for b in boots):
        print(f"Note: Applying the mask of {data_file} to {boots_name}.\n")
    return [dadi.Spectrum(b, mask=data.mask, mask_corners=False) for b in boots]


def _boot_theta_adjusts(
    syn_boots: list[dadi.Spectrum],
    syn_fs: Optional[str] = None,
) -> list[float]:
    """
    Calculates theta for each bootstrap relative to theta for the original data,
    using the number of synonymous mutations.

    Parameters
    ----------
    syn_boots : list[dadi.Spectrum]
        Bootstrapped frequency spectra for synonymous mutations.
    syn_fs : str, optional
        Path to the file containing the synonymous frequency spectrum from the original data.
        If None, its size is approximated by the mean size of the synonymous bootstraps.

    Returns
    -------
    list[float]
        Relative theta for each bootstrap, in the order of `syn_boots`.

    Raises
    ------
    ValueError
        If the bootstraps are not compatible with `syn_fs` (see `_match_bootstraps`).

    """
    boot_sizes = [b.sum() for b in syn_boots]
    if syn_fs is None:
        print(
            "Note: --syn-fs was not provided. Using the mean size of the synonymous bootstraps "
            "to approximate the size of the original synonymous frequency spectrum.\n"
        )
        data_size = np.mean(boot_sizes)
    else:
        data = dadi.Spectrum.from_file(syn_fs)
        syn_boots = _match_bootstraps(data, syn_boots, syn_fs, "the synonymous bootstraps")
        boot_sizes = [b.sum() for b in syn_boots]
        data_size = data.sum()
    return [size / data_size for size in boot_sizes]


# Because we don't want confidence intervals estimated
# on fixed parameters, we find the free parameters
# that we will pass into Godambe.
def _free_params(
    dfe_popt: list[float], 
    fixed_params: list[Optional[float]]
) -> list[float]:
    """
    Identifies and returns the free parameters for Godambe statistics calculation
    based on a list of best-fit parameters and a corresponding list of fixed indicators.

    Parameters
    ----------
    dfe_popt : list[float]
        List of the best-fit parameters for DFE inference.
    fixed_params : list[None]
        List indicating which parameters are fixed. `None` signifies that a parameter is free.

    Returns
    -------
    list[float]
        List of the free parameters, extracted from `dfe_popt` based on `fixed_params`.

    """
    free_params = []
    free_index = {}
    fixed_index = {}
    index_free_fixed = {}
    for i in range(len(fixed_params)):
        if fixed_params[i] == None:
            free_params.append(dfe_popt[i])
            free_index[i] = dfe_popt[i]
            index_free_fixed[i] = ("free", i)
        else:
            fixed_index[i] = fixed_params[i]
    return free_params


# Because the free params need to be passed into Godambe and func but also
# need to contain any fixed parameters used to generate the model or DFE
# we use the free parameters to recreate the optimal parameters.
def _convert_free_params(
    free_params: list[float], 
    fixed_params: list[Optional[float]]
) -> list[float]:
    """
    Recreates the complete list of optimal parameters by merging free parameters with their fixed counterparts.

    Parameters
    ----------
    free_params : list[float]
        List of the free parameters, these are the parameters that have been optimized.
    fixed_params : list[Optional[float]]
        List indicating which parameters are fixed (specified as actual values) or free (specified as None).

    Returns
    -------
    list[float]
        List of the optimal parameters, combining free and fixed parameters into a single parameter vector.

    """
    params = []
    ii = 0
    for i in range(len(fixed_params)):
        if fixed_params[i] == None:
            params.append(free_params[ii])
            ii += 1
        else:
            params.append(fixed_params[i])

    params = np.array(params)
    return params
