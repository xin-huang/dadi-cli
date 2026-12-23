# Statistical testing

## Bootstrapped spectrum generation

To perform uncertainty analysis, `dadi` offers [an approach](https://dadi.readthedocs.io/en/latest/user-guide/uncertainty-analysis/) using the Godambe Information Matrix (GIM). To utilize this method, users should begin by using the `GenerateFs` subcommand to generate bootstrapped data from VCF files.

In this example, we generate `20` bootstraps using the `--bootstrap` argument to save time, though we recommend users perform `100` bootstraps for more robust results. The `--chunk-size` argument specifies the maximum length of the chromosome chunks, which are then randomly drawn with replacement to create the bootstrapped chromosomes. The `--output` argument sets the prefix for the output files and the directory where the allele frequency spectra from the bootstrapped chromosomes will be stored.

```
dadi-cli GenerateFs --vcf examples/data/1KG.YRI.CEU.syn.vcf.gz --pop-info examples/data/1KG.YRI.CEU.popfile.txt --pop-ids YRI CEU --projections 20 20 --polarized --bootstrap 20 --chunk-size 1000000 --seed 12345 --output examples/results/fs/bootstrapping_syn/1KG.YRI.CEU.20.syn

dadi-cli GenerateFs --vcf examples/data/1KG.YRI.CEU.non.vcf.gz --pop-info examples/data/1KG.YRI.CEU.popfile.txt --pop-ids YRI CEU --projections 20 20 --polarized --bootstrap 20 --chunk-size 1000000 --seed 12345 --output examples/results/fs/bootstrapping_non/1KG.YRI.CEU.20.non
```

Estimating the uncertainty of DFE parameters requires bootstraps from both synonymous and nonsynonymous SNPs, because the synonymous bootstraps are used to adjust \\(\theta\\) for the nonsynonymous bootstraps. Each pair of synonymous and nonsynonymous bootstraps must therefore be drawn from the same chromosome chunks, so please use the same `--seed`, `--chunk-size`, and `--bootstrap` in both commands. `StatDFE` pairs the files by the bootstrap number at the end of their names, but it cannot detect whether they were generated with different seeds or chunk sizes.

The same seed only selects the same chunks if both VCF files are divided into the same chunks. This requires the chromosomes to be in the same order in both files, and the last SNPs on each chromosome to fall in the same chunk. This may not be the case for sparse data or genomes with many short scaffolds. Using a larger `--chunk-size` makes a difference in the last chunk less likely.

The output files from the above commands can be found in the `bootstrapping_syn` directory for synonymous SNPs and the `bootstrapping_non` directory for non-synonymous SNPs [here](https://github.com/xin-huang/dadi-cli/tree/master/examples/results/fs). 

## Confidence interval estimation

After obtaining bootstrapped spetra, users can estimate the confidence intervals for the demographic or DFE parameters.

For our [demographic inference example](https://dadi-cli.readthedocs.io/en/revision/userguide/demog/), users can use the following command to estimate the confidence intervals for the demographic parameters:

```         
dadi-cli StatDM --fs examples/results/fs/1KG.YRI.CEU.20.syn.unfolded.fs --model split_mig --demo-popt examples/results/demog/1KG.YRI.CEU.20.split_mig.demog.params.InferDM.bestfits --grids 60 80 100 --bootstrapping-dir examples/results/fs/bootstrapping_syn/ --output examples/results/stat/1KG.YRI.CEU.20.split_mig.bestfit.demog.params.godambe.ci
```

For our [DFE inference example](https://dadi-cli.readthedocs.io/en/revision/userguide/dfe/), users can use the following command to estimate the confidence intervals for the 1D DFE parameters:

```         
dadi-cli StatDFE --fs examples/results/fs/1KG.YRI.CEU.20.non.unfolded.fs --syn-fs examples/results/fs/1KG.YRI.CEU.20.syn.unfolded.fs --dfe-popt examples/results/dfe/1KG.YRI.CEU.20.split_mig.dfe.1D_lognormal.params.InferDFE.bestfits --cache1d examples/results/caches/1KG.YRI.CEU.20.split_mig_sel_single_gamma.spectra.bpkl --pdf1d lognormal --bootstrapping-nonsynonymous-dir examples/results/fs/bootstrapping_non/ --bootstrapping-synonymous-dir examples/results/fs/bootstrapping_syn/ --output examples/results/stat/1KG.YRI.CEU.20.split_mig.bestfit.dfe.1D_lognormal.params.godambe.ci
```

Here, `--fs` is the nonsynonymous spectrum used to infer the DFE, and `--syn-fs` is the synonymous spectrum from the original data. If `--syn-fs` is not provided, the mean size of the synonymous bootstraps is used to approximate the size of the synonymous spectrum.

If entries are masked in `--fs` or `--syn-fs`, for example with `--mask-singletons` in `GenerateFs`, the same mask is applied to the bootstraps. The bootstraps cannot have masked entries that are not masked in the original spectrum, and must be folded if the original spectrum is folded.

These commands use the bootstrapped spectra to estimate the confidence intervals for the respective parameters, providing more robust and reliable inference results.

## Output

The results are stored in [1KG.YRI.CEU.20.split_mig.bestfit.demog.params.godambe.ci](https://github.com/xin-huang/dadi-cli/blob/master/examples/results/stat/1KG.YRI.CEU.20.split_mig.bestfit.demog.params.godambe.ci) and [1KG.YRI.CEU.20.split_mig.bestfit.dfe.1D_lognormal.params.godambe.ci](https://github.com/xin-huang/dadi-cli/blob/master/examples/results/stat/1KG.YRI.CEU.20.split_mig.bestfit.dfe.1D_lognormal.params.godambe.ci), respectivly.

The 95% confidence intervals for the demographic parameters in our [demographic inference example](https://dadi-cli.readthedocs.io/en/revision/userguide/demog/) are shown below: 

```
Estimated 95% uncerts (theta adj), with step size 0.1): [8.16433704e-02 1.69732145e-02 2.92713502e-02 1.02567252e-01
 2.92730845e-03 3.61553174e+02]
Lower bounds of 95% confidence interval : [2.15236755e+00 5.04919241e-01 2.59593066e-01 1.11276435e+00
 1.75964778e-02 6.43128090e+03]
Upper bounds of 95% confidence interval : [2.31565429e+00 5.38865670e-01 3.18135767e-01 1.31789885e+00
 2.34510947e-02 7.15438725e+03]

Estimated 95% uncerts (theta adj), with step size 0.01): [9.06256949e-02 2.07975297e-02 2.27156514e-02 8.96844604e-02
 2.76610241e-03 3.66458463e+02]
Lower bounds of 95% confidence interval : [2.14338522e+00 5.01094925e-01 2.66148765e-01 1.12564714e+00
 1.77576838e-02 6.42637561e+03]
Upper bounds of 95% confidence interval : [2.32463661e+00 5.42689985e-01 3.11580068e-01 1.30501606e+00
 2.32898886e-02 7.15929254e+03]

Estimated 95% uncerts (theta adj), with step size 0.001): [8.55177670e-02 1.28240321e-02 3.15721636e-03 1.57409891e-02
 2.46307874e-03 3.36245119e+02]
Lower bounds of 95% confidence interval : [2.14849315e+00 5.09068423e-01 2.85707200e-01 1.19959061e+00
 1.80607075e-02 6.45658895e+03]
Upper bounds of 95% confidence interval : [2.31952868e+00 5.34716487e-01 2.92021633e-01 1.23107259e+00
 2.29868650e-02 7.12907919e+03]
```

Three different step sizes (0.1, 0.01, and 0.001) are tested when using the GIM. Ideally, 95% confidence intervals will be consistent across step sizes. For each step size:

- `Estimated 95% uncerts` shows the estimated uncertainty at the 95% confidence level for each parameter.
- `Lower bounds of 95% confidence interval` provides the lower bounds of the 95% confidence intervals for each parameter. The parameters and their order match those in [1KG.YRI.CEU.20.split_mig.demog.params.InferDM.bestfits](examples/results/demog/1KG.YRI.CEU.20.split_mig.demog.params.InferDM.bestfits). The parameters are `nu1`, `nu2`, `T`, `m`, `misid`, `theta`. For example, if the best fit value of `nu1` is `2.234010915680658` and the estimated uncertainty at the 95% confidence level with step size 0.1 for `nu1` is `0.08164337`, its lower bound is calculated as `2.234010915680658 - 0.08164337 = 2.15236755`.
- `Upper bounds of 95% confidence interval` shows the upper bounds of the 95% confidence intervals for each parameter.

For step size 0.1, the confidence intervals for each demographic parameters are:

| Parameter | 95% confidence interval |
| - | - |
| `nu1` | [2.15236755, 2.31565429] |
| `nu2` | [0.50491924, 0.53886567] |
| `T` | [0.25959307, 0.31813577] |
| `m` | [1.11276435, 1.31789885] |
| `misid` | [0.01759648, 0.02345109] |
| `theta` | [6431.28090, 7154.38725] |

## Arguments

### `StatDM`

| Argument | Description |
| - | - |
| `--fs` | Frequency spectrum of mutations used for inference. To generate the frequency spectrum, please use `dadi-cli GenerateFs`. Can be an HTML link. |
| `--model` | Name of the demographic model. To check available demographic models, please use `dadi-cli Model`. |
| `--model-file` | Name of python module file (not including .py) that contains custom models to use. Can be an HTML link. Default: None. |
| `--grids` | Sizes of grids. Default: Based on sample size. |
| `--nomisid` | Enable to *not* include a parameter modeling ancestral state misidentification when data are polarized. |
| `--output` | Name of the output file. |
| `--constants` | Fixed parameters during the inference or using Godambe analysis. Use -1 to indicate a parameter is NOT fixed. Default: None. |
| `--eps` | Step sizes to try for Godambe analysis. Default: [0.1, 0.01, 0.001]. |
| `--demo-popt` | File contains the bestfit demographic parameters, generated by `dadi-cli BestFit`. |
| `--bootstrapping-dir` | Directory containing boostrapping spectra. |
| `--logscale` | Determine whether estimating the uncertainties by assuming log-normal distribution of parameters; Default: False. |

### `StatDFE`

| Argument | Description |
| - | - |
| `--fs` | Frequency spectrum of the nonsynonymous mutations used for DFE inference. To generate the frequency spectrum, please use `dadi-cli GenerateFs`. |
| `--syn-fs` | Frequency spectrum of the synonymous mutations from the original data, used to adjust theta for each bootstrap. If not provided, the mean size of the synonymous bootstraps is used as an approximation. |
| `--cache1d` | File name of the 1D DFE cache. To generate the cache, please use `dadi-cli GenerateCache`. |
| `--cache2d` | File name of the 2D DFE cache. To generate the cache, please use `dadi-cli GenerateCache`. |
| `--pdf1d` | 1D probability density function for the DFE inference. To check available probability density functions, please use `dadi-cli Pdf`. |
| `--pdf2d` | 2D probability density function for the joint DFE inference. To check available probability density functions, please use `dadi-cli Pdf`. |
| `--nomisid` | Enable to *not* include a parameter modeling ancestral state misidentification when data are polarized. |
| `--output` | Name of the output file. |
| `--constants` | Fixed parameters during the inference or using Godambe analysis. Use -1 to indicate a parameter is NOT fixed. Default: None. |
| `--eps` | Step sizes to try for Godambe analysis. Default: [0.1, 0.01, 0.001]. |
| `--dfe-popt` | File containing the bestfit DFE parameters, generated by `dadi-cli BestFit`. |
| `--bootstrapping-nonsynonymous-dir` | Directory containing nonsynonymous bootstrapping spectra. Must have the same bootstrap numbers as the synonymous bootstrapping spectra. |
| `--bootstrapping-synonymous-dir` | Directory containing synonymous bootstrapping spectra, required to adjust nonsynonymous theta for differences in synonymous theta. Generate them with the same `--seed`, `--chunk-size`, and `--bootstrap` as the nonsynonymous bootstrapping spectra. |
| `--logscale` | Determine whether estimating the uncertainties by assuming log-normal distribution of parameters; Default: False. |
