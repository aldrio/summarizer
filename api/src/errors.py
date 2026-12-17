class PublicError(Exception):
    """An error whose message is safe to show to the user"""

    def __init__(self, message, original_exception=None, status=500, code=None):
        super().__init__(message)
        self.message = message
        self.original_exception = original_exception
        self.status = status
        # Lets the webapp recognize errors it shows in a special way
        self.code = code
