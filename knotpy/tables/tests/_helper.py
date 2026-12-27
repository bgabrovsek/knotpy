"""Helper functions for tests that write files."""

import os
import tempfile
import time
import uuid

_REMOVE_FILES_AFTER_TEST = True

# Path prefix of the test files. They are written to the temporary folder and not to the current one, since programs
# like Dropbox open new files for a moment, and Windows does not delete open files.
_unique = os.path.join(tempfile.gettempdir(), uuid.uuid4().hex[:8])


def _safe_delete_file(filename, attempts=50):
    """Check that the file was created and delete it. If it is in use, try again for a few seconds."""
    assert os.path.isfile(filename), f"{filename} was not created"
    if not _REMOVE_FILES_AFTER_TEST:
        return
    for attempt in range(attempts):
        try:
            os.remove(filename)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(0.1)
