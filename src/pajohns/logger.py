import logging

# Get a dedicated logger for the SDK to avoid polluting the host application's logs
logger = logging.getLogger("pajohns_sdk")

# Add a default NullHandler so that if the user does not configure logging,
# no "No handler found" warnings will be emitted.
logger.addHandler(logging.NullHandler())

def setup_default_logger(level=logging.WARNING):
    """
    Provides a quick way to enable logging output for debugging purposes.
    """
    handler = logging.StreamHandler()
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(level)
