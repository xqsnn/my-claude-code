import logging
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

logger = logging.getLogger("learn_agents")
logger.setLevel(logging.INFO)

# 日志格式
formatter = logging.Formatter(
    "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)

console_handler = logging.StreamHandler(sys.stdout)
console_handler.setFormatter(formatter)
logger.addHandler(console_handler)

file_handler = logging.FileHandler("learn_agents.log", encoding="utf-8")
file_handler.setFormatter(formatter)
logger.addHandler(file_handler)
