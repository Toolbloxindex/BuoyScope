# Rebuild the six-page research note

The [PDF](BuoyScope.pdf) and [overview chart](six-dates.svg) use aggregate error statistics, calculated examples and synthetic geometry. No measured trajectory is embedded. The [source list and acknowledgements](../README.md#sources-and-credit) apply.

Use Python 3.12 with the base dependencies installed. These build steps use the recorded study outputs. They work without a data download.

~~~sh
python -m pip install -r note/requirements.txt
python -B note/figure.py --check
python -B note/build.py --check
~~~

Omit `--check` to regenerate the files locally. The PDF generator embeds fonts bundled with Matplotlib. Byte-identical PDF reproduction depends on the rendering environment. The original build used Windows. The numerical study does not depend on PDF rendering.
