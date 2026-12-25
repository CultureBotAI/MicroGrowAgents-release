# Pytest warning policy

The default suite has a zero-warning budget: `filterwarnings = error` in
`pyproject.toml`. A new warning therefore fails at the point that emits it instead of
disappearing into a large summary.

Exceptions must identify an exact warning message and category. Put an exception in the
smallest scope that owns the reason:

- Global configuration contains only exact third-party import/deprecation warnings and
  the optional FAISS fallback. This includes GRAPE/embiggen reading the deprecated
  `ast.Constant.s` compatibility attribute and the deprecated importlib
  `load_module()` shim during import on Python 3.13.15. These do not describe a
  model fit or a project defect.
- The response-surface and optimization test modules locally filter scikit-learn
  convergence notices. Their deliberately tiny synthetic designs drive GP
  hyperparameters to bounds; the tests separately assert fitted models, finite
  predictions, uncertainty, cross-validation metrics, Pareto behavior, and acquisition
  behavior. Convergence warnings remain errors everywhere else.
- Tests for code that is supposed to warn should use `pytest.warns` and assert the
  category/message.

Do not add a global `ignore::Warning` or `ignore::ConvergenceWarning`. Fix project-owned
warnings, make invalid test inputs valid, or document and filter the one expected warning
at the responsible test.
