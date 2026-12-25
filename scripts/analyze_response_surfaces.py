"""
Joint response surface analysis for multiple measurements.

Supports:
- Single-measurement response surfaces (OD600 or Nd_uM)
- Joint multi-objective analysis (OD600 + Nd_uM)
- Pareto frontier computation
- 3D surface and contour visualizations
"""

import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Optional, Tuple
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import RBF, WhiteKernel
from sklearn.preprocessing import StandardScaler
from scipy.interpolate import RBFInterpolator
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse, Patch
from matplotlib.lines import Line2D

def _parse_measurement_files(items: list) -> dict:
    """
    Parse MEASUREMENT:PATH string pairs into a measurement->Path mapping.

    Parameters
    ----------
    items : list[str]
        Strings in "MEASUREMENT:PATH" format (e.g., ["OD600:/path/stats.tsv"])

    Returns
    -------
    dict[str, Path]
        Mapping of measurement name to file path

    Raises
    ------
    ValueError
        If any item does not contain a colon separator

    Examples
    --------
    >>> _parse_measurement_files(["OD600:/a/b.tsv"])
    {'OD600': PosixPath('/a/b.tsv')}
    >>> _parse_measurement_files(["OD600-bad"])
    Traceback (most recent call last):
        ...
    ValueError: Invalid format 'OD600-bad': expected 'MEASUREMENT:PATH' (e.g., 'OD600:/path/to/file.tsv')
    """
    result = {}
    for item in items:
        if ":" not in item:
            raise ValueError(
                f"Invalid format '{item}': expected 'MEASUREMENT:PATH' "
                "(e.g., 'OD600:/path/to/file.tsv')"
            )
        measurement, path = item.split(":", 1)
        result[measurement] = Path(path)
    return result


def _select_plot_axes(df: "pd.DataFrame") -> tuple:
    """
    Select the 2 best ingredient axes to vary in a response surface plot.

    Ranks ingredients by absolute Pearson correlation with the response column,
    falling back to range when correlation is NaN (e.g., constant ingredient).
    Picking by correlation rather than range ensures the plotted surface reflects
    dimensions that actually drive the response, not just large-range nuisance
    variables.

    Parameters
    ----------
    df : pd.DataFrame
        Replicate statistics dataframe with ``attrs['response_col']`` and
        ``attrs['ingredient_cols']`` set.

    Returns
    -------
    tuple[str, str]
        Names of (ingredient_1, ingredient_2) with highest absolute correlation.

    Examples
    --------
    >>> import pandas as pd, numpy as np
    >>> rng = np.random.default_rng(0)
    >>> response = rng.uniform(0, 1, 20)
    >>> df = pd.DataFrame({
    ...     "BigRange_mM": np.linspace(0, 1000, 20),
    ...     "HighCorr_uM": response * 2,
    ...     "resp": response,
    ... })
    >>> df.attrs["response_col"] = "resp"
    >>> df.attrs["ingredient_cols"] = ["BigRange_mM", "HighCorr_uM"]
    >>> _select_plot_axes(df)
    ('HighCorr_uM', 'BigRange_mM')
    """
    ingredient_cols = df.attrs['ingredient_cols']
    response_col = df.attrs['response_col']
    y = df[response_col]

    scores = {}
    for col in ingredient_cols:
        corr = df[col].corr(y)
        scores[col] = abs(corr) if not np.isnan(corr) else 0.0

    sorted_cols = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    return sorted_cols[0][0], sorted_cols[1][0]


def _parse_objectives(items: list) -> dict:
    """
    Parse MEASUREMENT:maximize|minimize string pairs into a measurement->bool mapping.

    Parameters
    ----------
    items : list[str]
        Strings in "MEASUREMENT:maximize" or "MEASUREMENT:minimize" format.

    Returns
    -------
    dict[str, bool]
        Mapping of measurement name to True (maximize) or False (minimize).

    Raises
    ------
    ValueError
        If any item does not contain a colon, or direction is not maximize/minimize.

    Examples
    --------
    >>> _parse_objectives(["OD600:maximize", "Nd_uM:minimize"])
    {'OD600': True, 'Nd_uM': False}
    >>> _parse_objectives(["OD600-up"])
    Traceback (most recent call last):
        ...
    ValueError: Invalid format 'OD600-up': expected 'MEASUREMENT:maximize|minimize'
    """
    result = {}
    for item in items:
        if ":" not in item:
            raise ValueError(
                f"Invalid format '{item}': expected 'MEASUREMENT:maximize|minimize' "
                "(e.g., 'OD600:maximize' or 'Nd_uM:minimize')"
            )
        measurement, direction = item.split(":", 1)
        if direction not in ("maximize", "minimize"):
            raise ValueError(
                f"Invalid direction '{direction}' for '{measurement}': "
                "must be 'maximize' or 'minimize'"
            )
        result[measurement] = direction == "maximize"
    return result


def _detect_ingredient_columns(df: "pd.DataFrame", exclude_measurements: list | None = None) -> list:
    """
    Auto-detect ingredient columns from a replicate statistics DataFrame.

    Identifies numeric columns with ingredient-like suffixes (_first, _mM, _uM, _nM)
    while excluding measurement stats, metadata columns, and any column whose name
    starts with a known response-variable measurement name.

    The ``exclude_measurements`` parameter solves a naming ambiguity: a column like
    ``Nd_uM`` (the 96-well plate readout) contains ``_uM`` and would otherwise be
    mis-classified as an ingredient, despite being a response variable.  Passing
    ``exclude_measurements=["Nd_uM"]`` ensures it is treated as a response.  The
    corresponding media ingredient ``NdCl3_uM_first`` is unaffected because it does
    not start with ``"Nd_uM"``.

    Parameters
    ----------
    df : pd.DataFrame
        Replicate statistics dataframe
    exclude_measurements : list[str], optional
        Response-variable measurement names (e.g. ``["OD600", "Nd_uM"]``).
        Any column whose name starts with one of these strings is excluded
        from the ingredient set even if it would otherwise match an ingredient
        pattern.

    Returns
    -------
    list
        Sorted list of ingredient column names

    Examples
    --------
    >>> import pandas as pd, numpy as np
    >>> df = pd.DataFrame({
    ...     "NdCl3_uM_first": [1.0, 2.0],  # ingredient
    ...     "Nd_uM": [2.5, 3.0],            # 96-well readout (NOT ingredient)
    ...     "Nd_uM_t3_absolute_mean": [2.5, 3.0],  # stats column
    ... })
    >>> _detect_ingredient_columns(df, exclude_measurements=["Nd_uM"])
    ['NdCl3_uM_first']
    """
    exclude_patterns = [
        '_mean', '_std', '_sem', '_cv', '_t1', '_t2', '_t3',
        'Condition_ID', 'Replicate', 'count', 'max_', 'fold_change',
        'percent_change', 'difference', 'Type', 'Plate',
    ]
    ingredient_suffixes = ('_first', '_mM', '_uM', '_nM')
    measurement_prefixes = tuple(exclude_measurements) if exclude_measurements else ()

    cols = []
    for col in df.columns:
        if measurement_prefixes and col.startswith(measurement_prefixes):
            continue
        if any(pattern in col for pattern in exclude_patterns):
            continue
        if col.endswith(ingredient_suffixes) or any(s in col for s in ('_mM', '_uM', '_nM')):
            try:
                pd.to_numeric(df[col], errors='raise')
                cols.append(col)
            except (ValueError, TypeError):
                pass
    return cols


class ResponseSurfaceAnalyzer:
    """
    Analyze response surfaces for experimental data.

    Supports single and multi-measurement analysis with Gaussian Process models.

    Attributes
    ----------
    mode : str
        Analysis mode ('absolute' or 'relative')
    models : dict
        Mapping of measurement_name -> GP model
    scalers : dict
        Mapping of measurement_name -> StandardScaler
    data : dict
        Mapping of measurement_name -> DataFrame

    Examples
    --------
    >>> analyzer = ResponseSurfaceAnalyzer(mode="absolute")
    >>> analyzer.load_data({"OD600": Path("stats.tsv")})
    >>> gp = analyzer.fit_response_surface("OD600")
    >>> predictions = analyzer.predict_surface("OD600", grid_points=20)
    """

    def __init__(self, mode: str = "absolute", endpoint: Optional[str] = None):
        """
        Initialize response surface analyzer.

        Parameters
        ----------
        mode : str
            Analysis mode ('absolute' or 'relative')
        endpoint : str, optional
            Force the response-column timepoint to 't2' or 't3' instead of the
            default t2>t3>max_ fallback (#576: that silent default reproduces a
            DIFFERENT Pareto frontier than the pinned round-1 artifact, which was
            computed at t3 back when t2 did not yet exist as an endpoint). None
            (default) preserves the original auto-fallback behaviour.
        """
        if mode not in ["absolute", "relative"]:
            raise ValueError(f"Invalid mode: {mode}. Must be 'absolute' or 'relative'")
        if endpoint not in (None, "t2", "t3"):
            raise ValueError(f"Invalid endpoint: {endpoint!r}. Must be None, 't2', or 't3'")

        self.mode = mode
        self.endpoint = endpoint
        self.models: Dict[str, GaussianProcessRegressor] = {}  # measurement_name -> GP model
        self.scalers: Dict[str, StandardScaler] = {}  # measurement_name -> StandardScaler
        self.data: Dict[str, pd.DataFrame] = {}  # measurement_name -> DataFrame

    def load_data(
        self,
        measurement_files: Dict[str, Path]
    ) -> None:
        """
        Load replicate statistics for multiple measurements.

        Parameters
        ----------
        measurement_files : dict
            Mapping of measurement_name -> path to replicate_statistics file
            Example: {
                "OD600": "outputs/.../replicate_statistics_absolute.tsv",
                "Nd_uM": "outputs/.../replicate_statistics_nd_absolute.tsv"
            }

        Raises
        ------
        ValueError
            If required columns are missing from data files
        FileNotFoundError
            If measurement file does not exist
        """
        for measurement, file_path in measurement_files.items():
            if not file_path.exists():
                raise FileNotFoundError(f"File not found: {file_path}")

            df = pd.read_csv(file_path, sep="\t")

            # Get measurement column. Default order: t2 (canonical round-2 endpoint
            # after the abiotic-correction analysis) > t3 (legacy round-1 endpoint;
            # used when t2 is unavailable) > max_ fallback. self.endpoint, when set,
            # forces a single timepoint instead of this auto-fallback (#576): round-1
            # data carries BOTH t2 and t3, so the auto default silently picks t2 even
            # for the frozen t3-based Pareto frontier, reproducing a DIFFERENT frontier.
            if self.mode == "absolute":
                if self.endpoint:
                    candidates = [f"{measurement}_{self.endpoint}_absolute_mean"]
                else:
                    candidates = [
                        f"{measurement}_t2_absolute_mean",
                        f"{measurement}_t3_absolute_mean",
                        f"max_{measurement}_absolute",
                    ]
            elif self.mode == "relative":
                if self.endpoint:
                    candidates = [f"{measurement}_{self.endpoint}_fold_change_mean"]
                else:
                    candidates = [
                        f"{measurement}_t2_fold_change_mean",
                        f"{measurement}_t3_fold_change_mean",
                        f"max_{measurement}_relative",
                    ]
            else:
                raise ValueError(f"Unknown mode: {self.mode}")

            response_col = next((c for c in candidates if c in df.columns), None)
            if response_col is None:
                raise ValueError(
                    f"No response column found in {file_path}. "
                    f"Tried: {candidates}. Available: {list(df.columns)}"
                )

            # Auto-detect ingredient columns, explicitly excluding the measurement
            # name so that a bare response column (e.g. "Nd_uM") is never
            # misclassified as an ingredient alongside the media ingredient
            # "NdCl3_uM_first".
            ingredient_cols = _detect_ingredient_columns(df, exclude_measurements=[measurement])
            if not ingredient_cols:
                raise ValueError(f"No ingredient columns detected in {file_path}")

            # Detect std column: replace _mean with _std in the response column name
            std_col: Optional[str] = None
            if '_mean' in response_col:
                std_col_candidate = response_col.replace('_mean', '_std')
                if std_col_candidate in df.columns:
                    std_col = std_col_candidate

            # Store response column name alongside the data for downstream use
            df.attrs['response_col'] = response_col
            df.attrs['std_col'] = std_col
            df.attrs['ingredient_cols'] = ingredient_cols

            self.data[measurement] = df

    def fit_response_surface(
        self,
        measurement: str,
        kernel = None
    ) -> GaussianProcessRegressor:
        """
        Fit Gaussian Process response surface for a single measurement.

        Parameters
        ----------
        measurement : str
            Measurement name (e.g., "OD600", "Nd_uM")
        kernel : optional
            GP kernel (default: RBF + WhiteKernel)

        Returns
        -------
        GaussianProcessRegressor
            Fitted GP model

        Raises
        ------
        ValueError
            If measurement data not loaded
        """
        if measurement not in self.data:
            raise ValueError(f"No data loaded for measurement: {measurement}")

        df = self.data[measurement]
        ingredient_cols = df.attrs['ingredient_cols']

        # Extract features (ingredient concentrations)
        X = df[ingredient_cols].values

        # Extract response (measurement value)
        y_col = df.attrs['response_col']
        y = df[y_col].values

        # Standardize features
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X)
        self.scalers[measurement] = scaler

        # Default kernel: RBF + noise
        if kernel is None:
            kernel = RBF(length_scale=1.0) + WhiteKernel(noise_level=0.1)

        # Fit GP model
        gp = GaussianProcessRegressor(
            kernel=kernel,
            n_restarts_optimizer=10,
            random_state=42,
            normalize_y=True
        )
        gp.fit(X_scaled, y)

        self.models[measurement] = gp

        return gp

    def predict_surface(
        self,
        measurement: str,
        grid_points: int = 20
    ) -> pd.DataFrame:
        """
        Generate response surface predictions over the 2-D ingredient projection.

        Projects observed data onto the two ingredients most correlated with the
        response and fits a thin-plate-spline RBF interpolator directly in that
        2-D space.  Other ingredients are fixed at their median.

        GP prediction is intentionally avoided for the grid because a 6-ingredient
        GP with sparse data (n≈69) converges to near-zero RBF length scale,
        producing a perfectly flat surface (all predictions equal to the prior mean).
        RBF interpolation in 2D avoids this by working only in the projection space
        where actual observations provide coverage.

        Parameters
        ----------
        measurement : str
            Measurement name (e.g. "OD600", "Nd_uM")
        grid_points : int
            Number of grid points per dimension (grid is grid_points × grid_points)

        Returns
        -------
        pd.DataFrame
            Predictions with columns: all ingredient columns (non-plot axes at
            median) + ``{measurement}_pred`` + ``{measurement}_std`` (zeros;
            RBF is deterministic).

        Raises
        ------
        ValueError
            If no model fitted for measurement
        """
        if measurement not in self.models:
            raise ValueError(f"No model fitted for {measurement}")

        df = self.data[measurement]
        ingredient_cols = df.attrs['ingredient_cols']
        response_col = df.attrs['response_col']

        # Identify 2 ingredients most correlated with the response
        ingredient_1, ingredient_2 = _select_plot_axes(df)

        # Training observations projected to the 2 selected axes
        sx = df[ingredient_1].values.astype(float)
        sy = df[ingredient_2].values.astype(float)
        sz = df[response_col].values.astype(float)

        # 2D prediction grid in original (physical) units
        x1_range = np.linspace(float(sx.min()), float(sx.max()), grid_points)
        x2_range = np.linspace(float(sy.min()), float(sy.max()), grid_points)
        X1, X2 = np.meshgrid(x1_range, x2_range)

        # Unit-normalise training coords so both axes contribute equally
        xr = float(sx.max() - sx.min()) or 1.0
        yr = float(sy.max() - sy.min()) or 1.0
        pts = np.column_stack([(sx - sx.min()) / xr, (sy - sy.min()) / yr])
        xi  = np.column_stack(
            [(X1.ravel() - sx.min()) / xr, (X2.ravel() - sy.min()) / yr]
        )

        rbf = RBFInterpolator(pts, sz, smoothing=5.0, kernel="thin_plate_spline")
        y_pred = rbf(xi)
        y_std = np.zeros(len(y_pred), dtype=float)

        # Build output DataFrame: all ingredient columns, non-plot axes at median
        grid_data = []
        for k in range(grid_points * grid_points):
            row = {col: float(df[col].median()) for col in ingredient_cols}
            row[ingredient_1] = X1.ravel()[k]
            row[ingredient_2] = X2.ravel()[k]
            grid_data.append(row)

        grid_df = pd.DataFrame(grid_data)
        grid_df[f"{measurement}_pred"] = y_pred
        grid_df[f"{measurement}_std"] = y_std

        return grid_df

    def compute_pareto_frontier(
        self,
        measurement_1: str,
        measurement_2: str,
        maximize_1: bool = True,
        maximize_2: bool = True,
    ) -> pd.DataFrame:
        """
        Compute Pareto frontier for multi-objective optimization.

        Identifies conditions that are Pareto-optimal given the per-measurement
        objective directions.  Set ``maximize_1=True, maximize_2=False`` for the
        OD600-vs-Nd_uM case (high growth, low residual lanthanide).

        Parameters
        ----------
        measurement_1 : str
            First measurement (e.g., "OD600")
        measurement_2 : str
            Second measurement (e.g., "Nd_uM")
        maximize_1 : bool
            If True, maximise measurement_1; if False, minimise it.
        maximize_2 : bool
            If True, maximise measurement_2; if False, minimise it.

        Returns
        -------
        pd.DataFrame
            Pareto-optimal conditions

        Raises
        ------
        ValueError
            If measurements not loaded or column mismatch
        """
        if measurement_1 not in self.data:
            raise ValueError(f"No data loaded for measurement: {measurement_1}")
        if measurement_2 not in self.data:
            raise ValueError(f"No data loaded for measurement: {measurement_2}")

        # Get predictions for both measurements
        # Use actual experimental data points
        df1 = self.data[measurement_1]
        df2 = self.data[measurement_2]

        # Merge on Condition_ID
        merged = pd.merge(
            df1, df2,
            on="Condition_ID",
            suffixes=(f"_{measurement_1}", f"_{measurement_2}")
        )

        # Extract objectives using stored response column names.
        # Pandas adds suffixes only when a column name appears in BOTH dataframes
        # (collision). We detect this by checking whether each response column
        # exists in the other dataframe's columns.
        resp1 = df1.attrs['response_col']
        resp2 = df2.attrs['response_col']

        col1 = f"{resp1}_{measurement_1}" if resp1 in df2.columns else resp1
        col2 = f"{resp2}_{measurement_2}" if resp2 in df1.columns else resp2

        obj1 = merged[col1]
        obj2 = merged[col2]

        # Compute Pareto frontier
        # A point is Pareto-optimal if no other point dominates it.
        # j dominates i when j is at least as good on every objective AND
        # strictly better on at least one.
        pareto_mask = np.ones(len(merged), dtype=bool)

        def _at_least_as_good(val_j: float, val_i: float, maximize: bool) -> bool:
            return val_j >= val_i if maximize else val_j <= val_i

        def _strictly_better(val_j: float, val_i: float, maximize: bool) -> bool:
            return val_j > val_i if maximize else val_j < val_i

        for i in range(len(merged)):
            for j in range(len(merged)):
                if i != j:
                    ok1 = _at_least_as_good(obj1.iloc[j], obj1.iloc[i], maximize_1)
                    ok2 = _at_least_as_good(obj2.iloc[j], obj2.iloc[i], maximize_2)
                    better = (
                        _strictly_better(obj1.iloc[j], obj1.iloc[i], maximize_1) or
                        _strictly_better(obj2.iloc[j], obj2.iloc[i], maximize_2)
                    )
                    if ok1 and ok2 and better:
                        pareto_mask[i] = False
                        break

        pareto_df = merged[pareto_mask].copy()

        return pareto_df

    def plot_3d_surface(
        self,
        measurement: str,
        output_path: Path,
        format: str = "pdf"
    ) -> None:
        """
        Generate 3D surface plot for a single measurement.

        Parameters
        ----------
        measurement : str
            Measurement name
        output_path : Path
            Output file path (without extension)
        format : str
            Image format (pdf, png)

        Raises
        ------
        ValueError
            If measurement not in data
        """
        # Get surface predictions
        surface_df = self.predict_surface(measurement, grid_points=20)

        # Identify the 2 varied ingredients (same selection as predict_surface)
        df = self.data[measurement]
        ingredient_1, ingredient_2 = _select_plot_axes(df)

        # Reshape for 3D plot
        grid_points = int(np.sqrt(len(surface_df)))
        X1 = surface_df[ingredient_1].values.reshape(grid_points, grid_points)
        X2 = surface_df[ingredient_2].values.reshape(grid_points, grid_points)
        Y = surface_df[f"{measurement}_pred"].values.reshape(grid_points, grid_points)

        # Create 3D plot
        fig = plt.figure(figsize=(10, 8))
        ax = fig.add_subplot(111, projection='3d')

        surf = ax.plot_surface(X1, X2, Y, cmap='viridis', alpha=0.8)

        ax.set_xlabel(ingredient_1, fontsize=12)
        ax.set_ylabel(ingredient_2, fontsize=12)
        ax.set_zlabel(f"{measurement} ({self.mode})", fontsize=12)
        ax.set_title(f"Response Surface: {measurement}", fontsize=14, fontweight='bold')

        fig.colorbar(surf, ax=ax, shrink=0.5, aspect=5)

        plt.tight_layout()
        plt.savefig(f"{output_path}.{format}", dpi=300, bbox_inches='tight')
        plt.close()

    def _build_pareto_figure(
        self,
        measurement_1: str,
        measurement_2: str,
        maximize_1: bool = True,
        maximize_2: bool = True,
        ylim: Optional[Tuple[float, float]] = None,
    ) -> "plt.Figure":
        """
        Build the Pareto frontier figure and return it without saving.

        Each condition is drawn as a gray oval whose x-width equals
        2 × OD600 replicate std and y-height equals 2 × Nd_uM replicate std,
        when std columns are available in the loaded data.  Falls back to
        gray scatter points when std data is absent.

        Parameters
        ----------
        measurement_1 : str
            First measurement (x-axis)
        measurement_2 : str
            Second measurement (y-axis)
        maximize_1 : bool
            If True, maximise measurement_1; if False, minimise it.
        maximize_2 : bool
            If True, maximise measurement_2; if False, minimise it.
        ylim : tuple[float, float], optional
            If provided, restrict the y-axis to this range (used for zoomed variant).

        Returns
        -------
        plt.Figure
            Matplotlib Figure (caller is responsible for closing).
        """
        pareto_df = self.compute_pareto_frontier(
            measurement_1, measurement_2, maximize_1=maximize_1, maximize_2=maximize_2
        )

        df1 = self.data[measurement_1]
        df2 = self.data[measurement_2]
        merged = pd.merge(
            df1, df2, on="Condition_ID",
            suffixes=(f"_{measurement_1}", f"_{measurement_2}")
        )

        # Resolve response and std column names, accounting for pandas suffix
        # behaviour: suffixes are added only when a column name collides.
        resp1 = df1.attrs['response_col']
        resp2 = df2.attrs['response_col']
        std1 = df1.attrs.get('std_col')
        std2 = df2.attrs.get('std_col')

        col1 = f"{resp1}_{measurement_1}" if resp1 in df2.columns else resp1
        col2 = f"{resp2}_{measurement_2}" if resp2 in df1.columns else resp2
        col1_std = (
            f"{std1}_{measurement_1}" if std1 is not None and std1 in df2.columns
            else std1
        )
        col2_std = (
            f"{std2}_{measurement_2}" if std2 is not None and std2 in df1.columns
            else std2
        )

        x = merged[col1]
        y = merged[col2]
        x_pareto = pareto_df[col1]
        y_pareto = pareto_df[col2]

        fig, ax = plt.subplots(figsize=(10, 8))

        # --- Draw all conditions: ellipses if std available, else scatter ---
        have_std = (
            col1_std is not None and col1_std in merged.columns and
            col2_std is not None and col2_std in merged.columns
        )

        if have_std:
            # Invisible scatter to set axis autoscale before adding patches
            ax.scatter(x, y, alpha=0, s=0)

            x_range = float(x.max() - x.min()) or 1.0
            y_range = float(y.max() - y.min()) or 1.0
            min_w = x_range * 0.01
            min_h = y_range * 0.01

            for _, row in merged.iterrows():
                w = max(float(row[col1_std]) * 2, min_w)
                h = max(float(row[col2_std]) * 2, min_h)
                ell = Ellipse(
                    xy=(row[col1], row[col2]),
                    width=w,
                    height=h,
                    alpha=0.35,
                    facecolor='#888888',
                    edgecolor='#555555',
                    linewidth=0.5,
                )
                ax.add_patch(ell)

            legend_handles = [
                Patch(facecolor='#888888', edgecolor='#555555',
                      alpha=0.35, label='All conditions (±1 SD)'),
            ]
        else:
            ax.scatter(x, y, alpha=0.6, s=50, c='#555555', label='All conditions')
            legend_handles = None

        # Pareto frontier staircase curve — sort by x ascending
        pareto_sorted = pareto_df.sort_values(col1)
        ax.step(pareto_sorted[col1].values, pareto_sorted[col2].values,
                where='post', color='red', linewidth=2, alpha=0.8, label='_nolegend_')

        # Pareto optimal stars
        ax.scatter(x_pareto, y_pareto, alpha=0.9, s=150, c='red',
                   marker='*', label='Pareto optimal', edgecolors='black',
                   linewidths=0.8, zorder=5)

        dir1 = "maximize" if maximize_1 else "minimize"
        dir2 = "maximize" if maximize_2 else "minimize"
        ax.set_xlabel(f"{measurement_1} ({self.mode}, {dir1})", fontsize=12)
        ax.set_ylabel(f"{measurement_2} ({self.mode}, {dir2})", fontsize=12)
        ax.set_title(f"Pareto Frontier: {measurement_1} vs {measurement_2}",
                     fontsize=14, fontweight='bold')

        if legend_handles is not None:
            legend_handles.append(
                Line2D([0], [0], marker='*', color='red', markersize=12,
                       markeredgecolor='black', markeredgewidth=0.8,
                       linestyle='None', label='Pareto optimal')
            )
            ax.legend(handles=legend_handles, fontsize=10, loc='lower right')
        else:
            ax.legend(fontsize=10, loc='lower right')

        ax.grid(alpha=0.3)

        if ylim is not None:
            ax.set_ylim(ylim)

        plt.tight_layout()
        return fig

    def plot_pareto_frontier(
        self,
        measurement_1: str,
        measurement_2: str,
        output_path: Path,
        format: str = "pdf",
        maximize_1: bool = True,
        maximize_2: bool = True,
        also_save_zoomed: bool = False,
    ) -> None:
        """
        Plot Pareto frontier for multi-objective optimization and save to file.

        Each condition is rendered as a gray oval (ellipse) whose x-width and
        y-height encode the replicate standard deviations of the two measurements,
        when std columns are available.

        Parameters
        ----------
        measurement_1 : str
            First measurement (x-axis)
        measurement_2 : str
            Second measurement (y-axis)
        output_path : Path
            Output file path (without extension)
        format : str
            Image format
        maximize_1 : bool
            If True, maximise measurement_1; if False, minimise it.
        maximize_2 : bool
            If True, maximise measurement_2; if False, minimise it.
        also_save_zoomed : bool
            If True, also save a second plot zoomed in around the Pareto-optimal
            y-values, so that clustered Pareto stars are more visible.
            The zoomed file is saved as ``{output_path}_zoomed.{format}``.

        Raises
        ------
        ValueError
            If measurements not loaded
        """
        # Full-range plot
        fig = self._build_pareto_figure(
            measurement_1, measurement_2, maximize_1=maximize_1, maximize_2=maximize_2
        )
        fig.savefig(f"{output_path}.{format}", dpi=300, bbox_inches='tight')
        plt.close(fig)

        # Zoomed plot — y-axis restricted to Pareto y-values ± 15% padding
        if also_save_zoomed:
            pareto_df = self.compute_pareto_frontier(
                measurement_1, measurement_2, maximize_1=maximize_1, maximize_2=maximize_2
            )
            df1 = self.data[measurement_1]
            df2 = self.data[measurement_2]
            resp2 = df2.attrs['response_col']
            col2 = f"{resp2}_{measurement_2}" if resp2 in df1.columns else resp2
            y_pareto = pareto_df[col2]
            y_min = float(y_pareto.min())
            y_max = float(y_pareto.max())
            y_range = y_max - y_min if y_max != y_min else 1.0
            padding = y_range * 0.15

            fig_z = self._build_pareto_figure(
                measurement_1, measurement_2, maximize_1=maximize_1, maximize_2=maximize_2,
                ylim=(y_min - padding, y_max + padding),
            )
            fig_z.savefig(f"{output_path}_zoomed.{format}", dpi=300, bbox_inches='tight')
            plt.close(fig_z)


