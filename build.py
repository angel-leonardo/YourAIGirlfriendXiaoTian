import subprocess
import sys
import os

APP_DIR = os.path.dirname(os.path.abspath(__file__))

# Exclude heavy conda packages that aren't needed
EXCLUDES = [
    "pandas", "numpy", "scipy", "matplotlib", "sklearn",
    "skimage", "IPython", "ipython", "notebook", "jupyterlab",
    "jupyter", "spyder", "bokeh", "plotly", "altair",
    "seaborn", "statsmodels", "sympy", "astropy",
    "dask", "distributed", "xarray", "h5py", "tables",
    "numba", "pyarrow", "openpyxl", "sqlalchemy",
    "pytest", "sphinx", "nbformat", "nbconvert",
    "nltk", "tensorflow", "torch", "keras",
]


def build():
    excludes = []
    for pkg in EXCLUDES:
        excludes.extend(["--exclude-module", pkg])

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--onefile",
        "--windowed",
        "--name",
        "AI_Girlfriend",
        "--clean",
    ] + excludes + [
        "--add-data",
        f"{os.path.join(APP_DIR, 'config.txt')}{os.pathsep}.",
        os.path.join(APP_DIR, "girlfriend.py"),
    ]

    print("Building exe...")
    subprocess.check_call(cmd, cwd=APP_DIR)
    print("Done! exe file is in dist/ folder.")


if __name__ == "__main__":
    build()
