class Problem(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status = status
        self.code = code
        self.message = message


def missing() -> Problem:
    return Problem(404, "not_found", "That item could not be found.")
