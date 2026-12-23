"""The global football history (SPEC §0.19): an experimental warehouse, apart from the approved data of the app.

    data/warehouse/history.duckdb      rebuilt by `python -m trivela_data.global_history build`; never committed
    data/history/                      what is committed: catalogue, pins, club names, coverage matrix, benchmarks

Nothing here writes the packs of the app, the baseline or the approved state, and the generators do not read it.
"""
