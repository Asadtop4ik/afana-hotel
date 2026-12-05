"""Hotel booking app after P06: a modular monolith with four modules - rooms, reservations, payments, notifications.

Each module is a package: its __init__.py is the public contract other modules may use,
its internal.py is the internal code that only the module itself, main.py (the wiring) and the tests may name.
"""
