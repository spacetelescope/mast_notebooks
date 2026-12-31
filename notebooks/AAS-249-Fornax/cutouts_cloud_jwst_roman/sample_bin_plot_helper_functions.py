"""
Helper funtions to obtain a random sample from a property binning,
and to plot RGB images from cutouts.
"""

import copy
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
from astropy.visualization import make_lupton_rgb, ManualInterval


def get_binned_random_sample_x_y(
    cat,  # Catalog as a Table
    key_x=None,  # x axis catalog column name
    key_y=None,  # y axis catalog column name
    x_bin_limits=(18, 26),  # x bin limits
    x_n_bins=9,  # Number of x bins
    y_bin_limits=(0.05, 1),  # y bin limits, in arcsec
    y_n_bins=9,  # Number of y bins
    y_bin_log=True,  # Use log for y bins
    random_seed=42,  # Random number generator seed for reproducibility
):
    """
    Function to bin and randomly sample a set of objects
    over the specified x and y properties.

    Parameters
    ----------
    cat : `astropy.table.Table`
        Input catalog for binning and random sampling.

    key_x : str
        Column name of cat, for the values to use for the x bins.

    key_y : str
        Column name of cat, for the values to use for the y bins.

    x_bin_limits : list-like
        Limits for the x bins. Default: (18, 26).

    x_n_bins : int
        Number of x bins. Default: 9.

    y_bin_limits : list-like
        Limits for the y bins. Default: (0.05, 1).

    y_n_bins : int
        Number of y bins. Default: 9.

    y_bin_log : bool
        Option to use logarithmic spacing for y bins or not.
        Default: True (i.e., use logarithmic bin spacing).

    random_seed : int
        Random number generator seed, for reproducibility.
        Default: 42.

    Returns
    -------
    sample_inds : list
        Indices of the randomly-drawn sample for bins that
        contain objects from the input catalog.

    x_bins : list
        List of x bin boundaries (with length x_n_bins + 1).

    y_bins : list
        List of y bin boundaries (with length y_n_bins + 1).

    inds_nodata : list
        List of the original list positional indices for
        bins that do not contain any objects from the input catalog.

    """

    if key_x is None:
        raise ValueError("'key_x' must be set!")
    if key_y is None:
        raise ValueError("'key_y' must be set!")

    # Define mag, size bin boundaries:
    x_bins = np.linspace(*x_bin_limits, num=x_n_bins + 1)
    if y_bin_log:
        y_bins = np.logspace(
            *[np.log10(lim) for lim in y_bin_limits], num=y_n_bins + 1
        )
    else:
        y_bins = np.linspace(*y_bin_limits, num=y_n_bins + 1)

    # Digitize catalog to assign each object to a bin:
    x_indices = np.digitize(cat[key_x], x_bins)
    y_indices = np.digitize(cat[key_y], y_bins)

    # Create array of original index numbers for easy lookup
    orig_inds = np.arange(len(cat))

    sample_inds = []
    # Get indices of random sample, in order of the bins:
    # To work with plotting, give index order in terms of
    # largest size, brightest mag -> largest size, dimmest mag,
    # then decreasing in size.
    rng = np.random.default_rng(random_seed)
    for i in range(y_n_bins):  # y axis bins
        for j in range(x_n_bins):  # x axis bins
            sel = (x_indices == (j + 1)) & (y_indices == (i + 1))

            # Get subset of entry indices
            inds_subset = orig_inds[sel]
            if len(inds_subset) > 0:
                # Draw a random index from the original set of indices:
                sample_inds.append(
                    int(rng.choice(orig_inds[sel]))
                )  # Convert from np.int64

            else:
                sample_inds.append(None)

    def get_index_partition_data_nodata(sample_inds):
        """
        Helper function to get array of indices
        within the original list with, without actual catalog entries

        Parameters
        ----------
        sample_inds : list
            List of randomly-drawn indices from a table,
            over a set of bins. This list contains None
            for bins that do not contain any objects.

        Returns
        -------
        sample_inds_trim : list
            List containing indices with None entries removed.

        inds_nodata : list
            List containing positional indices (within the original list)
            for where the original indices were None.
            If no None values in the original list, this list is empty.

        """
        # sample_inds can contain None.
        # Get lookup list of indices in original list sample_inds
        # that have values or are None:
        sample_inds_trim = [ind for ind in sample_inds if ind is not None]
        inds_nodata = [i for i, ind in enumerate(sample_inds) if ind is None]

        return sample_inds_trim, inds_nodata

    sample_inds, inds_nodata = get_index_partition_data_nodata(sample_inds)

    # Return indices of random sample with data, indices x bin boundaries,
    # y bin boundaries, and indices of where there was no data in
    # the original bin list
    return sample_inds, x_bins, y_bins, inds_nodata


