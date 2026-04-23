from importlib.metadata import version


def test_package_imports():
    import earthquake

    assert earthquake.__version__ == "0.1.0"
    assert version("earthquake-learning-modules") == "0.1.0"
