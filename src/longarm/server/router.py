"""Which function answers which path. A route may name the feature the owner can switch off."""

GET, POST = {}, {}      # path -> (function, feature, raw)


def get(path, feature=None):
    """f(request, query) sends the answer itself or returns it as a dict."""
    def add(function):
        GET[path] = (function, feature, False)
        return function
    return add


def post(path, feature=None, raw=False):
    """f(request, body, query) returns the answer; a raw route reads the request body itself and gets no body."""
    def add(function):
        POST[path] = (function, feature, raw)
        return function
    return add
