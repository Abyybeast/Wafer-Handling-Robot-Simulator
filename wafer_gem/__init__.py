"""SECS/GEM layer for the wafer handling robot simulator.

gem_model: GEM identifiers and the lot runner (no secsgem import).
adapter:   the only module that imports secsgem: equipment and host handlers.
host:      host service with SQLite logging and the command API.
console:   desktop host console (PySide6 + VTK) on top of the host service.
"""
