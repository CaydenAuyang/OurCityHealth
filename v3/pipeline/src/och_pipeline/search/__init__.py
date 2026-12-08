"""Search voice for cities outside the fall study (Thread 6).

``areas``  which Google Trends area stands for each candidate city, and whether it matches.
``terms``  term sets by language, composed per city.
``plan``   the pull jobs for the Mac (one per area, request and set of terms).
``trends_csv``  reads a downloaded Trends CSV without changing it.
``build``  averages the pulls and writes search files in the contract's shape.
"""
