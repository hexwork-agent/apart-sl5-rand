import importlib
for m in ("matplotlib", "PIL", "numpy"):
    try:
        mod = importlib.import_module(m)
        print(m, "OK", getattr(mod, "__version__", ""))
    except ImportError as e:
        print(m, "MISSING")
