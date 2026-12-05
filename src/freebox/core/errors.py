class TaskError(Exception):
    """An error message that can be shown directly to the user."""


class TaskCancelled(Exception):
    """The operation stopped at a cancellation point."""
