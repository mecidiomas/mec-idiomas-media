# Logger simples e padronizado (compartilhável entre módulos)

import logging


def get_logger(name: str) -> logging.Logger:
    # Cria logger com configuração básica uma única vez por processo
    logger = logging.getLogger(name)

    if not logger.handlers:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        )

    return logger