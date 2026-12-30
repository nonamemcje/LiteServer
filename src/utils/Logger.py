import logging
import sys

RESET = "\033[0m"
GREEN = "\033[32m"
WHITE = "\033[97m"
RED = "\033[31m"
YELLOW = "\033[33m"
CYAN = "\033[36m"
GRAY = "\033[90m"
BOLD = "\033[1m"

CORE_NAME = "LiteServer"


class ColorFormatter(logging.Formatter):
    COLORS = {
        logging.DEBUG: GRAY,
        logging.INFO: CYAN,
        logging.WARNING: YELLOW,
        logging.ERROR: RED,
        logging.CRITICAL: RED,
    }

    def format(self, record):
        color = self.COLORS.get(record.levelno, RESET)
        level = f"{color}{record.levelname}{RESET}"
        timestamp = self.formatTime(record, self.datefmt)
        core = f"{GREEN}{CORE_NAME}{RESET}"
        name = f"{WHITE}{record.name}{RESET}"
        return f"{core} {GRAY}{timestamp}{RESET} [{level}] [{name}] {record.getMessage()}"


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(ColorFormatter(datefmt="%H:%M:%S"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger