#!/usr/bin/env python3
#
# This file is part of the GPM phenotyping scripts.
#
# Copyright (c) 2025 Jason Toney
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.

"""docstring goes here"""


import os
import re
import sys
import warnings

import matplotlib.pyplot as plt
import numpy as np
import openpyxl
import pandas as pd
from scipy.optimize import curve_fit
from sklearn.metrics import r2_score


def logistic_2pl(x, ed50, hill_slope):
    """docstring goes here"""
    return 100.0 / (1.0 + (x / ed50) ** hill_slope)


def extract_timepoint(plate):
    """docstring goes here"""
    matches = re.compile(r"(\d+(?:\.\d+)?)(?i:hr)").search(plate)
    return float(matches.group(1)) if matches else 1.0


def plot_curve(
    index,
    plate,
    concentrations,
    germination_rates,
    popt,
    pcov,
    color=True,
    yerr=None,
    replicates=None,
):
    """docstring goes here"""
    # Calculate ED50
    ed50 = int(round(popt[0], 0))
    # Calculate standard error for ED50
    ed50_SE = int(round(np.sqrt(np.diag(pcov))[0], 0))
    # Calculate R-squared
    fitted = logistic_2pl(concentrations, *popt)
    r2 = round(r2_score(germination_rates, fitted), 5)
    # Plot the DRC
    x_vals = np.linspace(min(concentrations), max(concentrations), 100)
    y_vals = logistic_2pl(x_vals, *popt)
    # Standard error of the fitted curve (delta method, from the fit covariance)
    eps = 1e-6
    grad = np.column_stack(
        [
            (logistic_2pl(x_vals, popt[0] + eps, popt[1]) - y_vals) / eps,
            (logistic_2pl(x_vals, popt[0], popt[1] + eps) - y_vals) / eps,
        ]
    )
    y_se = np.sqrt(np.einsum("ij,jk,ik->i", grad, pcov, grad))
    if index <= 0:
        plt.figure(figsize=(10, 6))
    colors = [
        "blue",
        "orange",
        "green",
        "red",
        "purple",
        "brown",
        "pink",
    ]
    line_styles = ["-", "--", "-.", ":"]
    markers = ["o", "^", "s", "X"]
    # extract timepoint from plate ID string
    timepoint = extract_timepoint(plate)
    # Add a separator to the legend for readability
    if index > 0:
        plt.plot([], [], "", label="-" * 30, linestyle="None", marker="")
    plt.scatter(
        concentrations,
        germination_rates,
        label="Data"
        if index < 0
        else f"{timepoint}hr ({plate.split('-')[0]} - {plate.split('-')[1]})",
        color=colors[index] if (index >= 0 and color) else "black",
        marker=markers[index if (index >= 0 and not color) else 0],
        edgecolors="black",
    )
    run_color = colors[index] if (index >= 0 and color) else "black"
    if replicates is not None:
        # Individual replicates, faint, behind the dose means
        plt.scatter(
            np.repeat(concentrations, replicates.shape[1]),
            replicates.ravel(),
            s=12,
            color=run_color,
            alpha=0.3,
            edgecolors="none",
            zorder=1,
        )
    if yerr is not None:
        # Standard error of each dose mean
        plt.errorbar(
            concentrations,
            germination_rates,
            yerr=yerr,
            fmt="none",
            ecolor="black",
            capsize=3,
        )
    plt.plot(
        x_vals,
        y_vals,
        label="Fitted Curve",
        color=colors[index] if (index >= 0 and color) else "black",
        linestyle=line_styles[index if (index >= 0 and not color) else 0],
    )
    plt.fill_between(
        x_vals,
        y_vals - y_se,
        y_vals + y_se,
        color=colors[index] if (index >= 0 and color) else "black",
        alpha=0.2,
        label="Fitted Curve ± SE",
    )
    plt.axvline(
        ed50,
        linestyle=line_styles[index if (index >= 0 and not color) else 1],
        color=colors[index] if (index >= 0 and color) else "black",
        label=f"ED$_{{50}}$ = {ed50} ± {ed50_SE}",
    )
    # ED50 interval at 50% germination, centred on the vertical line
    ed50_raw = popt[0]
    ed50_se_raw = np.sqrt(pcov[0, 0])
    plt.hlines(
        50,
        ed50_raw - ed50_se_raw,
        ed50_raw + ed50_se_raw,
        color=run_color,
        linewidth=2,
        zorder=3,
    )
    # keep the axes scales consistent
    plt.xlim((0, 650))  # this may be set too high
    plt.ylim((0, 100))
    # add R-squared value to the legend
    plt.plot([], [], "", label=f"R$^2$ = {r2}", linestyle="None", marker="")
    min_tick = int(np.floor(min(np.min(concentrations), 0) / 50.0) * 50)
    max_tick = int(np.ceil(max(np.max(concentrations), ed50) / 50.0) * 50)
    plt.xticks(np.arange(min_tick, max_tick + 1, 50))
    plt.xlabel("UV-C Dose (J/m$^2$)")
    plt.ylabel("Mean germination relative to control (%)")
    plt.legend()
    return ed50, ed50_SE, r2


