"""Alignment and gaps (BRIEF.md section 5, Thread 7).

How closely the voices move together, and where they part. Everything here is computed from
the voice files the pipeline has already built (``official/{city}/{issue}.json``,
``news/{city}.json``, ``search/{city}.json``), so it does not matter whether a voice came
from the study or from a fresh pull. The thresholds are in ``config/thresholds.yml``, which
was committed before any flag was computed on v3 data. The method is written up in
``v3/docs/ALIGNMENT.md``.

No language model is involved anywhere in this package.
"""