def reconstruct_with_data_nodata(cutouts, inds_nodata, labels=None):
    """
    Function to reconstruct cutouts list with missing indices.
    None is inserted into the cutouts list for bins with
    no matching catalog entries.

    If a list of labels is passed, None is also inserted into the
    labels list for bins not containing any objects.

    Parameters
    ----------
    cutouts : list-like
        List of cutout images from bins containing data.

    inds_nodata : list-like
        List containing indices from the original bin-order
        of bins (if any) that contained no objects.

    labels : list-like, optional
        List of labels from bins containing data.

    Returns
    -------
    cutouts_reconstr : list
        Reconstructed list of cutouts, with None inserted for
        bins not containing any objects.

    labels_reconstr : list, optional
        If `labels` is set, returns a reconstructed list of
        labels with None inserted for bins not containing any objects.

    """
    # Add back in no-position (None) entries:
    if len(inds_nodata) == 0:
        return cutouts

    cutouts_reconstr = copy.deepcopy(cutouts)
    for ind in inds_nodata:
        cutouts_reconstr.insert(ind, None)

    if labels is None:
        return cutouts_reconstr

    return cutouts_reconstr, reconstruct_with_data_nodata(
        list(labels), inds_nodata  # ensure a list,
    )


def plot_rgbs(
    cutouts_list,
    xbin_bounds=None,
    ybin_bounds=None,
    grid_xlabel=None,
    grid_ylabel=None,
    nrows=3,
    ncols=4,
    labels=None,
    title=None,
    Q=3,  # pylint: disable=C0103
    stretch=0.8,  # make_lupton_rgb values tuned for these examples
    l_pctl=1,  # Lower visualization scaling limit percentile
    u_pctl=99,  # Upper visualization scaling limit percentile
    ylog=True,  # Set y axis as log
):
    """
    Function to plot a grid of RGB color images,
    displaying the property bin boundaries on an outer axis

    Parameters
    ----------
    cutouts_list : list-like
        Reconstructed list of cutout images (with `None` entries
        if there are no objects in that bin).

    xbin_bounds : list-like
        List of x-axis bin boundaries (edges),
        with length one longer than the number of bins.

    ybin_bounds : list-like
        List of y-axis bin boundaries (edges),
        with length one longer than the number of bins.

    grid_xlabel : list-like
        List of x-axis bin labels (the bin values),
        with length equal to the number of bins.

    grid_ylabel : list-like
        List of y-axis bin labels (the bin values),
        with length equal to the number of bins.

    nrows : int, optional
        Number of rows for axes grid. Default: 3.

    ncols : int, optional
        Number of columns for axes grid. Default: 4.

    labels : list-like, optional
        Cutout labels (of same length as cutouts_list).

    title : str, optional
        Plot title.

    Q : float, optional
        Asinh softening parameter for make_lupton_rgb()
        RGB image scaling. See Astropy documentation (Notes).
        Default: 3.

    stretch : float, optional
        Linear stretch for make_lupton_rgb() RGB image scaling.
        See Astropy documentation (Notes).
        Default: 0.8.

    l_pctl : float, optional
        Lower percentile of cutout values used to derived
        cutout scaling interval lower limit.
        Default: 1.

    u_pctl : float, optional
        Upper percentile of cutout values used to derived
        cutout scaling interval upper limit.
        Default: 99.

    Returns
    -------
    f, axes, outer_ax : Figure, list of axes, outer axis
        Matplotlib figure, list containing the cutout axes,
        and the outer figure axis.

    Notes
    -----
    Astropy documentation for make_lupton_rgb():
    https://docs.astropy.org/en/stable/api/astropy.visualization.make_lupton_rgb.html

    """

    if xbin_bounds is None:
        raise ValueError("'xbin_bounds' must be set!")
    if ybin_bounds is None:
        raise ValueError("'ybin_bounds' must be set!")
    if grid_xlabel is None:
        raise ValueError("'grid_xlabel' must be set!")
    if grid_ylabel is None:
        raise ValueError("'grid_ylabel' must be set!")

    if labels is not None:
        if len(labels) != len(cutouts_list):
            raise ValueError(
                "If set, 'labels' must have same length as 'cutouts_list'!"
            )

    # Create figure and axes
    scale = 1.5  # Inches scaling
    f = plt.figure(figsize=(scale * ncols, scale * nrows))
    if title is not None:
        f.suptitle(title, y=0.91)

    gs = GridSpec(nrows, ncols, hspace=0.01, wspace=0.01)

    # Outer axis for property grid:
    outer_ax = f.add_subplot(gs[:, :])
    outer_ax.set_xlabel(grid_xlabel)
    outer_ax.set_ylabel(grid_ylabel)

    # Inner axes for cutouts:
    axes = []
    for i in range(nrows):
        for j in range(ncols):
            axes.append(f.add_subplot(gs[i, j]))

    # Helper functions to get images,
    # scaling limit intervals from the 3 bands:
    def get_imgs_list(cutouts):
        """
        Get the image 2d arrays out of a list of Cutout2D objects.

        Parameters
        ----------
        cutouts : list-like
            List of Cutout2D objects.
            If cutouts is None (no objects in bin), returns None.

        Returns
        -------
        cutouts_data : list
            Image stored in Cutout2D.data for each cutout in the input list.
        """
        # List of Cutout2D objects
        # Image stored in Cutout2D.data
        if cutouts is not None:
            return [getattr(cutout, "data", None) for cutout in cutouts]
        else:
            # No position:
            return None

    def get_intervals(imgs, l_pctl, u_pctl):
        """
        Compute the minimum and maximum value intervals
        for cutout images, using the lower and upper percentile
        values within each image.

        Parameters
        ----------
        imgs : list-like
            List of images. None entries not permitted.

        l_pctl : float
            Lower percentile value.

        u_pctl : float
            Upper percentile value.

        Returns
        -------
        intervals : list
            List of ManualInterval instances with
            vmin, vmax specified by the lower, upper
            percentile values of each image, respectively.
        """
        intervals = []
        for img in imgs:
            if img is None:
                raise ValueError("Input images cannot be None!")
            intervals.append(
                ManualInterval(
                    vmin=np.nanpercentile(img, l_pctl),
                    vmax=np.nanpercentile(img, u_pctl),
                )
            )
        return intervals

    # Iterate over cutouts:
    for i in range(
        len(ybin_bounds) - 1
    ):  # y axis bins -- boundary is 1 longer than bins
        for j in range(
            len(xbin_bounds) - 1
        ):  # x axis bins -- boundary is 1 longer than bins
            # invert i for axis to match gridspec axis order
            # Inverted i index * number of x bins + j
            k_axis = (len(ybin_bounds) - 2 - i) * (len(xbin_bounds) - 1) + j
            k = i * (len(xbin_bounds) - 1) + j

            if k < len(cutouts_list):
                # Get multiband cutouts, calculate each band's
                # percentile interval
                imgs = get_imgs_list(cutouts_list[k])
                if (imgs is not None) and all(img is not None for img in imgs):
                    intervals = get_intervals(imgs, l_pctl, u_pctl)

                    # Make and display an RGB image from the 3 bands
                    axes[k_axis].imshow(
                        make_lupton_rgb(
                            *imgs, Q=Q, stretch=stretch, interval=intervals
                        ),
                        origin="lower",
                    )
                    if labels is not None:
                        # Add an object label annotation
                        axes[k_axis].annotate(
                            labels[k],
                            (0.95, 0.95),
                            xycoords="axes fraction",
                            color="white",
                            fontsize=6,
                            ha="right",
                            va="top",
                        )
            # Turn off axis ticks, labels
            axes[k_axis].set_axis_off()

    # Set outer axis boundaries and ticks
    if xbin_bounds is not None:
        outer_ax.set_xticks(xbin_bounds)
        outer_ax.set_xlim([xbin_bounds[0], xbin_bounds[-1]])
    if ybin_bounds is not None:
        if ylog:
            outer_ax.set_ylim(
                [np.log10(ybin_bounds[0]), np.log10(ybin_bounds[-1])]
            )
            outer_ax.set_yticks(
                np.log10(ybin_bounds),
                labels=[f"{val:0.2f}" for val in ybin_bounds],
            )
        else:
            outer_ax.set_ylim([ybin_bounds[0], ybin_bounds[-1]])
            outer_ax.set_yticks(ybin_bounds)

    return f, axes, outer_ax