def calculate_ed50(isolates, plates, show_plot=False):
    """docstring goes here"""
    # ignore annoying warnings
    warnings.filterwarnings("ignore")
    # Plot up to 7 runs at a time (only in color; max runs in black == 4)
    if len(isolates) > 7:
        print(f"Can only plot up to 4 runs at a time, {len(isolates)} runs selected.")
        return
    # Load the data
    workbook = "GPMPhenotypingAssay_Workbook.xlsx"
    if os.path.exists(workbook):
        uvc_workbook = openpyxl.load_workbook(workbook)
    else:
        print(f"Missing workbook: {workbook}")
        return
    for index, (isolate, plate) in enumerate(zip(isolates, plates)):
        # Format isolate name and plate ID
        isolate = isolate.upper()
        plate = plate.upper()
        sheet_name = f"{isolate} {plate}"
        if sheet_name in uvc_workbook.sheetnames:
            sheet = uvc_workbook[sheet_name]
        else:
            print(f"Missing sheet: {isolate} {plate}")
            return
        # Load the data
        data = pd.DataFrame(sheet.values)
        data.columns = data.iloc[0]
        # Take the average of the controls
        controls = data[data["Treatment"].str.contains("Control")]
        control_avg = sum(controls["48hr %"].values) / len(controls)
        # Keep control and dose rows. Each dose is a contiguous block of
        # replicates (controls first), so the block size is the control count.
        data = data[data["Treatment"].str.contains("J/m2|Control", na=False)]
        reps = len(controls)
        doses = (
            data["Treatment"]
            .str.extract(r"(\d+)", expand=False)
            .fillna(0)
            .astype(float)
            .to_numpy()
        )
        response = data["48hr %"].astype(float).to_numpy()
        if len(response) % reps:
            raise ValueError(
                f"{len(response)} rows is not a multiple of {reps} replicates"
            )
        # Normalize each replicate to the control mean
        norm = (response / control_avg * 100).reshape(-1, reps)
        # Mean per dose, capped at 100%; SD from the uncapped replicates
        germination_rates = np.minimum(norm.mean(axis=1), 100)
        sigma = norm.std(axis=1, ddof=1)
        concentrations = doses[::reps]
        # Fit the curve and generate ED50
        initial_guess = [
            np.median(concentrations),
            1,
        ]
        popt, pcov = curve_fit(  # pylint: disable=unbalanced-tuple-unpacking
            logistic_2pl,
            concentrations,
            germination_rates,
            p0=initial_guess,
            maxfev=10000,
        )
        # Handle plotting of a single assay run
        if len(isolates) == 1:
            index = -1
        ed50, ed50_SE, r2 = plot_curve(
            index,
            plate,
            concentrations,
            germination_rates,
            popt,
            pcov,
            yerr=sigma / np.sqrt(reps),
            replicates=norm,
        )
        print(f"Estimated UV-C ED50: {isolate}, {plate}: {ed50} ± {ed50_SE} J/m^2")
        # add the ED50 to tracking spreadsheet
        if "Assay Data" in uvc_workbook.sheetnames:
            sheet = uvc_workbook["Assay Data"]
        else:
            print("Missing sheet: Assay Data")
            return
        assay_df = pd.DataFrame(sheet.values)
        assay_df.columns = assay_df.iloc[0]
        for idx, row in assay_df[1:].iterrows():
            if row["Isolate"] == isolate and row["Plate ID"].upper() == plate:
                sheet.cell(
                    row=idx + 1,
                    column=assay_df.columns.get_loc("ED50 (J/m^2)") + 1,
                    value=f"{ed50} ± {ed50_SE}",
                )
                sheet.cell(
                    row=idx + 1,
                    column=assay_df.columns.get_loc("R^2") + 1,
                    value=f"{r2}",
                )
        uvc_workbook.save(workbook)
    if len(plates) == 1:
        plt.title(f"UV-C Dose-Response Curve: {isolates[0]} - {plates[0]}")
        plt.savefig(
            f"results/ED50_{isolates[0]}_{plates[0]}.png", dpi=300, bbox_inches="tight"
        )
    else:
        plotted = " - ".join(isolates) if len(set(isolates)) > 1 else isolates[0]
        plt.title(f"UV-C Dose-Response Curve: {plotted}")
        plt.savefig(
            f"results/ED50_{plotted}_combined.png", dpi=300, bbox_inches="tight"
        )
    # Show the plot if requested
    if show_plot:
        plt.show()
    plt.close()


def main(isolates, plates, show_plot=False):
    """docstring goes here"""
    # Only calculate ED50 for UV-C assay runs
    for plate in plates:
        if "UVC" not in plate.upper():
            print(f"NOT A UVC PLATE: {plate}")
            return
    # Make sure equal number of isolates/plates specified
    if len(isolates) != len(plates):
        return
    os.chdir(os.path.dirname(__file__))
    # Sort plate IDs by timepoint while maintaining isolate-plate pairs
    paired = sorted(list(zip(plates, isolates)), key=lambda x: extract_timepoint(x[0]))
    plates, isolates = zip(*paired)
    plates, isolates = list(plates), list(isolates)
    calculate_ed50(isolates, plates, show_plot)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
