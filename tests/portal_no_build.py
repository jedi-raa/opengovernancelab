"""For a test that opens the joined page without a build: a stand-in for reader.js which throws at every call.

With no ``api`` at all the page says that it was not loaded whole and makes no view (issue #909).
"""

READER = '<script src="reader.js"></script>'
NO_BUILD = """<script>const api = () => { throw new Error("no build here"); };</script>"""   # thrown at the call, before there is a promise