def main():
    """Main entry point for response surface analysis."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Analyze response surfaces for experimental data"
    )

    parser.add_argument(
        "output_dir",
        type=Path,
        help="Base output directory (e.g., outputs/{source_data_id}_experimental_analysis_absolute/)"
    )

    parser.add_argument(
        "--mode",
        choices=["absolute", "relative"],
        default="absolute",
        help="Analysis mode"
    )

    parser.add_argument(
        "--measurements",
        nargs="+",
        default=["OD600", "Nd_uM"],
        help="Measurements to analyze (space-separated)"
    )

    parser.add_argument(
        "--objectives",
        nargs="+",
        default=None,
        metavar="MEASUREMENT:maximize|minimize",
        help=(
            "Objective direction per measurement as MEASUREMENT:maximize|minimize pairs. "
            "Defaults to maximize for all. "
            "Example: --objectives OD600:maximize Nd_uM:minimize"
        )
    )

    parser.add_argument(
        "--measurement-files",
        nargs="+",
        default=None,
        metavar="MEASUREMENT:PATH",
        help=(
            "Explicit file paths per measurement as MEASUREMENT:PATH pairs. "
            "Overrides automatic glob-based file discovery. "
            "Example: --measurement-files OD600:/path/od.tsv Nd_uM:/path/nd.tsv"
        )
    )

    parser.add_argument(
        "--endpoint",
        choices=["t2", "t3"],
        default=None,
        help=(
            "Force the response-column timepoint instead of the default "
            "t2>t3>max_ auto-fallback (#576). Round-1 data carries BOTH t2 and t3 "
            "columns, so the auto default silently picks t2 even when reproducing "
            "the pinned t3-based round-1 Pareto frontier — pass --endpoint t3 for "
            "that replay."
        )
    )

    args = parser.parse_args()

    output_dir = Path(args.output_dir)

    print("Response Surface Analysis")
    print(f"  Output dir: {output_dir}")
    print(f"  Mode: {args.mode}")
    print(f"  Measurements: {', '.join(args.measurements)}")
    print()

    # Resolve measurement files: explicit paths override glob discovery
    if args.measurement_files:
        measurement_files = _parse_measurement_files(args.measurement_files)
    else:
        # Glob-based discovery (existing logic)
        measurement_files = {}
        for measurement in args.measurements:
            # Use glob to handle prefixed filenames (e.g., v10_maxprooptblock_long__results_replicate_statistics_absolute.tsv)
            if measurement == "OD600":
                pattern = f"*replicate_statistics_{args.mode}.tsv"
            else:
                pattern = f"*replicate_statistics_{measurement.lower()}_{args.mode}.tsv"

            matches = list(output_dir.glob(pattern))
            if not matches:
                print(f"⚠️  Warning: no file matching '{pattern}' in {output_dir}, skipping {measurement}")
                continue

            stats_file = matches[0]
            if len(matches) > 1:
                print(f"⚠️  Multiple matches for '{pattern}', using {stats_file.name}")

            measurement_files[measurement] = stats_file

    if not measurement_files:
        print("❌ No measurement files found!")
        return

    # Initialize analyzer
    analyzer = ResponseSurfaceAnalyzer(mode=args.mode, endpoint=args.endpoint)
    analyzer.load_data(measurement_files)

    # Fit response surfaces for each measurement
    print("Fitting response surfaces...")
    for measurement in measurement_files.keys():
        print(f"  Fitting {measurement}...")
        analyzer.fit_response_surface(measurement)

    # Generate outputs
    surfaces_dir = output_dir / "response_surfaces"
    surfaces_dir.mkdir(exist_ok=True)

    # 1. Individual response surfaces
    print("\nGenerating response surface plots...")
    for measurement in measurement_files.keys():
        print(f"  {measurement}...")

        # 3D surface plot
        output_path = surfaces_dir / f"surface_3d_{measurement.lower()}_{args.mode}"
        analyzer.plot_3d_surface(measurement, output_path, format="pdf")
        analyzer.plot_3d_surface(measurement, output_path, format="png")

        # Export predictions
        pred_df = analyzer.predict_surface(measurement, grid_points=20)
        pred_df.to_csv(
            surfaces_dir / f"surface_predictions_{measurement.lower()}_{args.mode}.csv",
            index=False
        )

    # 2. Joint analysis (if multiple measurements)
    if len(measurement_files) >= 2:
        print("\nGenerating joint analysis...")
        measurements = list(measurement_files.keys())

        # Resolve per-measurement objective directions
        objectives: dict = {}
        if args.objectives:
            objectives = _parse_objectives(args.objectives)
        maximize_1 = objectives.get(measurements[0], True)
        maximize_2 = objectives.get(measurements[1], True)

        dir1 = "maximize" if maximize_1 else "minimize"
        dir2 = "maximize" if maximize_2 else "minimize"
        print(f"  Objectives: {measurements[0]}={dir1}, {measurements[1]}={dir2}")

        # Pareto frontier
        print(f"  Pareto frontier: {measurements[0]} vs {measurements[1]}...")
        output_path = surfaces_dir / f"pareto_frontier_{args.mode}"
        analyzer.plot_pareto_frontier(
            measurements[0], measurements[1],
            output_path, format="pdf",
            maximize_1=maximize_1, maximize_2=maximize_2,
            also_save_zoomed=True,
        )
        analyzer.plot_pareto_frontier(
            measurements[0], measurements[1],
            output_path, format="png",
            maximize_1=maximize_1, maximize_2=maximize_2,
            also_save_zoomed=True,
        )

        # Export Pareto conditions
        pareto_df = analyzer.compute_pareto_frontier(
            measurements[0], measurements[1],
            maximize_1=maximize_1, maximize_2=maximize_2,
        )
        pareto_df.to_csv(
            surfaces_dir / f"pareto_frontier_{args.mode}.csv",
            index=False
        )

        print(f"  Found {len(pareto_df)} Pareto-optimal conditions")

    # 3. Optimization report
    print("\nGenerating optimization report...")
    report_path = surfaces_dir / f"optimization_report_{args.mode}.txt"

    with open(report_path, "w") as f:
        f.write("Response Surface Optimization Report\n")
        f.write("=" * 60 + "\n\n")
        f.write(f"Mode: {args.mode}\n")
        f.write(f"Measurements: {', '.join(measurement_files.keys())}\n\n")

        for measurement in measurement_files.keys():
            f.write(f"\n{measurement} Response Surface\n")
            f.write("-" * 40 + "\n")

            gp = analyzer.models[measurement]
            f.write(f"Kernel: {gp.kernel_}\n")
            f.write(f"Log-likelihood: {gp.log_marginal_likelihood_value_:.3f}\n")

            # Best condition
            df = analyzer.data[measurement]
            response_col = df.attrs['response_col']
            best_idx = df[response_col].idxmax()
            best_val = df[response_col].max()
            best_condition = df.loc[best_idx, "Condition_ID"]
            f.write(f"Best condition: {best_condition} ({best_val:.4f})\n")

        if len(measurement_files) >= 2:
            f.write("\n\nMulti-Objective Optimization\n")
            f.write("-" * 40 + "\n")
            f.write(f"Pareto-optimal conditions: {len(pareto_df)}\n")

    print("\n✅ Response surface analysis complete!")
    print(f"   Outputs saved to {surfaces_dir}/")


if __name__ == "__main__":
    main()
