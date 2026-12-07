"""Offline software help: short, factual answers for the tools the group actually uses.

The AI page falls back to this when no model is configured, and it is also what the model is asked
to stay consistent with. Nothing here guesses a menu item that does not exist: each tip names the
window and the action, and says so when the wording depends on the version.
"""

SOFTWARE = {
    "Origin": {
        "blurb": "Plotting and curve fitting for the lab reports.",
        "tasks": {
            "Import Excel data": [
                "File > Import > Excel (or drag the .xlsx onto an empty worksheet).",
                "In the importer, tick 'Use first row as column names' if row 1 holds the headers.",
                "Each sheet is imported as a separate workbook sheet; check the sheet picker at the bottom.",
            ],
            "Plot a column against another": [
                "Select the X column, then Ctrl-click the Y column.",
                "Plot > Basic 2D > Scatter (or Line + Symbol).",
                "Double-click an axis to set the scale; right-click the plot for 'Plot Details'.",
            ],
            "Fit a straight line and report R2": [
                "With the graph active: Analysis > Fitting > Linear Fit > Open Dialog.",
                "Leave 'Fix Intercept' and 'Fix Slope' unticked for a free fit.",
                "The report sheet that opens holds the slope, intercept, R-Square and the standard errors.",
            ],
            "Add error bars": [
                "Put the errors in their own column next to the Y column.",
                "Double-click a data point > Symbol tab > Error Bar, or use Plot > Error Bar.",
                "State in the caption whether the bars are SD or SE; Origin will not tell the reader.",
            ],
            "Export a figure for a report": [
                "File > Export Graphs > Open Dialog (EPS, TIFF, PNG).",
                "Set the resolution to at least 300 dpi for print, 600 dpi if the figure has thin lines.",
                "Do not export a screenshot of the graph window; the axis labels lose sharpness.",
            ],
        },
    },
    "MestReNova": {
        "blurb": "Processing and integrating NMR spectra.",
        "tasks": {
            "Open and phase a spectrum": [
                "File > Open, or drag the raw folder (not the fid file alone) into the window.",
                "Right-click the spectrum > Processing > Phase Correction, or press the phase button in the toolbar.",
                "Pick a well-separated singlet, click 'Phase' then drag the baseline until the peak is upright.",
            ],
            "Baseline correct": [
                "Right-click > Processing > Baseline Correction (Bernstein polynomial is the default).",
                "Use the smallest order that flattens the baseline; a high order can distort broad peaks.",
            ],
            "Integrate a peak": [
                "Press the integral button, then click and drag across the peak.",
                "The integral value appears below the peak; normalise by right-clicking the integral and choosing 'Set to'.",
                "Report the normalisation basis in the caption, for example 'integrals normalised to 1.00 for the..."
                " reference signal'.",
            ],
            "Reference the chemical shift": [
                "Right-click > Reference (or the reference button), then click the solvent peak.",
                "Enter the solvent value for your system, and check the number in the manual rather than from memory.",
            ],
            "Pick peaks and list them": [
                "Press the peak-picking button, drag over the region of interest.",
                "The peak list appears under the spectrum; copy it into the supporting information table.",
            ],
        },
    },
    "Excel": {
        "blurb": "Quick checks before data reaches the report.",
        "tasks": {
            "Check for duplicates": [
                "Select the column with the sample IDs: Home > Conditional Formatting > Highlight Cells > Duplicate Values.",
                "Do not rely on sorting alone; duplicates can carry different measurements.",
            ],
            "Convert a text column with units": [
                "Use Data > Text to Columns only when the units are separated by a fixed character.",
                "Otherwise keep the raw column and add a clean numeric column; never overwrite the original.",
            ],
            "Pivot a table for plotting": [
                "Select the data > Insert > PivotTable.",
                "Rows: sample ID, Columns: condition, Values: the result; then copy the pivot out as values.",
            ],
        },
    },
    "Python": {
        "blurb": "Reproducible fitting when the result will be quoted more than once.",
        "tasks": {
            "Read an Excel file": [
                "pandas.read_excel(path, sheet_name=None) returns every sheet as a dict.",
                "Keep the raw file untouched; write the cleaned version to a new file.",
            ],
            "Fit a line and report it honestly": [
                "numpy.polyfit gives the coefficients; scipy.stats.linregress also gives the standard error.",
                "Report n, R2 and the standard error of the slope, not R2 alone.",
            ],
            "Plot with error bars": [
                "matplotlib.pyplot.errorbar(x, y, yerr=err, fmt='o', capsize=3).",
                "Label the y axis with the unit; a figure without units is not usable in a report.",
            ],
        },
    },
}

GENERAL_RULES = [
    "Write down the version of the software, because menu paths change between releases.",
    "Keep the raw data file untouched; all processing happens on a copy.",
    "State the processing steps in the caption or methods: baseline order, phasing, integration basis.",
    "A figure is only as good as its axis labels: quantity, unit, and what the error bars represent.",
]


def tips(software: str, task: str = "") -> list:
    """Return the built-in steps for one software and one task (or every task of that software)."""
    entry = SOFTWARE.get(software)
    if not entry:
        return []
    if task and task in entry["tasks"]:
        return entry["tasks"][task]
    steps = []
    for name, items in entry["tasks"].items():
        steps.append(f"{name}:")
        steps.extend(f"  {item}" for item in items)
    return steps


def task_names(software: str) -> list:
    return list((SOFTWARE.get(software) or {}).get("tasks", {}).keys())
