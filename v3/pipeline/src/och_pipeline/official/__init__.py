"""Official statistics at scale (Thread 4).

Two steps, kept apart so that a build never touches the network:

1. ``fetch``: each adapter downloads its sources and stores the raw responses, unchanged, as
   snapshots under ``v3/pipeline/inputs/official/{adapter}/`` with the URL, the retrieval time
   and a SHA-256 of every file (``SNAPSHOTS.json``). This is the only step that needs the network.
2. ``build``: each adapter reads its snapshots and returns indicators in the shape of the data
   contract. ``och_pipeline build`` writes them to ``v3/data/``. The same snapshots always give
   the same bytes.

``check`` draws ten random values per adapter from the built files and compares each with a
fresh request to the source, by a different route where the source offers one. It writes a log
under ``v3/pipeline/runs/official/``.
"""
